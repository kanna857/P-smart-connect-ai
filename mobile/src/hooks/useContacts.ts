import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { contactService } from '@/src/services/contactService';
import { useAuthStore } from '@/src/store/useAuthStore';
import type {
  DuplicateCheckPayload,
  SavedContactCreatePayload,
  SavedContactUpdatePayload,
} from '@/src/types/api';

export function useSavedContacts(params?: {
  search?: string;
  tag?: string;
  recentOnly?: boolean;
}) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['saved-contacts', accessToken, params?.search ?? '', params?.tag ?? '', Boolean(params?.recentOnly)],
    queryFn: () => contactService.listContacts(params),
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function useSavedContactDetail(contactId: string) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['saved-contact', contactId, accessToken],
    queryFn: () => contactService.getContact(contactId),
    enabled: Boolean(accessToken && contactId),
    retry: 1,
  });
}

export function useCheckDuplicates() {
  return useMutation({
    mutationFn: (payload: DuplicateCheckPayload) => contactService.checkDuplicates(payload),
  });
}

export function useSaveContact() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: SavedContactCreatePayload) => contactService.saveContact(payload),
    onSuccess: (saved) => {
      queryClient.setQueryData(['saved-contact', saved.id], saved);
      void queryClient.invalidateQueries({ queryKey: ['saved-contacts'] });
      void queryClient.invalidateQueries({ queryKey: ['scans'] });
      if (saved.scanned_card_id) {
        void queryClient.invalidateQueries({
          queryKey: ['scan-extraction', saved.scanned_card_id],
        });
      }
    },
  });
}

export function useUpdateSavedContact() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      contactId,
      payload,
    }: {
      contactId: string;
      payload: SavedContactUpdatePayload;
    }) => contactService.updateContact(contactId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['saved-contact', updated.id], updated);
      void queryClient.invalidateQueries({ queryKey: ['saved-contacts'] });
    },
  });
}

export function useDeleteSavedContact() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (contactId: string) => contactService.deleteContact(contactId),
    onSuccess: (_res, contactId) => {
      queryClient.removeQueries({ queryKey: ['saved-contact', contactId] });
      void queryClient.invalidateQueries({ queryKey: ['saved-contacts'] });
    },
  });
}
