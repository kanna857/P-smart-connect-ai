import type { CreateContactRecord } from 'expo-contacts';

export type NativePermissionState =
  | 'granted'
  | 'denied'
  | 'permanently_denied'
  | 'unavailable';

export interface NativeContactInput {
  fullName: string;
  firstName?: string | null;
  lastName?: string | null;
  jobTitle?: string | null;
  companyName?: string | null;
  emails: string[];
  phones: string[];
  websites: string[];
  linkedinUrl?: string | null;
  address?: string | null;
  notes?: string | null;
}

export interface NativeSaveResult {
  saved: boolean;
  permissionState: NativePermissionState;
  nativeContactId?: string;
  message: string;
}

export interface NativePermissionResponseLike {
  granted: boolean;
  canAskAgain?: boolean;
}

export interface NativeContactsDriver {
  platformOS: string;
  getPermissionsAsync?: () => Promise<NativePermissionResponseLike>;
  requestPermissionsAsync?: () => Promise<NativePermissionResponseLike>;
  createContact?: (record: CreateContactRecord) => Promise<{ id?: string }>;
}

export function classifyNativePermissionResponse(
  perm: NativePermissionResponseLike | null | undefined
): NativePermissionState {
  if (!perm) return 'unavailable';
  if (perm.granted) return 'granted';
  return perm.canAskAgain === false ? 'permanently_denied' : 'denied';
}

export function splitNativeContactName(
  fullName: string,
  first?: string | null,
  last?: string | null
): { givenName: string; familyName?: string } {
  const cleanFirst = (first ?? '').trim();
  const cleanLast = (last ?? '').trim();
  if (cleanFirst || cleanLast) {
    return { givenName: cleanFirst || fullName.trim(), familyName: cleanLast || undefined };
  }
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length <= 1) {
    return { givenName: parts[0] ?? 'Contact', familyName: undefined };
  }
  return {
    givenName: parts.slice(0, -1).join(' '),
    familyName: parts[parts.length - 1],
  };
}

export function buildNativeContactRecord(input: NativeContactInput): CreateContactRecord {
  const { givenName, familyName } = splitNativeContactName(
    input.fullName,
    input.firstName,
    input.lastName
  );

  const phones = input.phones
    .map((num) => num.trim())
    .filter(Boolean)
    .map((num, idx) => ({
      label: idx === 0 ? 'work' : 'mobile',
      number: num,
    }));

  const emails = input.emails
    .map((addr) => addr.trim())
    .filter(Boolean)
    .map((addr, idx) => ({
      label: idx === 0 ? 'work' : 'other',
      address: addr,
    }));

  const urlAddresses = [
    ...input.websites.map((u) => ({ label: 'work', url: u.trim() })),
    ...(input.linkedinUrl?.trim()
      ? [{ label: 'LinkedIn', url: input.linkedinUrl.trim() }]
      : []),
  ].filter((item) => item.url.length > 0);

  return {
    givenName,
    ...(familyName ? { familyName } : {}),
    ...(input.companyName?.trim() ? { company: input.companyName.trim() } : {}),
    ...(input.jobTitle?.trim() ? { jobTitle: input.jobTitle.trim() } : {}),
    ...(input.notes?.trim() ? { note: input.notes.trim() } : {}),
    ...(phones.length > 0 ? { phones } : {}),
    ...(emails.length > 0 ? { emails } : {}),
    ...(urlAddresses.length > 0 ? { urlAddresses } : {}),
    ...(input.address?.trim()
      ? {
          addresses: [
            {
              label: 'work',
              street: input.address.trim(),
            },
          ],
        }
      : {}),
  };
}

export async function runNativePhonebookSave(
  input: NativeContactInput,
  driver: NativeContactsDriver
): Promise<NativeSaveResult> {
  if (driver.platformOS === 'web') {
    return {
      saved: false,
      permissionState: 'unavailable',
      message:
        'Native address book integration is only supported on Android and iOS devices. Saved inside SmartConnect AI vault instead.',
    };
  }

  if (
    typeof driver.requestPermissionsAsync !== 'function' ||
    typeof driver.createContact !== 'function'
  ) {
    return {
      saved: false,
      permissionState: 'unavailable',
      message:
        'Native Contacts runtime is unavailable in this build. Contact remains safely stored inside SmartConnect AI.',
    };
  }

  const permResp = await driver.requestPermissionsAsync();
  const permission = classifyNativePermissionResponse(permResp);
  if (permission !== 'granted') {
    return {
      saved: false,
      permissionState: permission,
      message:
        permission === 'permanently_denied'
          ? 'Contacts permission is permanently denied in device settings. Open Settings to allow access, or keep saved in SmartConnect AI only.'
          : 'Contacts permission was denied. Your contact was not added to your phonebook, and remains safe in SmartConnect AI.',
    };
  }

  const record = buildNativeContactRecord(input);
  try {
    const created = await driver.createContact(record);
    return {
      saved: true,
      permissionState: 'granted',
      nativeContactId: created?.id ? String(created.id) : undefined,
      message: `Saved "${input.fullName}" to your ${
        driver.platformOS === 'ios' ? 'iPhone' : 'Android'
      } address book.`,
    };
  } catch (err) {
    return {
      saved: false,
      permissionState: 'granted',
      message:
        err instanceof Error
          ? `Unable to write to native address book: ${err.message}`
          : 'Failed to create native phonebook contact.',
    };
  }
}
