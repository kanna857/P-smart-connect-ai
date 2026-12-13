import { Platform } from 'react-native';
import * as FileSystem from 'expo-file-system/legacy';

import type { CaptureSource, CapturedCardSide, CardSide, PreparedCardScan } from '@/src/types/api';

export const MAX_SCAN_IMAGE_BYTES = 10 * 1024 * 1024; // 10 MB

export function normalizeCardImageMime(
  mimeType?: string | null,
  fileNameOrUri?: string | null
): 'image/jpeg' | 'image/png' | null {
  const mime = (mimeType ?? '').split(';')[0].trim().toLowerCase();
  if (mime === 'image/png') return 'image/png';
  if (mime === 'image/jpeg' || mime === 'image/jpg') return 'image/jpeg';

  const target = (fileNameOrUri ?? '').split('?')[0].trim().toLowerCase();
  if (target.endsWith('.png') || target.startsWith('data:image/png')) return 'image/png';
  if (
    target.endsWith('.jpg') ||
    target.endsWith('.jpeg') ||
    target.startsWith('data:image/jpeg') ||
    target.startsWith('data:image/jpg')
  ) {
    return 'image/jpeg';
  }
  return null;
}

export async function resolveImageFileSize(
  uri: string,
  knownFileSize?: number | null
): Promise<number | null> {
  if (typeof knownFileSize === 'number' && knownFileSize > 0) {
    return knownFileSize;
  }
  if (Platform.OS === 'web') {
    if (uri.startsWith('data:')) {
      const base64 = uri.split(',')[1] ?? '';
      return Math.floor((base64.length * 3) / 4);
    }
    return null;
  }
  try {
    const info = await FileSystem.getInfoAsync(uri);
    if (info.exists && typeof info.size === 'number') {
      return info.size;
    }
  } catch {
    return null;
  }
  return null;
}

export async function validateAndBuildCardSide(params: {
  side: CardSide;
  uri: string;
  mimeType?: string | null;
  fileName?: string | null;
  fileSize?: number | null;
  width?: number | null;
  height?: number | null;
  source: 'camera' | 'gallery';
}): Promise<CapturedCardSide> {
  const normalizedMime = normalizeCardImageMime(
    params.mimeType,
    params.fileName ?? params.uri
  );
  if (!normalizedMime) {
    throw new Error(
      'Unsupported image format. Please choose or capture a JPEG or PNG business card image.'
    );
  }

  const sizeBytes = await resolveImageFileSize(params.uri, params.fileSize);
  if (sizeBytes !== null && sizeBytes <= 0) {
    throw new Error('Selected image file is empty.');
  }
  if (sizeBytes !== null && sizeBytes > MAX_SCAN_IMAGE_BYTES) {
    throw new Error('Image exceeds the 10 MB maximum file size limit.');
  }

  const ext = normalizedMime === 'image/png' ? 'png' : 'jpg';
  const defaultName = `${params.side}-card.${ext}`;

  return {
    side: params.side,
    uri: params.uri,
    mimeType: normalizedMime,
    fileName: params.fileName?.trim() || defaultName,
    fileSizeBytes: sizeBytes,
    width: typeof params.width === 'number' ? params.width : null,
    height: typeof params.height === 'number' ? params.height : null,
    source: params.source,
  };
}

export function buildPreparedCardScan(
  front: CapturedCardSide,
  back: CapturedCardSide | null
): PreparedCardScan {
  let captureSource: CaptureSource = front.source;
  if (back && back.source !== front.source) {
    captureSource = 'mixed';
  }
  return {
    front,
    back,
    captureSource,
    capturedAt: new Date().toISOString(),
  };
}

export function formatBytes(bytes: number | null): string {
  if (bytes === null || bytes <= 0) return 'Size unknown';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
