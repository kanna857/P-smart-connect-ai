/**
 * On-device OCR adapter using Google ML Kit (Android) / Apple Vision (iOS)
 * via `expo-text-extractor` when compiled into a custom Expo Dev / Production build.
 *
 * Inside Expo Go or unsupported runtimes (including web), this safely returns `null`
 * so the backend runs server-side RapidOCR extraction transparently.
 */

export interface OnDeviceOcrResult {
  provider: string;
  lines: string[];
}

export async function tryOnDeviceOcr(uri: string): Promise<OnDeviceOcrResult | null> {
  try {
    const extractor = await import('expo-text-extractor');
    if (!extractor?.isSupported || typeof extractor.extractTextFromImage !== 'function') {
      return null;
    }
    const rawBlocks = await extractor.extractTextFromImage(uri);
    if (!Array.isArray(rawBlocks)) {
      return null;
    }
    const lines = rawBlocks
      .flatMap((block) => String(block).split(/\r?\n/))
      .map((line) => line.trim())
      .filter((line) => line.length > 0);

    if (lines.length === 0) {
      return null;
    }

    return {
      provider: 'on-device-mlkit',
      lines,
    };
  } catch {
    // Expected inside Expo Go where native ExpoTextExtractor binary is absent.
    return null;
  }
}
