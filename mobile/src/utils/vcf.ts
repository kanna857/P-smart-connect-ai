import { Platform } from 'react-native';
import * as FileSystem from 'expo-file-system/legacy';
import * as Sharing from 'expo-sharing';

import type {
  BusinessProfile,
  PublicBusinessProfile,
  SavedContactRecord,
  VcfPrivacyOptions,
} from '@/src/types/api';

function escapeVcf(value: string): string {
  return value
    .replace(/\\/g, '\\\\')
    .replace(/;/g, '\\;')
    .replace(/,/g, '\\,')
    .replace(/\r?\n/g, '\\n');
}

function splitName(displayName: string): { first: string; last: string } {
  const parts = displayName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return { first: '', last: '' };
  if (parts.length === 1) return { first: parts[0], last: '' };
  return {
    first: parts.slice(0, -1).join(' '),
    last: parts[parts.length - 1],
  };
}

export function buildVcfContent(
  profile: BusinessProfile | PublicBusinessProfile,
  respectPrivacy = false
): string {
  const { first, last } = splitName(profile.display_name);
  const lines = [
    'BEGIN:VCARD',
    'VERSION:3.0',
    `FN:${escapeVcf(profile.display_name)}`,
    `N:${escapeVcf(last)};${escapeVcf(first)};;;`,
  ];

  const isFull = (p: BusinessProfile | PublicBusinessProfile): p is BusinessProfile =>
    'show_email' in p;

  const showCompany = !respectPrivacy || !isFull(profile) || profile.show_company;
  if (showCompany && profile.company_name) {
    const org = profile.department
      ? `${escapeVcf(profile.company_name)};${escapeVcf(profile.department)}`
      : escapeVcf(profile.company_name);
    lines.push(`ORG:${org}`);
  }
  const showLocation =
    !respectPrivacy || !isFull(profile) || (profile.show_location ?? true);
  if (showLocation && profile.office_location) {
    lines.push(`ADR;TYPE=WORK:;;${escapeVcf(profile.office_location)};;;;`);
  }
  if (profile.job_title) {
    lines.push(`TITLE:${escapeVcf(profile.job_title)}`);
  }

  const showEmail = !respectPrivacy || !isFull(profile) || profile.show_email;
  if (showEmail && profile.work_email) {
    lines.push(`EMAIL;TYPE=INTERNET,WORK:${escapeVcf(profile.work_email)}`);
  }

  const showPhone = !respectPrivacy || !isFull(profile) || profile.show_phone;
  if (showPhone && profile.work_phone) {
    lines.push(`TEL;TYPE=WORK,VOICE:${escapeVcf(profile.work_phone)}`);
  }

  const showWebsite = !respectPrivacy || !isFull(profile) || profile.show_website;
  if (showWebsite && profile.website_url) {
    lines.push(`URL:${escapeVcf(profile.website_url)}`);
  }

  const notes: string[] = [];
  const showBio = !respectPrivacy || !isFull(profile) || profile.show_bio;
  if (showBio && profile.bio) {
    notes.push(profile.bio);
  }
  const showLinkedin = !respectPrivacy || !isFull(profile) || profile.show_linkedin;
  if (showLinkedin && profile.linkedin_url) {
    notes.push(`LinkedIn: ${profile.linkedin_url}`);
  }
  if (notes.length > 0) {
    lines.push(`NOTE:${escapeVcf(notes.join(' | '))}`);
  }

  lines.push('PRODID:-//SmartConnect AI//Business Card//EN');
  lines.push('END:VCARD');
  return `${lines.join('\r\n')}\r\n`;
}

