import { apiClient } from '@/src/services/apiClient';
import type {
  ConnectionCreatePayload,
  ConnectionDetailResponse,
  ConnectionListResponse,
  ProfileConnectionStatus,
} from '@/src/types/api';

function buildQuery(params?: { q?: string; limit?: number; offset?: number }): string {
  const query = new URLSearchParams();
  if (params?.q?.trim()) query.set('q', params.q.trim());
  if (params?.limit !== undefined) query.set('limit', String(params.limit));
  if (params?.offset !== undefined) query.set('offset', String(params.offset));
  const raw = query.toString();
  return raw ? `?${raw}` : '';
}

export const connectionService = {
  getStatusForProfile: (profileId: string) =>
    apiClient.get<ProfileConnectionStatus>(`/connections/status/by-profile/${profileId}`),

  sendRequest: (payload: ConnectionCreatePayload) =>
    apiClient.post<ConnectionDetailResponse>('/connections', payload),

  listIncoming: (params?: { q?: string; limit?: number; offset?: number }) =>
    apiClient.get<ConnectionListResponse>(`/connections/incoming${buildQuery(params)}`),

  listOutgoing: (params?: { q?: string; limit?: number; offset?: number }) =>
    apiClient.get<ConnectionListResponse>(`/connections/outgoing${buildQuery(params)}`),

  listAccepted: (params?: { q?: string; limit?: number; offset?: number }) =>
    apiClient.get<ConnectionListResponse>(`/connections${buildQuery(params)}`),

  getDetail: (connectionId: string) =>
    apiClient.get<ConnectionDetailResponse>(`/connections/${connectionId}`),

  acceptRequest: (connectionId: string, sharedProfileId?: string | null) =>
    apiClient.post<ConnectionDetailResponse>(`/connections/${connectionId}/accept`, {
      shared_profile_id: sharedProfileId ?? null,
    }),

  rejectRequest: (connectionId: string) =>
    apiClient.post<ConnectionDetailResponse>(`/connections/${connectionId}/reject`, {}),

  cancelConnection: (connectionId: string) =>
    apiClient.post<ConnectionDetailResponse>(`/connections/${connectionId}/cancel`, {}),

  updateSharedProfile: (connectionId: string, sharedProfileId: string | null) =>
    apiClient.patch<ConnectionDetailResponse>(
      `/connections/${connectionId}/shared-profile`,
      { shared_profile_id: sharedProfileId }
    ),
};
