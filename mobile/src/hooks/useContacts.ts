import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { contactService } from '@/src/services/contactService';
import { useAuthStore } from '@/src/store/useAuthStore';
import type {
  ContactCategory,
  ContactEnrichmentPayload,
  ContactInteractionCreatePayload,
  ContactInteractionUpdatePayload,
  ContactSortBy,
  DuplicateCheckPayload,
  SavedContactCreatePayload,
  SavedContactUpdatePayload,
} from '@/src/types/api';

export function useSavedContacts(params?: {
  search?: string;
  tag?: string;
  tags?: string[];
  category?: ContactCategory;
  favoritesOnly?: boolean;
  recentOnly?: boolean;
  sortBy?: ContactSortBy;
}) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  const tagKey = (params?.tags ?? []).join(',');
  return useQuery({
    queryKey: [
      'saved-contacts',
      accessToken,
      params?.search ?? '',
      params?.tag ?? '',
      tagKey,
      params?.category ?? '',
      Boolean(params?.favoritesOnly),
      Boolean(params?.recentOnly),
      params?.sortBy ?? 'recent',
    ],
    queryFn: () => contactService.listContacts(params),
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function useContactFacets() {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['contact-facets', accessToken],
    queryFn: () => contactService.getFacets(),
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

export function useEnrichContact() {
  return useMutation({
    mutationFn: (payload: ContactEnrichmentPayload) => contactService.enrichContact(payload),
  });
}

export function useSaveContact() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: SavedContactCreatePayload) => contactService.saveContact(payload),
    onSuccess: (saved) => {
      queryClient.setQueryData(['saved-contact', saved.id], saved);
      void queryClient.invalidateQueries({ queryKey: ['saved-contacts'] });
      void queryClient.invalidateQueries({ queryKey: ['contact-facets'] });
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
      void queryClient.invalidateQueries({ queryKey: ['contact-facets'] });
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
      void queryClient.invalidateQueries({ queryKey: ['contact-facets'] });
    },
  });
}

export function useContactInteractions(contactId: string) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['contact-interactions', contactId, accessToken],
    queryFn: () => contactService.listInteractions(contactId),
    enabled: Boolean(accessToken && contactId),
    retry: 1,
  });
}

export function useCreateInteraction(contactId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ContactInteractionCreatePayload) =>
      contactService.createInteraction(contactId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['contact-interactions', contactId] });
    },
  });
}

export function useUpdateInteraction(contactId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      interactionId,
      payload,
    }: {
      interactionId: string;
      payload: ContactInteractionUpdatePayload;
    }) => contactService.updateInteraction(contactId, interactionId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['contact-interactions', contactId] });
    },
  });
}

export function useDeleteInteraction(contactId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (interactionId: string) =>
      contactService.deleteInteraction(contactId, interactionId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['contact-interactions', contactId] });
    },
  });
}
