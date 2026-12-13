import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { profileService } from '@/src/services/profileService';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { BusinessProfileInput } from '@/src/types/api';

export function usePersonalProfile() {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['profiles', 'me', accessToken],
    queryFn: profileService.getPersonalProfile,
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function useBusinessProfiles() {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['business-profiles', accessToken],
    queryFn: profileService.listBusinessProfiles,
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function usePublicProfile(slug: string) {
  return useQuery({
    queryKey: ['public-profile', slug],
    queryFn: () => profileService.getPublicProfile(slug),
    enabled: Boolean(slug.trim()),
    retry: 1,
  });
}

export function useProfileMutations() {
  const queryClient = useQueryClient();

  const invalidatePersonal = () =>
    queryClient.invalidateQueries({ queryKey: ['profiles', 'me'] });
  const invalidateBusiness = () =>
    queryClient.invalidateQueries({ queryKey: ['business-profiles'] });

  const updatePersonal = useMutation({
    mutationFn: profileService.updatePersonalProfile,
    onSuccess: invalidatePersonal,
  });

  const updateOnboarding = useMutation({
    mutationFn: profileService.updateOnboarding,
    onSuccess: invalidatePersonal,
  });

  const updatePrivacy = useMutation({
    mutationFn: profileService.updatePrivacySettings,
    onSuccess: invalidatePersonal,
  });

  const uploadAvatar = useMutation({
    mutationFn: profileService.uploadAvatar,
    onSuccess: invalidatePersonal,
  });

  const createBusiness = useMutation({
    mutationFn: (payload: BusinessProfileInput) =>
      profileService.createBusinessProfile(payload),
    onSuccess: invalidateBusiness,
  });

  const updateBusiness = useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: string;
      payload: Partial<BusinessProfileInput>;
    }) => profileService.updateBusinessProfile(id, payload),
    onSuccess: invalidateBusiness,
  });

  const deleteBusiness = useMutation({
    mutationFn: (id: string) => profileService.deleteBusinessProfile(id),
    onSuccess: invalidateBusiness,
  });

  return {
    updatePersonal,
    updateOnboarding,
    updatePrivacy,
    uploadAvatar,
    createBusiness,
    updateBusiness,
    deleteBusiness,
  };
}
