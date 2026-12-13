import React, { useMemo, useState } from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import {
  Button,
  Card,
  LoadingView,
  ScannerCameraModal,
  ScreenContainer,
  StatusBadge,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { useCardScans, useProcessCardScan, useUploadCardScan } from '@/src/hooks/useScans';
import { ROUTES } from '@/src/navigation/routes';
import {
  isOnDeviceOcrAvailable,
  tryOnDeviceOcr,
} from '@/src/services/onDeviceOcr';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { CapturedCardSide, CardSide, ScannedCardRecord } from '@/src/types/api';
import {
  buildPreparedCardScan,
  formatBytes,
  validateAndBuildCardSide,
} from '@/src/utils/scanImage';

export function ScannerScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);
  const { data: recentScans, isLoading: scansLoading } = useCardScans();
  const uploadMutation = useUploadCardScan();
  const processMutation = useProcessCardScan();

  const [cameraSide, setCameraSide] = useState<CardSide | null>(null);
  const [frontSide, setFrontSide] = useState<CapturedCardSide | null>(null);
  const [backSide, setBackSide] = useState<CapturedCardSide | null>(null);
  type ProcessingStage = 'idle' | 'ocr_processing' | 'ai_extracting' | 'ready' | 'failed';
  const [scanError, setScanError] = useState<string | null>(null);
  const [extractionError, setExtractionError] = useState<string | null>(null);
  const [processingStage, setProcessingStage] = useState<ProcessingStage>('idle');
  const [ocrEngineLabel, setOcrEngineLabel] = useState<string>(
    'Server RapidOCR fallback'
  );
  const [isRunningExtraction, setIsRunningExtraction] = useState(false);
  const [uploadedRecord, setUploadedRecord] = useState<ScannedCardRecord | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);

  const preparedScan = useMemo(
    () => (frontSide ? buildPreparedCardScan(frontSide, backSide) : null),
    [frontSide, backSide]
  );

  const handleImportFromGallery = async (side: CardSide) => {
    setScanError(null);
    setUploadedRecord(null);
    try {
      const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!perm.granted) {
        setScanError(
          'Photo library access is required to import a business card image. You can enable it in device settings.'
        );
        return;
      }

      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsEditing: false,
        quality: 1,
      });

      if (result.canceled || !result.assets?.[0]) {
        return;
      }

      const asset = result.assets[0];
      const validated = await validateAndBuildCardSide({
        side,
        uri: asset.uri,
        mimeType: asset.mimeType,
        fileName: asset.fileName,
        fileSize: asset.fileSize,
        width: asset.width,
        height: asset.height,
        source: 'gallery',
      });

      if (side === 'front') {
        setFrontSide(validated);
      } else {
        setBackSide(validated);
      }
      setCameraSide(null);
    } catch (err) {
      setScanError(
        err instanceof Error ? err.message : 'Unable to import business card image.'
      );
    }
  };

  const handleAcceptCameraCapture = (captured: CapturedCardSide) => {
    setScanError(null);
    setUploadedRecord(null);
    if (captured.side === 'front') {
      setFrontSide(captured);
    } else {
      setBackSide(captured);
    }
    setCameraSide(null);
  };

  const handleUploadPreparedScan = async () => {
    if (!preparedScan) return;
    setScanError(null);
    setUploadProgress(0);
    try {
      const record = await uploadMutation.mutateAsync({
        scan: preparedScan,
        onUploadProgress: (pct) => setUploadProgress(pct),
      });
      setUploadProgress(null);
      setUploadedRecord(record);
    } catch (err) {
      setUploadProgress(null);
      setScanError(
        err instanceof Error ? err.message : 'Unable to upload scanned card images.'
      );
    }
  };

  const handleResetScan = () => {
    setFrontSide(null);
    setBackSide(null);
    setUploadedRecord(null);
    setScanError(null);
    setExtractionError(null);
    setProcessingStage('idle');
    setIsRunningExtraction(false);
    setUploadProgress(null);
  };

  const handleRunExtraction = async (scanId: string) => {
    if (isRunningExtraction) {
      return;
    }
    setScanError(null);
    setExtractionError(null);
    setIsRunningExtraction(true);
    setProcessingStage('ocr_processing');

    let stageTimer: ReturnType<typeof setTimeout> | null = null;
    try {
      const hasOnDeviceOcr = isOnDeviceOcrAvailable();
      setOcrEngineLabel(
        hasOnDeviceOcr ? 'On-device ML Kit' : 'Server RapidOCR fallback'
      );

      const frontOcr =
        hasOnDeviceOcr && frontSide ? await tryOnDeviceOcr(frontSide.uri) : null;
      const backOcr =
        hasOnDeviceOcr && backSide ? await tryOnDeviceOcr(backSide.uri) : null;
      const resolvedProvider =
        frontOcr?.provider ?? backOcr?.provider ?? 'server-rapidocr';

      if (resolvedProvider === 'server-rapidocr') {
        setOcrEngineLabel('Server RapidOCR fallback');
      }

      stageTimer = setTimeout(() => {
        setProcessingStage((current) =>
          current === 'ocr_processing' ? 'ai_extracting' : current
        );
      }, 1200);

      await processMutation.mutateAsync({
        scanId,
        payload: {
          front_ocr_lines: frontOcr?.lines ?? null,
          back_ocr_lines: backOcr?.lines ?? null,
          client_ocr_provider: resolvedProvider,
        },
      });

      setProcessingStage('ready');
      router.push(ROUTES.SCAN_RESULT(scanId));
    } catch (err) {
      setProcessingStage('failed');
      setExtractionError(
        err instanceof Error ? err.message : 'Unable to extract contact fields.'
      );
    } finally {
      if (stageTimer) {
        clearTimeout(stageTimer);
      }
      setIsRunningExtraction(false);
    }
  };

  const renderSideCard = (
    side: CardSide,
    captured: CapturedCardSide | null,
    optionalLabel: string
  ) => (
    <Card style={styles.sideCard}>
      <View style={styles.sideHeader}>
        <View>
          <Text style={styles.sideTitle}>
            {side === 'front' ? 'Front Side' : 'Back Side'}
          </Text>
          <Text style={styles.sideSubtitle}>{optionalLabel}</Text>
        </View>
        <StatusBadge
          label={captured ? `${captured.source.toUpperCase()} READY` : 'EMPTY'}
          tone={captured ? 'success' : 'blue'}
        />
      </View>

      {captured ? (
        <View style={styles.capturedBody}>
          <Image
            source={{ uri: captured.uri }}
            style={styles.cardThumb}
            resizeMode="cover"
          />
          <View style={styles.metaRow}>
            <Text style={styles.metaText}>{captured.mimeType}</Text>
            <Text style={styles.metaText}>{formatBytes(captured.fileSizeBytes)}</Text>
            {captured.width && captured.height ? (
              <Text style={styles.metaText}>
                {captured.width}×{captured.height}
              </Text>
            ) : null}
          </View>
          <View style={styles.sideActions}>
            <Button
              title="Retake"
              onPress={() => setCameraSide(side)}
              variant="outline"
              style={styles.flexBtn}
              icon={<Ionicons name="camera-outline" size={16} color={COLORS.navy900} />}
            />
            <Button
              title="Replace"
              onPress={() => void handleImportFromGallery(side)}
              variant="outline"
              style={styles.flexBtn}
              icon={<Ionicons name="images-outline" size={16} color={COLORS.navy900} />}
            />
            {side === 'back' ? (
              <Button
                title="Remove"
                onPress={() => setBackSide(null)}
                variant="ghost"
                style={styles.removeBtn}
              />
            ) : null}
          </View>
        </View>
      ) : (
        <View style={styles.emptySideActions}>
          <Button
            title={`Capture ${side === 'front' ? 'Front' : 'Back'} with Camera`}
            onPress={() => setCameraSide(side)}
            variant={side === 'front' ? 'primary' : 'outline'}
            icon={
              <Ionicons
                name="camera-outline"
                size={18}
                color={side === 'front' ? COLORS.textInverse : COLORS.navy900}
              />
            }
          />
          <Button
            title="Import JPEG / PNG from Gallery"
            onPress={() => void handleImportFromGallery(side)}
            variant="ghost"
            icon={<Ionicons name="images-outline" size={18} color={COLORS.blue600} />}
          />
        </View>
      )}
    </Card>
  );

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.title}>Card Scanner</Text>
          <Text style={styles.subtitle}>
            High-resolution front &amp; back capture
          </Text>
        </View>
        <StatusBadge label="OCR + AI Ready" tone="blue" />
      </View>

      <Card variant="navy" style={styles.heroCard}>
        <View style={styles.heroTop}>
          <Ionicons name="scan-outline" size={24} color={COLORS.cyan400} />
          <Text style={styles.heroTitle}>Capture &amp; Extract Card Contacts</Text>
        </View>
        <Text style={styles.heroBody}>
          Capture high-resolution front &amp; back business card photos, then run OCR &amp;
          AI field extraction with confidence scoring and manual review.
        </Text>
      </Card>

      {scanError ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorTitle}>Scanner Notice</Text>
          <Text style={styles.errorText}>{scanError}</Text>
          {preparedScan && session && !uploadedRecord ? (
            <Button
              title="Retry Upload"
              onPress={() => void handleUploadPreparedScan()}
              variant="outline"
              loading={uploadMutation.isPending}
              icon={<Ionicons name="refresh-outline" size={16} color={COLORS.navy900} />}
            />
          ) : null}
        </Card>
      ) : null}

      {renderSideCard('front', frontSide, 'Required • JPEG or PNG up to 10 MB')}
      {renderSideCard('back', backSide, 'Optional • Capture reverse side if printed')}

      {preparedScan ? (
        <Card style={styles.summaryCard}>
          <View style={styles.sideHeader}>
            <Text style={styles.sideTitle}>Structured Scan Ready</Text>
            <StatusBadge
              label={uploadedRecord ? 'UPLOADED • PENDING OCR' : 'READY TO UPLOAD'}
              tone={uploadedRecord ? 'success' : 'warning'}
            />
          </View>
          <Text style={styles.summaryLine}>
            Source: {preparedScan.captureSource} • Sides:{' '}
            {preparedScan.back ? 'Front + Back' : 'Front Only'}
          </Text>
          {uploadedRecord ? (
            <View style={styles.uploadedBox}>
              <Text style={styles.uploadedText}>
                Scan ID: {uploadedRecord.id}
              </Text>
              <Text style={styles.uploadedText}>
                Bucket: {uploadedRecord.storage_bucket} • Status:{' '}
                {uploadedRecord.processing_status}
              </Text>
              <View
                style={{
                  gap: 6,
                  padding: 10,
                  borderRadius: 10,
                  backgroundColor: 'rgba(15, 23, 42, 0.45)',
                  borderWidth: 1,
                  borderColor: 'rgba(148, 163, 184, 0.25)',
                }}
              >
                <Text style={{ color: '#86EFAC', fontSize: 12, fontWeight: '600' }}>
                  1. Upload completed
                </Text>
                <Text
                  style={{
                    color:
                      processingStage === 'ocr_processing'
                        ? COLORS.textInverse
                        : processingStage === 'ai_extracting' ||
                            processingStage === 'ready'
                          ? '#86EFAC'
                          : '#CBD5E1',
                    fontSize: 12,
                    fontWeight: processingStage === 'ocr_processing' ? '700' : '500',
                  }}
                >
                  2. OCR processing ({ocrEngineLabel})
                </Text>
                <Text
                  style={{
                    color:
                      processingStage === 'ai_extracting'
                        ? COLORS.textInverse
                        : processingStage === 'ready'
                          ? '#86EFAC'
                          : '#CBD5E1',
                    fontSize: 12,
                    fontWeight: processingStage === 'ai_extracting' ? '700' : '500',
                  }}
                >
                  3. AI contact extraction
                </Text>
                <Text
                  style={{
                    color:
                      processingStage === 'ready'
                        ? '#86EFAC'
                        : processingStage === 'failed'
                          ? '#FCA5A5'
                          : '#CBD5E1',
                    fontSize: 12,
                    fontWeight:
                      processingStage === 'ready' || processingStage === 'failed'
                        ? '700'
                        : '500',
                  }}
                >
                  {processingStage === 'failed'
                    ? '4. Extraction failed — retry below'
                    : '4. Extraction ready for review'}
                </Text>
              </View>
              {extractionError ? (
                <Text style={{ color: '#FCA5A5', fontSize: 12, lineHeight: 17 }}>
                  {extractionError}
                </Text>
              ) : null}
              <Button
                title={
                  processingStage === 'failed'
                    ? 'Retry OCR Extraction'
                    : isRunningExtraction
                      ? processingStage === 'ai_extracting'
                        ? 'Extracting Contact Fields...'
                        : 'Running OCR...'
                      : 'Run OCR & Preview Extraction'
                }
                onPress={() => void handleRunExtraction(uploadedRecord.id)}
                loading={isRunningExtraction || processMutation.isPending}
                disabled={isRunningExtraction || processMutation.isPending}
                icon={<Ionicons name="sparkles-outline" size={18} color={COLORS.textInverse} />}
              />
              <Button
                title="Open Extraction Screen"
                onPress={() => router.push(ROUTES.SCAN_RESULT(uploadedRecord.id))}
                variant="outline"
              />
              <Button title="Start Another Scan" onPress={handleResetScan} variant="ghost" />
            </View>
          ) : session ? (
            <View style={styles.summaryActions}>
              {uploadMutation.isPending && uploadProgress !== null ? (
                <View style={styles.progressBox}>
                  <Text style={styles.progressText}>
                    Uploading card images... {uploadProgress}%
                  </Text>
                  <View style={styles.progressTrack}>
                    <View
                      style={[
                        styles.progressFill,
                        { width: `${Math.max(5, uploadProgress)}%` },
                      ]}
                    />
                  </View>
                </View>
              ) : null}
              <Button
                title="Upload Scan to Secure Storage"
                onPress={() => void handleUploadPreparedScan()}
                loading={uploadMutation.isPending}
                icon={<Ionicons name="cloud-upload-outline" size={18} color={COLORS.textInverse} />}
              />
              <Button title="Clear Capture" onPress={handleResetScan} variant="ghost" />
            </View>
          ) : (
            <View style={styles.summaryActions}>
              <Text style={styles.metaText}>
                Sign in with Supabase Auth to upload captured cards to private user storage.
              </Text>
              <Button
                title="Sign In to Upload Scan"
                onPress={() => router.push(ROUTES.LOGIN)}
                variant="primary"
              />
            </View>
          )}
        </Card>
      ) : null}

      {session ? (
        <Card style={styles.historyCard}>
          <Text style={styles.sideTitle}>Recent Uploaded Scans</Text>
          {scansLoading ? (
            <LoadingView message="Loading captured scans..." />
          ) : !recentScans || recentScans.length === 0 ? (
            <Text style={styles.metaText}>
              No uploaded scans yet. Capture a card above to store it securely.
            </Text>
          ) : (
            recentScans.slice(0, 5).map((item) => (
              <Pressable
                key={item.id}
                onPress={() => router.push(ROUTES.SCAN_RESULT(item.id))}
                style={styles.historyRow}
              >
                <View style={styles.historyMeta}>
                  <Text style={styles.historyTitle}>
                    {item.back_storage_path ? 'Front + Back Card' : 'Front Card'} (
                    {item.capture_source})
                  </Text>
                  <Text style={styles.metaText}>
                    {item.mime_type} • {formatBytes(item.file_size_bytes)} • Tap to view extraction
                  </Text>
                </View>
                <StatusBadge
                  label={item.processing_status.toUpperCase()}
                  tone={
                    item.processing_status === 'completed'
                      ? 'success'
                      : item.processing_status === 'failed'
                      ? 'error'
                      : 'blue'
                  }
                />
              </Pressable>
            ))
          )}
        </Card>
      ) : null}

      <ScannerCameraModal
        visible={cameraSide !== null}
        side={cameraSide ?? 'front'}
        onCancel={() => setCameraSide(null)}
        onSelectFromGallery={() =>
          handleImportFromGallery(cameraSide ?? 'front')
        }
        onAcceptCapture={handleAcceptCameraCapture}
      />
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  heroCard: {
    gap: SPACING.sm,
  },
  heroTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  heroTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.textInverse,
  },
  heroBody: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textInverseMuted,
    lineHeight: 19,
  },
  errorCard: {
    backgroundColor: COLORS.errorSoft,
    borderColor: '#FECACA',
    gap: 4,
  },
  errorTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: '#991B1B',
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: '#B91C1C',
  },
  sideCard: {
    gap: SPACING.md,
  },
  sideHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  sideTitle: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 16,
    color: COLORS.navy900,
  },
  sideSubtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  emptySideActions: {
    gap: SPACING.sm,
  },
  capturedBody: {
    gap: SPACING.md,
  },
  cardThumb: {
    width: '100%',
    aspectRatio: 1.75,
    borderRadius: RADII.md,
    backgroundColor: COLORS.navy950,
  },
  metaRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.md,
  },
  metaText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
  },
  sideActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  flexBtn: {
    flex: 1,
    minHeight: 42,
    paddingHorizontal: SPACING.md,
  },
  removeBtn: {
    minHeight: 42,
    paddingHorizontal: SPACING.sm,
  },
  summaryCard: {
    gap: SPACING.md,
  },
  summaryLine: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  summaryActions: {
    gap: SPACING.sm,
  },
  progressBox: {
    gap: 6,
    padding: SPACING.sm,
    borderRadius: RADII.sm,
    backgroundColor: COLORS.blueSoft,
    borderWidth: 1,
    borderColor: COLORS.blueBorder,
  },
  progressText: {
    fontSize: 12.5,
    fontWeight: '600',
    color: COLORS.navy900,
  },
  progressTrack: {
    height: 6,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.border,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: COLORS.blue600,
    borderRadius: RADII.pill,
  },
  uploadedBox: {
    backgroundColor: COLORS.successSoft,
    borderRadius: RADII.md,
    padding: SPACING.md,
    gap: SPACING.sm,
  },
  uploadedText: {
    fontSize: 12.5,
    fontWeight: '600',
    color: '#065F46',
  },
  historyCard: {
    gap: SPACING.md,
  },
  historyRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
    paddingTop: SPACING.sm,
    borderTopWidth: 1,
    borderTopColor: COLORS.border,
  },
  historyMeta: {
    flex: 1,
    gap: 2,
  },
  historyTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.textPrimary,
  },
});
