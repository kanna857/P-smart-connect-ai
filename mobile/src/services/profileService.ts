import { apiClient } from '@/src/services/apiClient';
import type {
  BusinessProfile,
  BusinessProfileInput,
  OnboardingStep,
  PersonalProfile,
  ProfileVisibility,
  PublicBusinessProfile,
} from '@/src/types/api';

export const profileService = {
  getPersonalProfile: () => apiClient.get<PersonalProfile>('/profiles/me'),

  updatePersonalProfile: (payload: {
    full_name?: string;
    avatar_url?: string;
    phone?: string;
    bio?: string;
    locale?: string;
    timezone?: string;
  }) => apiClient.patch<PersonalProfile>('/profiles/me', payload),

  updateOnboarding: (payload: {
    onboarding_step: OnboardingStep;
    onboarding_completed: boolean;
    full_name?: string;
    locale?: string;
    timezone?: string;
  }) => apiClient.patch<PersonalProfile>('/profiles/me/onboarding', payload),

  updatePrivacySettings: (payload: {
    device_contacts_consent?: boolean;
    marketing_opt_in?: boolean;
    analytics_consent?: boolean;
    profile_visibility_default?: ProfileVisibility;
  }) => apiClient.patch<PersonalProfile>('/profiles/me/privacy', payload),

  uploadAvatar: (asset: { uri: string; mimeType?: string | null; fileName?: string | null }) => {
    const formData = new FormData();
    formData.append('file', {
      uri: asset.uri,
      type: asset.mimeType || 'image/jpeg',
      name: asset.fileName || 'avatar.jpg',
    } as unknown as Blob);
    return apiClient.post<PersonalProfile>('/profiles/me/avatar', formData);
  },

  listBusinessProfiles: () =>
    apiClient.get<BusinessProfile[]>('/business-profiles'),

  getBusinessProfile: (id: string) =>
    apiClient.get<BusinessProfile>(`/business-profiles/${id}`),

  createBusinessProfile: (payload: BusinessProfileInput) =>
    apiClient.post<BusinessProfile>('/business-profiles', payload),

  updateBusinessProfile: (id: string, payload: Partial<BusinessProfileInput>) =>
    apiClient.patch<BusinessProfile>(`/business-profiles/${id}`, payload),

  deleteBusinessProfile: (id: string) =>
    apiClient.delete<void>(`/business-profiles/${id}`),

  getPublicProfile: (slug: string) =>
    apiClient.get<PublicBusinessProfile>(
      `/public/profiles/${encodeURIComponent(slug.trim().toLowerCase())}`
    ),
};
