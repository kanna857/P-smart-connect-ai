import { Platform } from 'react-native';

import { apiClient } from '@/src/services/apiClient';
import { buildNativeFilePart } from '@/src/services/multipartUpload';
import type {
  BusinessProfile,
  BusinessProfileInput,
  DiscoverProfessionalsResponse,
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
    headline?: string;
    industry?: string;
    location?: string;
    skills?: string[];
    is_discoverable?: boolean;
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
    is_discoverable?: boolean;
    notification_preferences?: Record<string, boolean>;
  }) => apiClient.patch<PersonalProfile>('/profiles/me/privacy', payload),

  uploadAvatar: async (asset: {
    uri: string;
    mimeType?: string | null;
    fileName?: string | null;
  }) => {
    const formData = new FormData();
    const rawMime = (asset.mimeType ?? 'image/jpeg').split(';')[0].trim().toLowerCase();
    const normalizedMime: 'image/jpeg' | 'image/png' | 'image/webp' =
      rawMime === 'image/png'
        ? 'image/png'
        : rawMime === 'image/webp'
          ? 'image/webp'
          : 'image/jpeg';

    if (Platform.OS === 'web') {
      const response = await fetch(asset.uri);
      const blob = await response.blob();
      formData.append('file', blob, asset.fileName || 'avatar.jpg');
    } else {
      const filePart = buildNativeFilePart({
        uri: asset.uri,
        fileName: asset.fileName,
        mimeType: normalizedMime,
        fallbackBaseName: 'avatar',
      });
      formData.append('file', filePart as unknown as Blob);
    }
    return apiClient.post<PersonalProfile>('/profiles/me/avatar', formData, {
      timeoutMs: 30_000,
    });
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

  discoverProfessionals: (params?: {
    q?: string;
    skill?: string;
    industry?: string;
    location?: string;
    limit?: number;
    offset?: number;
  }): Promise<DiscoverProfessionalsResponse> => {
    const query = new URLSearchParams();
    if (params?.q?.trim()) query.set('q', params.q.trim());
    if (params?.skill?.trim()) query.set('skill', params.skill.trim());
    if (params?.industry?.trim()) query.set('industry', params.industry.trim());
    if (params?.location?.trim()) query.set('location', params.location.trim());
    if (params?.limit !== undefined) query.set('limit', String(params.limit));
    if (params?.offset !== undefined) query.set('offset', String(params.offset));
    const suffix = query.toString() ? `?${query.toString()}` : '';
    return apiClient.get<DiscoverProfessionalsResponse>(`/discover${suffix}`);
  },

  getDiscoverProfileDetail: (profileId: string): Promise<PublicBusinessProfile> =>
    apiClient.get<PublicBusinessProfile>(`/discover/profiles/${profileId}`),
};
