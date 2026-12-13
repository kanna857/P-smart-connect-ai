import { Linking, Platform } from 'react-native';

import {
  classifyNativePermissionResponse,
  runNativePhonebookSave,
  type NativeContactInput,
  type NativePermissionState,
  type NativeSaveResult,
} from '@/src/services/nativeContactMapper';

export type {
  NativeContactInput,
  NativePermissionState,
  NativeSaveResult,
} from '@/src/services/nativeContactMapper';

export async function getNativeContactsPermissionStatus(): Promise<NativePermissionState> {
  if (Platform.OS === 'web') {
    return 'unavailable';
  }
  try {
    const ContactsModule = await import('expo-contacts');
    if (typeof ContactsModule.getPermissionsAsync !== 'function') {
      return 'unavailable';
    }
    const perm = await ContactsModule.getPermissionsAsync();
    return classifyNativePermissionResponse(perm);
  } catch {
    return 'unavailable';
  }
}

export async function openDeviceContactSettings(): Promise<void> {
  await Linking.openSettings();
}

/**
 * Explicitly creates ONE verified contact in the device address book ONLY when triggered
 * by user consent. Never reads or uploads existing device phonebook contacts.
 */
export async function saveToNativePhonebook(
  input: NativeContactInput
): Promise<NativeSaveResult> {
  if (Platform.OS === 'web') {
    return runNativePhonebookSave(input, { platformOS: 'web' });
  }

  try {
    const ContactsModule = await import('expo-contacts');
    const createFn = ContactsModule.Contact?.create?.bind(ContactsModule.Contact);
    return await runNativePhonebookSave(input, {
      platformOS: Platform.OS,
      getPermissionsAsync: ContactsModule.getPermissionsAsync,
      requestPermissionsAsync: ContactsModule.requestPermissionsAsync,
      createContact: createFn,
    });
  } catch {
    return runNativePhonebookSave(input, { platformOS: Platform.OS });
  }
}
