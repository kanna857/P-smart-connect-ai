import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo-modules-core';

import {
  resolveOptionalTextExtractor,
  runOnDeviceOcrWithFallback,
  type NativeTextExtractorShape,
  type OnDeviceOcrResult,
} from '@/src/services/onDeviceOcrMapper';

export type { OnDeviceOcrResult } from '@/src/services/onDeviceOcrMapper';

function getNativeTextExtractor(): NativeTextExtractorShape | null {
  if (Platform.OS === 'web') {
    return null;
  }
  return requireOptionalNativeModule<NativeTextExtractorShape>('ExpoTextExtractor');
}

export function isOnDeviceOcrAvailable(): boolean {
  if (Platform.OS === 'web') {
    return false;
  }
  return resolveOptionalTextExtractor(getNativeTextExtractor) !== null;
}

/**
 * Attempts on-device OCR via `ExpoTextExtractor` only when the native module
 * is compiled into the current runtime (custom Android/iOS dev build).
 *
 * Inside Expo Go, `requireOptionalNativeModule` safely returns `null` without
 * throwing `Cannot find native module 'ExpoTextExtractor'`, automatically routing
 * extraction through the FastAPI backend + RapidOCR AI Engine.
 */
export async function tryOnDeviceOcr(uri: string): Promise<OnDeviceOcrResult | null> {
  return runOnDeviceOcrWithFallback(uri, Platform.OS, getNativeTextExtractor);
}