async function deliverVcfFile(
  filename: string,
  content: string,
  dialogTitle: string
): Promise<{ filename: string; shared: boolean }> {
  if (Platform.OS === 'web') {
    if (typeof window !== 'undefined' && typeof document !== 'undefined') {
      const blob = new Blob([content], { type: 'text/vcard;charset=utf-8' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    }
    return { filename, shared: true };
  }

  const directory = FileSystem.cacheDirectory ?? FileSystem.documentDirectory;
  if (!directory) {
    throw new Error('No writable directory available on this device.');
  }
  const fileUri = `${directory}${filename}`;
  await FileSystem.writeAsStringAsync(fileUri, content, {
    encoding: FileSystem.EncodingType.UTF8,
  });

  const canShare = await Sharing.isAvailableAsync();
  if (canShare) {
    await Sharing.shareAsync(fileUri, {
      mimeType: 'text/vcard',
      dialogTitle,
      UTI: 'public.vcard',
    });
    return { filename, shared: true };
  }

  return { filename, shared: false };
}

export async function exportBusinessCardVcf(
  profile: BusinessProfile | PublicBusinessProfile,
  respectPrivacy = false
): Promise<{ filename: string; shared: boolean }> {
  const safeBase = (profile.public_slug || profile.display_name)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '-')
    .replace(/^-+|-+$/g, '');
  const filename = `${safeBase || 'contact'}.vcf`;
  const content = buildVcfContent(profile, respectPrivacy);
  return deliverVcfFile(filename, content, `Share ${profile.display_name} Contact Card`);
}

export function buildSavedContactVcfContent(
  contact: SavedContactRecord,
  privacy?: Partial<VcfPrivacyOptions>
): string {
  const includeEmail = privacy?.share_email_in_vcf ?? contact.share_email_in_vcf;
  const includePhone = privacy?.share_phone_in_vcf ?? contact.share_phone_in_vcf;
  const includeCompany = privacy?.share_company_in_vcf ?? contact.share_company_in_vcf;
  const includeAddress = privacy?.share_address_in_vcf ?? contact.share_address_in_vcf;
  const includeNotes = privacy?.share_notes_in_vcf ?? contact.share_notes_in_vcf;

  const fallbackParts = splitName(contact.full_name);
  const first = (contact.first_name ?? fallbackParts.first).trim();
  const last = (contact.last_name ?? fallbackParts.last).trim();

  const lines = [
    'BEGIN:VCARD',
    'VERSION:3.0',
    `FN;CHARSET=UTF-8:${escapeVcf(contact.full_name)}`,
    `N;CHARSET=UTF-8:${escapeVcf(last)};${escapeVcf(first)};;;`,
  ];

  if (includeCompany) {
    if (contact.company_name) lines.push(`ORG;CHARSET=UTF-8:${escapeVcf(contact.company_name)}`);
    if (contact.job_title) lines.push(`TITLE;CHARSET=UTF-8:${escapeVcf(contact.job_title)}`);
  }

  if (includePhone) {
    const phones = contact.phones.length > 0 ? contact.phones : contact.primary_phone ? [contact.primary_phone] : [];
    phones.forEach((phone, idx) => {
      if (phone.trim()) {
        lines.push(`TEL;TYPE=${idx === 0 ? 'WORK,VOICE' : 'CELL,VOICE'}:${escapeVcf(phone.trim())}`);
      }
    });
  }

  if (includeEmail) {
    const emails = contact.emails.length > 0 ? contact.emails : contact.primary_email ? [contact.primary_email] : [];
    emails.forEach((email, idx) => {
      if (email.trim()) {
        lines.push(`EMAIL;TYPE=${idx === 0 ? 'INTERNET,WORK' : 'INTERNET'}:${escapeVcf(email.trim())}`);
      }
    });
  }

  if (includeAddress && contact.address) {
    lines.push(`ADR;TYPE=WORK;CHARSET=UTF-8:;;${escapeVcf(contact.address)};;;;`);
  }

  contact.websites.forEach((site) => {
    if (site.trim()) lines.push(`URL:${escapeVcf(site.trim())}`);
  });
  if (contact.linkedin_url) {
    lines.push(`URL;TYPE=LinkedIn:${escapeVcf(contact.linkedin_url)}`);
  }

  if (includeNotes && (contact.notes || contact.tags.length > 0)) {
    const noteParts = [
      ...(contact.notes ? [contact.notes] : []),
      ...(contact.tags.length > 0 ? [`Tags: ${contact.tags.join(', ')}`] : []),
    ];
    lines.push(`NOTE;CHARSET=UTF-8:${escapeVcf(noteParts.join(' | '))}`);
  }

  lines.push('PRODID:-//SmartConnect AI//Saved Contact Vault//EN');
  lines.push('END:VCARD');
  return `${lines.join('\r\n')}\r\n`;
}

export async function exportSavedContactVcf(
  contact: SavedContactRecord,
  vcfContent?: string,
  privacy?: Partial<VcfPrivacyOptions>
): Promise<{ filename: string; shared: boolean }> {
  const safeBase = contact.full_name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '-')
    .replace(/^-+|-+$/g, '');
  const filename = `${safeBase || 'contact'}.vcf`;
  const payload =
    vcfContent && vcfContent.includes('BEGIN:VCARD')
      ? vcfContent
      : buildSavedContactVcfContent(contact, privacy);
  return deliverVcfFile(filename, payload, `Share ${contact.full_name} Contact Card`);
}
