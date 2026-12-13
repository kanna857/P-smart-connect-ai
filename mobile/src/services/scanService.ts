import { Platform } from 'react-native';

import { apiClient } from '@/src/services/apiClient';
import { buildNativeFilePart } from '@/src/services/multipartUpload';
import type {
  CapturedCardSide,
  CardSide,
  ExtractedContactRecord,
  OCRResultsRecord,
  PreparedCardScan,
  ProcessScanPayload,
  ScannedCardRecord,
  SignedCardImageResponse,
  UpdateExtractedContactPayload,
} from '@/src/types/api';

async function appendCardImage(
  formData: FormData,
  fieldName: 'front_image' | 'back_image',
  side: CapturedCardSide
): Promise<void> {
  if (Platform.OS === 'web') {
    const response = await fetch(side.uri);
    const blob = await response.blob();
    formData.append(fieldName, blob, side.fileName);
    return;
  }

  const filePart = buildNativeFilePart({
    uri: side.uri,
    fileName: side.fileName,
    mimeType: side.mimeType,
    fallbackBaseName: fieldName,
  });

  formData.append(fieldName, filePart as unknown as Blob);
}

export const scanService = {
  async uploadScan(
    scan: PreparedCardScan,
    onUploadProgress?: (percent: number) => void
  ): Promise<ScannedCardRecord> {
    const formData = new FormData();
    await appendCardImage(formData, 'front_image', scan.front);

    if (scan.back) {
      await appendCardImage(formData, 'back_image', scan.back);
    }

    formData.append('capture_source', scan.captureSource);
    if (scan.front.width) {
      formData.append('front_width_px', String(scan.front.width));
    }
    if (scan.front.height) {
      formData.append('front_height_px', String(scan.front.height));
    }
    if (scan.back?.width) {
      formData.append('back_width_px', String(scan.back.width));
    }
    if (scan.back?.height) {
      formData.append('back_height_px', String(scan.back.height));
    }

    return apiClient.post<ScannedCardRecord>('/scans/upload', formData, {
      timeoutMs: 45_000,
      onUploadProgress,
    });
  },

  listScans(): Promise<ScannedCardRecord[]> {
    return apiClient.get<ScannedCardRecord[]>('/scans');
  },

  getScan(scanId: string): Promise<ScannedCardRecord> {
    return apiClient.get<ScannedCardRecord>(`/scans/${scanId}`);
  },

  processScan(
    scanId: string,
    payload: ProcessScanPayload = {}
  ): Promise<ExtractedContactRecord> {
    return apiClient.post<ExtractedContactRecord>(`/scans/${scanId}/process`, payload, {
      timeoutMs: 120_000,
    });
  },

  retryScan(
    scanId: string,
    payload: ProcessScanPayload = {}
  ): Promise<ExtractedContactRecord> {
    return apiClient.post<ExtractedContactRecord>(`/scans/${scanId}/retry`, payload, {
      timeoutMs: 120_000,
    });
  },

  getOcrResults(scanId: string): Promise<OCRResultsRecord> {
    return apiClient.get<OCRResultsRecord>(`/scans/${scanId}/ocr`);
  },

  getExtractionResults(scanId: string): Promise<ExtractedContactRecord> {
    return apiClient.get<ExtractedContactRecord>(`/scans/${scanId}/extraction`);
  },

  updateExtractedContact(
    scanId: string,
    payload: UpdateExtractedContactPayload
  ): Promise<ExtractedContactRecord> {
    return apiClient.patch<ExtractedContactRecord>(`/scans/${scanId}/extraction`, payload);
  },

  getSignedImageUrl(scanId: string, side: CardSide): Promise<SignedCardImageResponse> {
    return apiClient.get<SignedCardImageResponse>(`/scans/${scanId}/image/${side}`);
  },
};
