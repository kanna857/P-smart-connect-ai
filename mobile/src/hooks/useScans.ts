import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { scanService } from '@/src/services/scanService';
import { useAuthStore } from '@/src/store/useAuthStore';
import type {
  CardSide,
  PreparedCardScan,
  ProcessScanPayload,
  UpdateExtractedContactPayload,
} from '@/src/types/api';

export function useCardScans() {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['scans', accessToken],
    queryFn: scanService.listScans,
    enabled: Boolean(accessToken),
    retry: 1,
  });
}

export function useScanDetail(scanId: string) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['scan', scanId, accessToken],
    queryFn: () => scanService.getScan(scanId),
    enabled: Boolean(accessToken && scanId),
    retry: 1,
  });
}

export function useScanOcrResults(scanId: string) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['scan-ocr', scanId, accessToken],
    queryFn: () => scanService.getOcrResults(scanId),
    enabled: Boolean(accessToken && scanId),
    retry: 1,
  });
}

export function useScanExtraction(scanId: string, enabled = true) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['scan-extraction', scanId, accessToken],
    queryFn: () => scanService.getExtractionResults(scanId),
    enabled: Boolean(accessToken && scanId && enabled),
    retry: false,
  });
}

export function useSignedCardImageUrl(scanId: string, side: CardSide, enabled = true) {
  const accessToken = useAuthStore((s) => s.session?.access_token);
  return useQuery({
    queryKey: ['scan-image', scanId, side, accessToken],
    queryFn: () => scanService.getSignedImageUrl(scanId, side),
    enabled: Boolean(accessToken && scanId && enabled),
    staleTime: 180_000,
    retry: 1,
  });
}

export function useUploadCardScan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (
      input:
        | PreparedCardScan
        | { scan: PreparedCardScan; onUploadProgress?: (percent: number) => void }
    ) =>
      'scan' in input
        ? scanService.uploadScan(input.scan, input.onUploadProgress)
        : scanService.uploadScan(input),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['scans'] });
    },
  });
}

export function useProcessCardScan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ scanId, payload }: { scanId: string; payload?: ProcessScanPayload }) =>
      scanService.processScan(scanId, payload),
    onSuccess: (data, vars) => {
      queryClient.setQueryData(['scan-extraction', vars.scanId], data);
      void queryClient.invalidateQueries({ queryKey: ['scans'] });
      void queryClient.invalidateQueries({ queryKey: ['scan', vars.scanId] });
      void queryClient.invalidateQueries({ queryKey: ['scan-ocr', vars.scanId] });
      void queryClient.invalidateQueries({ queryKey: ['scan-extraction', vars.scanId] });
    },
  });
}

export function useRetryCardScan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ scanId, payload }: { scanId: string; payload?: ProcessScanPayload }) =>
      scanService.retryScan(scanId, payload),
    onSuccess: (_data, vars) => {
      void queryClient.invalidateQueries({ queryKey: ['scans'] });
      void queryClient.invalidateQueries({ queryKey: ['scan', vars.scanId] });
      void queryClient.invalidateQueries({ queryKey: ['scan-ocr', vars.scanId] });
      void queryClient.invalidateQueries({ queryKey: ['scan-extraction', vars.scanId] });
    },
  });
}

export function useUpdateExtractedContact() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      scanId,
      payload,
    }: {
      scanId: string;
      payload: UpdateExtractedContactPayload;
    }) => scanService.updateExtractedContact(scanId, payload),
    onSuccess: (_data, vars) => {
      void queryClient.invalidateQueries({ queryKey: ['scan-extraction', vars.scanId] });
    },
  });
}
