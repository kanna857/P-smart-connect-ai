/**
 * Pure testable adapter around ExpoTextExtractor native module detection.
 *
 * Uses optional module lookup so Expo Go (which does not bundle `ExpoTextExtractor`)
 * never executes `requireNativeModule('ExpoTextExtractor')` and never throws.
 */

export interface NativeTextExtractorShape {
  isSupported?: boolean;
  extractTextFromImage?: (uri: string) => Promise<string[]>;
}

export interface OnDeviceOcrResult {
  provider: string;
  lines: string[];
}

export function resolveOptionalTextExtractor(
  getOptionalModule: () => NativeTextExtractorShape | null
): NativeTextExtractorShape | null {
  try {
    const mod = getOptionalModule();
    if (!mod || mod.isSupported !== true || typeof mod.extractTextFromImage !== 'function') {
      return null;
    }
    return mod;
  } catch {
    return null;
  }
}

export async function runOnDeviceOcrWithFallback(
  uri: string,
  platformOS: string,
  getOptionalModule: () => NativeTextExtractorShape | null
): Promise<OnDeviceOcrResult | null> {
  if (platformOS === 'web') {
    return null;
  }

  const extractor = resolveOptionalTextExtractor(getOptionalModule);
  if (!extractor || typeof extractor.extractTextFromImage !== 'function') {
    return null;
  }

  try {
    const processedUri = uri.replace(/^file:\/\//, '');
    const rawBlocks = await extractor.extractTextFromImage(processedUri);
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
    return null;
  }
}
