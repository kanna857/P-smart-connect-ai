import { apiClient } from '@/src/services/apiClient';
import type {
  ContactCategory,
  ContactEnrichmentPayload,
  ContactEnrichmentResult,
  ContactFacetsResult,
  ContactInteractionCreatePayload,
  ContactInteractionRecord,
  ContactInteractionUpdatePayload,
  ContactSortBy,
  DuplicateCheckPayload,
  DuplicateCheckResult,
  SavedContactCreatePayload,
  SavedContactRecord,
  SavedContactUpdatePayload,
  VcfPrivacyOptions,
} from '@/src/types/api';

export const contactService = {
  checkDuplicates(payload: DuplicateCheckPayload): Promise<DuplicateCheckResult> {
    return apiClient.post<DuplicateCheckResult>('/contacts/check-duplicates', payload);
  },

  enrichContact(payload: ContactEnrichmentPayload): Promise<ContactEnrichmentResult> {
    return apiClient.post<ContactEnrichmentResult>('/contacts/enrich', payload);
  },

  getFacets(): Promise<ContactFacetsResult> {
    return apiClient.get<ContactFacetsResult>('/contacts/facets');
  },

  saveContact(payload: SavedContactCreatePayload): Promise<SavedContactRecord> {
    return apiClient.post<SavedContactRecord>('/contacts', payload);
  },

  listContacts(params?: {
    search?: string;
    tag?: string;
    tags?: string[];
    category?: ContactCategory;
    favoritesOnly?: boolean;
    recentOnly?: boolean;
    sortBy?: ContactSortBy;
    limit?: number;
    offset?: number;
  }): Promise<SavedContactRecord[]> {
    const query = new URLSearchParams();
    if (params?.search?.trim()) query.set('search', params.search.trim());
    if (params?.tag?.trim()) query.set('tag', params.tag.trim());
    (params?.tags ?? []).forEach((t) => {
      if (t.trim()) query.append('tags', t.trim());
    });
    if (params?.category) query.set('category', params.category);
    if (params?.favoritesOnly) query.set('favorites_only', 'true');
    if (params?.recentOnly) query.set('recent_only', 'true');
    if (params?.sortBy) query.set('sort_by', params.sortBy);
    if (params?.limit !== undefined) query.set('limit', String(params.limit));
    if (params?.offset !== undefined) query.set('offset', String(params.offset));
    const suffix = query.toString() ? `?${query.toString()}` : '';
    return apiClient.get<SavedContactRecord[]>(`/contacts${suffix}`);
  },

  getContact(contactId: string): Promise<SavedContactRecord> {
    return apiClient.get<SavedContactRecord>(`/contacts/${contactId}`);
  },

  updateContact(
    contactId: string,
    payload: SavedContactUpdatePayload
  ): Promise<SavedContactRecord> {
    return apiClient.patch<SavedContactRecord>(`/contacts/${contactId}`, payload);
  },

  deleteContact(contactId: string): Promise<{ message: string }> {
    return apiClient.delete<{ message: string }>(`/contacts/${contactId}`);
  },

  listInteractions(contactId: string): Promise<ContactInteractionRecord[]> {
    return apiClient.get<ContactInteractionRecord[]>(`/contacts/${contactId}/interactions`);
  },

  createInteraction(
    contactId: string,
    payload: ContactInteractionCreatePayload
  ): Promise<ContactInteractionRecord> {
    return apiClient.post<ContactInteractionRecord>(
      `/contacts/${contactId}/interactions`,
      payload
    );
  },

  updateInteraction(
    contactId: string,
    interactionId: string,
    payload: ContactInteractionUpdatePayload
  ): Promise<ContactInteractionRecord> {
    return apiClient.patch<ContactInteractionRecord>(
      `/contacts/${contactId}/interactions/${interactionId}`,
      payload
    );
  },

  deleteInteraction(
    contactId: string,
    interactionId: string
  ): Promise<{ message: string }> {
    return apiClient.delete<{ message: string }>(
      `/contacts/${contactId}/interactions/${interactionId}`
    );
  },

  downloadContactVcf(
    contactId: string,
    privacy?: Partial<VcfPrivacyOptions>
  ): Promise<string> {
    const query = new URLSearchParams();
    if (privacy?.share_email_in_vcf !== undefined) {
      query.set('share_email', String(privacy.share_email_in_vcf));
    }
    if (privacy?.share_phone_in_vcf !== undefined) {
      query.set('share_phone', String(privacy.share_phone_in_vcf));
    }
    if (privacy?.share_company_in_vcf !== undefined) {
      query.set('share_company', String(privacy.share_company_in_vcf));
    }
    if (privacy?.share_address_in_vcf !== undefined) {
      query.set('share_address', String(privacy.share_address_in_vcf));
    }
    if (privacy?.share_notes_in_vcf !== undefined) {
      query.set('share_notes', String(privacy.share_notes_in_vcf));
    }
    const suffix = query.toString() ? `?${query.toString()}` : '';
    return apiClient.get<string>(`/contacts/${contactId}/vcf${suffix}`);
  },
};
