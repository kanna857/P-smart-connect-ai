import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { connectionService } from '@/src/services/connectionService';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { ConnectionCreatePayload } from '@/src/types/api';

export function useProfileConnectionStatus(profileId: string) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['connection-status', profileId, accessToken],
    queryFn: () => connectionService.getStatusForProfile(profileId),
    enabled: Boolean(accessToken && profileId),
    retry: 1,
  });
}

export function useIncomingRequests(params?: { q?: string; limit?: number; offset?: number }) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: [
      'connections',
      'incoming',
      accessToken,
      params?.q ?? '',
      params?.limit ?? 20,
      params?.offset ?? 0,
    ],
    queryFn: () => connectionService.listIncoming(params),
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function useOutgoingRequests(params?: { q?: string; limit?: number; offset?: number }) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: [
      'connections',
      'outgoing',
      accessToken,
      params?.q ?? '',
      params?.limit ?? 20,
      params?.offset ?? 0,
    ],
    queryFn: () => connectionService.listOutgoing(params),
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function useMyConnections(params?: { q?: string; limit?: number; offset?: number }) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: [
      'connections',
      'accepted',
      accessToken,
      params?.q ?? '',
      params?.limit ?? 20,
      params?.offset ?? 0,
    ],
    queryFn: () => connectionService.listAccepted(params),
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function useConnectionDetail(connectionId: string) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['connection-detail', connectionId, accessToken],
    queryFn: () => connectionService.getDetail(connectionId),
    enabled: Boolean(accessToken && connectionId),
    retry: 1,
  });
}

export function useConnectionMutations() {
  const queryClient = useQueryClient();

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ['connections'] });
    void queryClient.invalidateQueries({ queryKey: ['connection-detail'] });
    void queryClient.invalidateQueries({ queryKey: ['connection-status'] });
    void queryClient.invalidateQueries({ queryKey: ['discover-profile-detail'] });
  };

  const sendRequest = useMutation({
    mutationFn: (payload: ConnectionCreatePayload) => connectionService.sendRequest(payload),
    onSuccess: invalidateAll,
  });

  const acceptRequest = useMutation({
    mutationFn: ({
      connectionId,
      sharedProfileId,
    }: {
      connectionId: string;
      sharedProfileId?: string | null;
    }) => connectionService.acceptRequest(connectionId, sharedProfileId),
    onSuccess: invalidateAll,
  });

  const rejectRequest = useMutation({
    mutationFn: (connectionId: string) => connectionService.rejectRequest(connectionId),
    onSuccess: invalidateAll,
  });

  const cancelConnection = useMutation({
    mutationFn: (connectionId: string) => connectionService.cancelConnection(connectionId),
    onSuccess: invalidateAll,
  });

  const updateSharedProfile = useMutation({
    mutationFn: ({
      connectionId,
      sharedProfileId,
    }: {
      connectionId: string;
      sharedProfileId: string | null;
    }) => connectionService.updateSharedProfile(connectionId, sharedProfileId),
    onSuccess: invalidateAll,
  });

  return {
    sendRequest,
    acceptRequest,
    rejectRequest,
    cancelConnection,
    updateSharedProfile,
  };
}
