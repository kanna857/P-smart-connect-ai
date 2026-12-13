import { apiClient } from '@/src/services/apiClient';
import type {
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

  saveContact(payload: SavedContactCreatePayload): Promise<SavedContactRecord> {
    return apiClient.post<SavedContactRecord>('/contacts', payload);
  },

  listContacts(params?: {
    search?: string;
    tag?: string;
    recentOnly?: boolean;
  }): Promise<SavedContactRecord[]> {
    const query = new URLSearchParams();
    if (params?.search?.trim()) query.set('search', params.search.trim());
    if (params?.tag?.trim()) query.set('tag', params.tag.trim());
    if (params?.recentOnly) query.set('recent_only', 'true');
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
