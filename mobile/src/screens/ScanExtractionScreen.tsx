import React, { useEffect, useState } from 'react';
import {
  Alert,
  Image,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import {
  Button,
  Card,
  CategoryTagPicker,
  DuplicateResolutionModal,
  EnrichmentReviewModal,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useCheckDuplicates,
  useEnrichContact,
  useSaveContact,
} from '@/src/hooks/useContacts';
import {
  useProcessCardScan,
  useRetryCardScan,
  useScanDetail,
  useScanExtraction,
  useScanOcrResults,
  useSignedCardImageUrl,
  useUpdateExtractedContact,
} from '@/src/hooks/useScans';
import { ROUTES } from '@/src/navigation/routes';
import {
  openDeviceContactSettings,
  saveToNativePhonebook,
} from '@/src/services/nativeContacts';
import type {
  CardSide,
  ConfidenceLevel,
  ContactCategory,
  ContactEnrichmentResult,
  DuplicateAction,
  DuplicateMatchItem,
  EnrichmentSuggestionItem,
  FieldConfidenceEntry,
  SavedContactCreatePayload,
} from '@/src/types/api';

interface ScanExtractionScreenProps {
  scanId: string;
}

function confidenceTone(level?: ConfidenceLevel) {
  if (level === 'high') return 'success' as const;
  if (level === 'medium') return 'warning' as const;
  return 'error' as const;
}

function parseListInput(raw: string): string[] {
  return raw
    .split(/[\n,;]+/)
    .map((item) => item.trim())
    .filter((item) => item.length > 0);
}

export function ScanExtractionScreen({ scanId }: ScanExtractionScreenProps) {
  const router = useRouter();
  const {
    data: scan,
    isLoading: scanLoading,
    error: scanError,
    refetch: refetchScan,
  } = useScanDetail(scanId);
  const { data: ocrResults } = useScanOcrResults(scanId);
  const {
    data: extraction,
    isLoading: extractionLoading,
    error: extractionError,
    refetch: refetchExtraction,
  } = useScanExtraction(scanId, scan?.processing_status === 'completed');

  const { data: frontImage } = useSignedCardImageUrl(scanId, 'front', Boolean(scan));
  const { data: backImage } = useSignedCardImageUrl(
    scanId,
    'back',
    Boolean(scan?.back_storage_path)
  );

  const processMutation = useProcessCardScan();
  const retryMutation = useRetryCardScan();
  const updateMutation = useUpdateExtractedContact();
  const checkDupMutation = useCheckDuplicates();
  const enrichMutation = useEnrichContact();
  const saveContactMutation = useSaveContact();

  const [activeSide, setActiveSide] = useState<CardSide>('front');
  const [showRawOcr, setShowRawOcr] = useState(false);
  const [saveFeedback, setSaveFeedback] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [confirmedUncertain, setConfirmedUncertain] = useState<Record<string, boolean>>({});
  const [duplicateMatches, setDuplicateMatches] = useState<DuplicateMatchItem[]>([]);
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);
  const [nativePermissionBlocked, setNativePermissionBlocked] = useState(false);
  const [processingStage, setProcessingStage] = useState<
    'idle' | 'ocr_processing' | 'ai_extracting' | 'ready' | 'failed'
  >('idle');
  const [isLocalProcessing, setIsLocalProcessing] = useState(false);

  // Editable form state synced from persisted extraction.
  const [fullName, setFullName] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [companyTagline, setCompanyTagline] = useState('');
  const [phonesText, setPhonesText] = useState('');
  const [emailsText, setEmailsText] = useState('');
  const [websitesText, setWebsitesText] = useState('');
  const [address, setAddress] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [socialLinksText, setSocialLinksText] = useState('');
  const [additionalInfoText, setAdditionalInfoText] = useState('');
  const [notes, setNotes] = useState('');
  const [category, setCategory] = useState<ContactCategory | null>(null);
  const [tags, setTags] = useState<string[]>([]);
  const [enrichmentResult, setEnrichmentResult] = useState<ContactEnrichmentResult | null>(null);
  const [showEnrichModal, setShowEnrichModal] = useState(false);
  const [enrichmentMeta, setEnrichmentMeta] = useState<Record<string, unknown>>({});

  useEffect(() => {
    if (!extraction) return;
    setFullName(extraction.full_name ?? '');
    setJobTitle(extraction.job_title ?? '');
    setCompanyName(extraction.company_name ?? '');
    setCompanyTagline(extraction.company_tagline ?? '');
    setPhonesText((extraction.phones ?? []).join('\n'));
    setEmailsText((extraction.emails ?? []).join('\n'));
    setWebsitesText((extraction.websites ?? []).join('\n'));
    setAddress(extraction.address ?? '');
    setLinkedinUrl(extraction.linkedin_url ?? '');
    setSocialLinksText((extraction.social_links ?? []).join('\n'));
    setAdditionalInfoText((extraction.additional_info ?? []).join('\n'));
  }, [extraction]);

  const handleStartProcessing = async () => {
    if (isLocalProcessing) return;
    setActionError(null);
    setSaveFeedback(null);
    setIsLocalProcessing(true);
    setProcessingStage('ocr_processing');
    let stageTimer: ReturnType<typeof setTimeout> | null = null;
    try {
      stageTimer = setTimeout(() => {
        setProcessingStage((current) =>
          current === 'ocr_processing' ? 'ai_extracting' : current
        );
      }, 1200);
      await processMutation.mutateAsync({
        scanId,
        payload: { client_ocr_provider: 'server-rapidocr' },
      });
      setProcessingStage('ready');
    } catch (err) {
      setProcessingStage('failed');
      setActionError(err instanceof Error ? err.message : 'Unable to start OCR processing.');
    } finally {
      if (stageTimer) {
        clearTimeout(stageTimer);
      }
      setIsLocalProcessing(false);
    }
  };

  const handleRetryProcessing = async () => {
    if (isLocalProcessing) return;
    setActionError(null);
    setSaveFeedback(null);
    setIsLocalProcessing(true);
    setProcessingStage('ocr_processing');
    let stageTimer: ReturnType<typeof setTimeout> | null = null;
    try {
      stageTimer = setTimeout(() => {
        setProcessingStage((current) =>
          current === 'ocr_processing' ? 'ai_extracting' : current
        );
      }, 1200);
      await retryMutation.mutateAsync({
        scanId,
        payload: { client_ocr_provider: 'server-rapidocr' },
      });
      setProcessingStage('ready');
    } catch (err) {
      setProcessingStage('failed');
      setActionError(err instanceof Error ? err.message : 'Unable to retry OCR extraction.');
    } finally {
      if (stageTimer) {
        clearTimeout(stageTimer);
      }
      setIsLocalProcessing(false);
    }
  };

  const handleSaveEdits = async () => {
    setActionError(null);
    setSaveFeedback(null);
    try {
      await updateMutation.mutateAsync({
        scanId,
        payload: {
          full_name: fullName.trim() || null,
          job_title: jobTitle.trim() || null,
          company_name: companyName.trim() || null,
          company_tagline: companyTagline.trim() || null,
          phones: parseListInput(phonesText),
          emails: parseListInput(emailsText),
          websites: parseListInput(websitesText),
          address: address.trim() || null,
          linkedin_url: linkedinUrl.trim() || null,
          social_links: parseListInput(socialLinksText),
          additional_info: parseListInput(additionalInfoText),
          review_status: 'unreviewed',
        },
      });
      setSaveFeedback('Draft edits updated on extraction record.');
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to save edits.');
    }
  };

  const getFieldCurrentNonEmpty = (fieldKey: string): boolean => {
    switch (fieldKey) {
      case 'full_name':
        return Boolean(fullName.trim());
      case 'job_title':
        return Boolean(jobTitle.trim());
      case 'company':
        return Boolean(companyName.trim());
      case 'company_tagline':
        return Boolean(companyTagline.trim());
      case 'phones':
        return parseListInput(phonesText).length > 0;
      case 'emails':
        return parseListInput(emailsText).length > 0;
      case 'websites':
        return parseListInput(websitesText).length > 0;
      case 'address':
        return Boolean(address.trim());
      case 'linkedin':
        return Boolean(linkedinUrl.trim());
      case 'social_links':
        return parseListInput(socialLinksText).length > 0;
      default:
        return false;
    }
  };

  const toggleConfirmField = (fieldKey: string) => {
    setConfirmedUncertain((prev) => ({ ...prev, [fieldKey]: !prev[fieldKey] }));
  };

  const handleRunEnrichment = async () => {
    setActionError(null);
    setSaveFeedback(null);
    try {
      const res = await enrichMutation.mutateAsync({
        full_name: fullName.trim() || null,
        job_title: jobTitle.trim() || null,
        company_name: companyName.trim() || null,
        company_tagline: companyTagline.trim() || null,
        category,
        phones: parseListInput(phonesText),
        emails: parseListInput(emailsText),
        websites: parseListInput(websitesText),
        address: address.trim() || null,
        linkedin_url: linkedinUrl.trim() || null,
        social_links: parseListInput(socialLinksText),
        tags,
        notes: notes.trim() || null,
      });
      setEnrichmentResult(res);
      setShowEnrichModal(true);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to run AI contact enrichment.');
    }
  };

  const handleApplyEnrichmentSuggestions = (selected: EnrichmentSuggestionItem[]) => {
    selected.forEach((sug) => {
      switch (sug.field) {
        case 'full_name':
          if (typeof sug.suggested_value === 'string') setFullName(sug.suggested_value);
          break;
        case 'job_title':
          if (typeof sug.suggested_value === 'string') setJobTitle(sug.suggested_value);
          break;
        case 'company_name':
          if (typeof sug.suggested_value === 'string') setCompanyName(sug.suggested_value);
          break;
        case 'emails':
          if (Array.isArray(sug.suggested_value)) {
            setEmailsText(sug.suggested_value.map(String).join('\n'));
          }
          break;
        case 'phones':
          if (Array.isArray(sug.suggested_value)) {
            setPhonesText(sug.suggested_value.map(String).join('\n'));
          }
          break;
        case 'websites':
          if (Array.isArray(sug.suggested_value)) {
            setWebsitesText(sug.suggested_value.map(String).join('\n'));
          }
          break;
        case 'linkedin_url':
          if (typeof sug.suggested_value === 'string') setLinkedinUrl(sug.suggested_value);
          break;
        case 'social_links':
          if (Array.isArray(sug.suggested_value)) {
            setSocialLinksText(sug.suggested_value.map(String).join('\n'));
          }
          break;
        case 'category':
          if (typeof sug.suggested_value === 'string') {
            setCategory(sug.suggested_value as ContactCategory);
          }
          break;
        case 'tags':
          if (Array.isArray(sug.suggested_value)) {
            setTags(sug.suggested_value.map(String));
          }
          break;
      }
    });
    setEnrichmentMeta({
      provider: enrichmentResult?.provider ?? 'smartconnect-rule-enrichment',
      confirmed_at: new Date().toISOString(),
      accepted_fields: selected.map((s) => s.field),
    });
    setShowEnrichModal(false);
    setSaveFeedback(
      `Applied ${selected.length} confirmed AI suggestion${selected.length === 1 ? '' : 's'}. Review and tap Verify & Save Contact.`
    );
  };

  const buildSavePayload = (
    duplicateAction: DuplicateAction,
    targetContactId?: string,
    mergeFields?: string[]
  ): SavedContactCreatePayload => {
    const acknowledged = Object.entries(confirmedUncertain)
      .filter(([, checked]) => checked)
      .map(([k]) => k);

    return {
      extracted_contact_id: extraction?.id ?? null,
      scanned_card_id: scanId,
      full_name: fullName.trim(),
      job_title: jobTitle.trim() || null,
      company_name: companyName.trim() || null,
      company_tagline: companyTagline.trim() || null,
      category,
      phones: parseListInput(phonesText),
      emails: parseListInput(emailsText),
      websites: parseListInput(websitesText),
      address: address.trim() || null,
      linkedin_url: linkedinUrl.trim() || null,
      social_links: parseListInput(socialLinksText),
      notes: notes.trim() || null,
      tags,
      source: 'card_scan',
      confirmed_uncertain_fields: acknowledged,
      enrichment_metadata: enrichmentMeta,
      duplicate_action: duplicateAction,
      target_contact_id: targetContactId ?? null,
      merge_fields: mergeFields ?? [],
    };
  };

  const finalizeContactSave = async (
    duplicateAction: DuplicateAction,
    includeNativePhonebook: boolean,
    targetContactId?: string,
    mergeFields?: string[]
  ) => {
    setActionError(null);
    setSaveFeedback(null);
    setNativePermissionBlocked(false);
    try {
      let nativeContactId: string | undefined;
      let nativeNotice = '';

      if (includeNativePhonebook) {
        const nativeRes = await saveToNativePhonebook({
          fullName: fullName.trim(),
          jobTitle: jobTitle.trim() || null,
          companyName: companyName.trim() || null,
          emails: parseListInput(emailsText),
          phones: parseListInput(phonesText),
          websites: parseListInput(websitesText),
          linkedinUrl: linkedinUrl.trim() || null,
          address: address.trim() || null,
          notes: notes.trim() || null,
        });
        if (nativeRes.saved) {
          nativeContactId = nativeRes.nativeContactId;
          nativeNotice = ` ${nativeRes.message}`;
        } else {
          if (nativeRes.permissionState === 'permanently_denied') {
            setNativePermissionBlocked(true);
          }
          nativeNotice = ` SmartConnect vault save succeeded, but phonebook export skipped: ${nativeRes.message}`;
        }
      }

      const payload = buildSavePayload(duplicateAction, targetContactId, mergeFields);
      payload.native_contact_id = nativeContactId ?? null;
      const saved = await saveContactMutation.mutateAsync(payload);

      setShowDuplicateModal(false);
      setSaveFeedback(`Saved "${saved.full_name}" in SmartConnect AI.${nativeNotice}`);
      router.push(ROUTES.CONTACT_DETAIL(saved.id));
    } catch (err) {
      setShowDuplicateModal(false);
      setActionError(err instanceof Error ? err.message : 'Unable to save verified contact.');
    }
  };

  const promptNativeConsentAndSave = (
    duplicateAction: DuplicateAction,
    targetContactId?: string,
    mergeFields?: string[]
  ) => {
    Alert.alert(
      'Where Would You Like to Save?',
      `Save "${fullName.trim()}" only to your private SmartConnect AI vault, or also add a new entry to your phone address book?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'SmartConnect AI Only',
          onPress: () =>
            void finalizeContactSave(duplicateAction, false, targetContactId, mergeFields),
        },
        {
          text: 'SmartConnect + Phonebook',
          onPress: () =>
            void finalizeContactSave(duplicateAction, true, targetContactId, mergeFields),
        },
      ]
    );
  };

  const handleVerifyAndSave = async () => {
    setActionError(null);
    setSaveFeedback(null);

    if (!fullName.trim()) {
      setActionError('Full Name is required before saving a verified contact.');
      return;
    }

    const flaggedUnconfirmed = Object.entries(extraction?.field_confidence ?? {})
      .filter(([key, detail]) => {
        const needsCheck = detail.level === 'low' || Boolean(detail.needs_confirmation);
        return needsCheck && getFieldCurrentNonEmpty(key) && !confirmedUncertain[key];
      })
      .map(([key]) => key);

    if (flaggedUnconfirmed.length > 0) {
      setActionError(
        `Please confirm or remove highlighted uncertain fields first: ${flaggedUnconfirmed.join(', ')}.`
      );
      return;
    }

    try {
      const dupResult = await checkDupMutation.mutateAsync({
        full_name: fullName.trim(),
        company_name: companyName.trim() || null,
        emails: parseListInput(emailsText),
        phones: parseListInput(phonesText),
      });
      if (dupResult.has_duplicates && dupResult.matches.length > 0) {
        setDuplicateMatches(dupResult.matches);
        setShowDuplicateModal(true);
        return;
      }
      promptNativeConsentAndSave('create_new');
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to check for duplicate contacts.');
    }
  };

  const renderFieldHeader = (
    label: string,
    fieldKey: string,
    onClear?: () => void,
    onSelectCandidate?: (val: string) => void
  ) => {
    const info: FieldConfidenceEntry | undefined = extraction?.field_confidence?.[fieldKey];
    const level = info?.level ?? 'low';
    const pct = info ? Math.round(info.score * 100) : 0;
    const needsConfirm = Boolean(info?.needs_confirmation) || level === 'low';
    const hasValue = getFieldCurrentNonEmpty(fieldKey);
    const isConfirmed = Boolean(confirmedUncertain[fieldKey]);
    const isLow = needsConfirm && hasValue && !isConfirmed;
    const isCriticalHighlight =
      isLow && ['full_name', 'company', 'phones', 'address'].includes(fieldKey);
    const vStatus = info?.validation_status ?? 'valid';
    const candidates = info?.candidates ?? [];
    return (
      <View
        style={[
          styles.fieldMetaHeader,
          isCriticalHighlight
            ? {
                backgroundColor: 'rgba(245, 158, 11, 0.12)',
                borderRadius: 8,
                padding: 8,
                borderWidth: 1,
                borderColor: COLORS.warning,
              }
            : undefined,
        ]}
      >
        <View style={styles.fieldMetaTop}>
          <Text style={[styles.fieldLabel, isLow ? styles.lowConfidenceLabel : undefined]}>
            {label}
          </Text>
          <View style={styles.badgeRow}>
            {hasValue && onClear ? (
              <Pressable onPress={onClear} hitSlop={8}>
                <Ionicons name="close-circle-outline" size={18} color={COLORS.textMuted} />
              </Pressable>
            ) : null}
            {info && needsConfirm && hasValue ? (
              <Pressable
                onPress={() => toggleConfirmField(fieldKey)}
                style={[
                  styles.confirmPill,
                  isConfirmed ? styles.confirmPillChecked : undefined,
                ]}
              >
                <Text
                  style={[
                    styles.confirmPillText,
                    isConfirmed ? styles.confirmPillTextChecked : undefined,
                  ]}
                >
                  {isConfirmed ? '✓ Confirmed' : 'Confirm Field'}
                </Text>
              </Pressable>
            ) : null}
            {info ? (
              <StatusBadge
                label={vStatus.toUpperCase()}
                tone={vStatus === 'error' ? 'error' : vStatus === 'warning' ? 'warning' : 'blue'}
              />
            ) : null}
            {info ? (
              <StatusBadge
                label={`${level.toUpperCase()} (${pct}%)`}
                tone={confidenceTone(level)}
              />
            ) : null}
          </View>
        </View>
        {info?.confirmation_reason ? (
          <Text style={styles.confirmReasonText}>{info.confirmation_reason}</Text>
        ) : info?.validation_message ? (
          <Text style={styles.confirmReasonText}>{info.validation_message}</Text>
        ) : null}
        {info && info.evidence.length > 0 ? (
          <Text style={styles.evidenceText}>
            OCR Evidence ({info.source_side}): &ldquo;{info.evidence.slice(0, 2).join(' | ')}&rdquo;
          </Text>
        ) : null}
        {candidates.length >= 2 && onSelectCandidate ? (
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 }}>
            <Text style={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: '600' }}>
              Candidates (tap to apply):
            </Text>
            {candidates.map((cand) => (
              <Pressable
                key={cand}
                onPress={() => onSelectCandidate(cand)}
                style={{
                  backgroundColor: COLORS.blueSoft,
                  borderWidth: 1,
                  borderColor: COLORS.blueBorder,
                  borderRadius: RADII.pill,
                  paddingHorizontal: 8,
                  paddingVertical: 3,
                }}
              >
                <Text style={{ fontSize: 11.5, fontWeight: '600', color: COLORS.blue600 }}>
                  {cand}
                </Text>
              </Pressable>
            ))}
          </View>
        ) : null}
      </View>
    );
  };

  if (scanLoading) {
    return (
      <ScreenContainer>
        <LoadingView message="Loading scanned card details..." />
      </ScreenContainer>
    );
  }

  if (scanError || !scan) {
    return (
      <ScreenContainer>
        <ErrorView
          message={
            scanError instanceof Error ? scanError.message : 'Scanned card could not be loaded.'
          }
          onRetry={() => void refetchScan()}
        />
      </ScreenContainer>
    );
  }

  const activeImageUrl = activeSide === 'front' ? frontImage?.signed_url : backImage?.signed_url;
  const confirmFields = Object.entries(extraction?.field_confidence ?? {}).filter(
    ([, v]) => v.level === 'low' || v.needs_confirmation
  );
  const isBusy =
    isLocalProcessing || processMutation.isPending || retryMutation.isPending;

  return (
    <ScreenContainer>
      <View style={styles.topBar}>
        <Pressable onPress={() => router.back()} style={styles.backButton}>
          <Ionicons name="arrow-back" size={20} color={COLORS.navy900} />
          <Text style={styles.backText}>Scanner</Text>
        </Pressable>
        <StatusBadge
          label={scan.processing_status.toUpperCase()}
          tone={
            scan.processing_status === 'completed'
              ? 'success'
              : scan.processing_status === 'failed'
              ? 'error'
              : scan.processing_status === 'processing'
              ? 'warning'
              : 'blue'
          }
        />
      </View>

      <Text style={styles.title}>Extraction Preview</Text>
      <Text style={styles.subtitle}>
        Review OCR evidence, verify low-confidence fields, and edit before contact saving.
      </Text>

      <Card style={styles.imageCard}>
        <View style={styles.sideToggleRow}>
          <Text style={styles.cardHeading}>Original Card Image</Text>
          {scan.back_storage_path ? (
            <View style={styles.sideTabs}>
              <Pressable
                onPress={() => setActiveSide('front')}
                style={[styles.sideTab, activeSide === 'front' && styles.sideTabActive]}
              >
                <Text
                  style={[styles.sideTabText, activeSide === 'front' && styles.sideTabTextActive]}
                >
                  Front
                </Text>
              </Pressable>
              <Pressable
                onPress={() => setActiveSide('back')}
                style={[styles.sideTab, activeSide === 'back' && styles.sideTabActive]}
              >
                <Text
                  style={[styles.sideTabText, activeSide === 'back' && styles.sideTabTextActive]}
                >
                  Back
                </Text>
              </Pressable>
            </View>
          ) : (
            <StatusBadge label="FRONT ONLY" tone="navy" />
          )}
        </View>

        {activeImageUrl ? (
          <Image source={{ uri: activeImageUrl }} style={styles.cardPreviewImage} resizeMode="contain" />
        ) : (
          <View style={styles.imagePlaceholder}>
            <Ionicons name="image-outline" size={28} color={COLORS.textMuted} />
            <Text style={styles.placeholderText}>Loading secure signed image...</Text>
          </View>
        )}
      </Card>

      {actionError ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorTitle}>Review Notice</Text>
          <Text style={styles.errorText}>{actionError}</Text>
          {nativePermissionBlocked ? (
            <Button
              title="Open Device Settings"
              onPress={() => void openDeviceContactSettings()}
              variant="outline"
            />
          ) : null}
        </Card>
      ) : null}

      {isBusy || scan.processing_status === 'processing' ? (
        <Card style={styles.statusCard}>
          <LoadingView
            message={
              processingStage === 'ai_extracting'
                ? 'AI contact extraction in progress...'
                : 'Running Server RapidOCR processing...'
            }
          />
          <View style={{ gap: 6, marginTop: SPACING.sm }}>
            <Text style={styles.helperText}>1. Upload completed</Text>
            <Text style={styles.helperText}>
              2. OCR processing (Server RapidOCR)
              {processingStage === 'ocr_processing' ? ' — active' : ' — done'}
            </Text>
            <Text style={styles.helperText}>
              3. AI contact extraction
              {processingStage === 'ai_extracting' ? ' — active' : ''}
            </Text>
            <Text style={styles.helperText}>4. Extraction ready for review</Text>
          </View>
        </Card>
      ) : scan.processing_status === 'failed' ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorTitle}>OCR Extraction Failed</Text>
          <Text style={styles.errorText}>
            {scan.error_message ?? ocrResults?.error_message ?? 'Unable to process card image.'}
          </Text>
          <Button
            title="Retry OCR Extraction"
            onPress={() => void handleRetryProcessing()}
            loading={isLocalProcessing || retryMutation.isPending}
            disabled={isBusy}
            icon={<Ionicons name="refresh-outline" size={18} color={COLORS.textInverse} />}
          />
        </Card>
      ) : scan.processing_status === 'pending' ? (
        <Card style={styles.statusCard}>
          <Text style={styles.cardHeading}>Ready for OCR Processing</Text>
          <Text style={styles.helperText}>
            Upload completed. Run server-side RapidOCR and AI contact extraction on your card
            images.
          </Text>
          <Button
            title="Run OCR & Extract Contact"
            onPress={() => void handleStartProcessing()}
            loading={isLocalProcessing || processMutation.isPending}
            disabled={isBusy}
            icon={<Ionicons name="sparkles-outline" size={18} color={COLORS.textInverse} />}
          />
        </Card>
      ) : extractionLoading ? (
        <LoadingView message="Loading extracted contact fields..." />
      ) : extractionError ? (
        <ErrorView
          message={
            extractionError instanceof Error
              ? extractionError.message
              : 'Unable to load extracted fields.'
          }
          onRetry={() => void refetchExtraction()}
        />
      ) : extraction ? (
        <>
          <Card variant="navy" style={styles.summaryCard}>
            <View style={styles.sideToggleRow}>
              <View>
                <Text style={styles.heroTitle}>Confidence Summary</Text>
                <Text style={styles.heroSub}>
                  OCR: {extraction.ocr_provider ?? 'unknown'} • Extractor:{' '}
                  {extraction.extraction_provider ?? 'rule-based'}
                </Text>
                <Text style={[styles.heroSub, { marginTop: 2 }]}>
                  Bands: High 90–100% • Medium 70–89% • Low &lt;70% (verify against card)
                </Text>
              </View>
              <StatusBadge
                label={`${extraction.overall_confidence_level.toUpperCase()} (${Math.round(
                  (extraction.overall_confidence ?? 0) * 100
                )}%)`}
                tone={confidenceTone(extraction.overall_confidence_level)}
              />
            </View>
            {confirmFields.length > 0 ? (
              <Text style={styles.lowAlertText}>
                Review highlighted fields needing confirmation ({confirmFields.map(([k]) => k).join(', ')}).
              </Text>
            ) : null}
          </Card>

          {extraction.conflicts.length > 0 ? (
            <Card style={styles.warningCard}>
              <Text style={styles.warningTitle}>Front / Back Conflicts Detected</Text>
              {extraction.conflicts.map((conflict, idx) => (
                <View key={`${conflict.field}-${idx}`} style={styles.issueRow}>
                  <Text style={styles.issueField}>{conflict.field}</Text>
                  <Text style={styles.issueText}>
                    Front: {conflict.front_value ?? '—'} • Back: {conflict.back_value ?? '—'}
                  </Text>
                  <Text style={styles.issueSub}>{conflict.reason}</Text>
                </View>
              ))}
            </Card>
          ) : null}

          {extraction.validation_issues.length > 0 || extraction.ocr_warnings.length > 0 ? (
            <Card style={styles.warningCard}>
              <Text style={styles.warningTitle}>OCR & Validation Notices</Text>
              {extraction.ocr_warnings.map((w, idx) => (
                <Text key={`ocr-w-${idx}`} style={styles.issueText}>
                  • {w}
                </Text>
              ))}
              {extraction.validation_issues.map((issue, idx) => (
                <Text key={`val-${idx}`} style={styles.issueText}>
                  • [{issue.severity.toUpperCase()}] {issue.field}: {issue.message}
                </Text>
              ))}
            </Card>
          ) : null}

          <Card style={styles.formCard}>
            <Text style={styles.cardHeading}>Extracted Contact Fields (Editable)</Text>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Full Name', 'full_name', () => setFullName(''), (v) => setFullName(v))}
              <TextField
                label=""
                value={fullName}
                onChangeText={setFullName}
                placeholder="Not detected"
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Job Title / Designation', 'job_title', () => setJobTitle(''))}
              <TextField
                label=""
                value={jobTitle}
                onChangeText={setJobTitle}
                placeholder="Not detected"
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Company Name', 'company', () => setCompanyName(''), (v) => setCompanyName(v))}
              <TextField
                label=""
                value={companyName}
                onChangeText={setCompanyName}
                placeholder="Not detected"
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Company Tagline', 'company_tagline', () => setCompanyTagline(''))}
              <TextField
                label=""
                value={companyTagline}
                onChangeText={setCompanyTagline}
                placeholder="Not detected"
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Phone Numbers (one per line)', 'phones', () => setPhonesText(''))}
              <TextField
                label=""
                value={phonesText}
                onChangeText={setPhonesText}
                placeholder="No phone detected"
                multiline
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Email Addresses (one per line)', 'emails', () => setEmailsText(''))}
              <TextField
                label=""
                value={emailsText}
                onChangeText={setEmailsText}
                placeholder="No email detected"
                autoCapitalize="none"
                multiline
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Websites', 'websites', () => setWebsitesText(''))}
              <TextField
                label=""
                value={websitesText}
                onChangeText={setWebsitesText}
                placeholder="No website detected"
                autoCapitalize="none"
                multiline
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Office Address', 'address', () => setAddress(''))}
              <TextField
                label=""
                value={address}
                onChangeText={setAddress}
                placeholder="No address detected"
                multiline
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('LinkedIn URL', 'linkedin', () => setLinkedinUrl(''))}
              <TextField
                label=""
                value={linkedinUrl}
                onChangeText={setLinkedinUrl}
                placeholder="Not detected"
                autoCapitalize="none"
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Other Social Links', 'social_links', () => setSocialLinksText(''))}
              <TextField
                label=""
                value={socialLinksText}
                onChangeText={setSocialLinksText}
                placeholder="None detected"
                autoCapitalize="none"
                multiline
              />
            </View>

            <View style={styles.fieldGroup}>
              {renderFieldHeader('Additional Information', 'additional_info', () => setAdditionalInfoText(''))}
              <TextField
                label=""
                value={additionalInfoText}
                onChangeText={setAdditionalInfoText}
                placeholder="None"
                multiline
              />
            </View>

            <TextField
              label="Personal Notes"
              value={notes}
              onChangeText={setNotes}
              placeholder="Where you met, follow-up context..."
              multiline
            />

            <CategoryTagPicker
              category={category}
              onChangeCategory={setCategory}
              tags={tags}
              onChangeTags={setTags}
            />

            {saveFeedback ? <Text style={styles.successText}>{saveFeedback}</Text> : null}

            <View style={styles.formActions}>
              <Button
                title="AI Enrich & Organize"
                onPress={() => void handleRunEnrichment()}
                variant="outline"
                loading={enrichMutation.isPending}
                icon={<Ionicons name="sparkles-outline" size={18} color={COLORS.blue600} />}
              />
              <Button
                title="Verify & Save Contact"
                onPress={() => void handleVerifyAndSave()}
                loading={checkDupMutation.isPending || saveContactMutation.isPending}
                icon={<Ionicons name="shield-checkmark-outline" size={18} color={COLORS.textInverse} />}
              />
              <Button
                title="Save Draft Edits Only"
                onPress={() => void handleSaveEdits()}
                variant="outline"
                loading={updateMutation.isPending}
                icon={<Ionicons name="create-outline" size={18} color={COLORS.navy900} />}
              />
              <Button
                title="Re-run OCR Extraction"
                onPress={() => void handleRetryProcessing()}
                variant="ghost"
                loading={retryMutation.isPending}
                icon={<Ionicons name="refresh-outline" size={18} color={COLORS.blue600} />}
              />
            </View>
          </Card>

          <Card style={styles.rawCard}>
            <Pressable
              onPress={() => setShowRawOcr((prev) => !prev)}
              style={styles.sideToggleRow}
            >
              <Text style={styles.cardHeading}>
                Raw OCR Text ({extraction.ocr_blocks.length} blocks)
              </Text>
              <Ionicons
                name={showRawOcr ? 'chevron-up' : 'chevron-down'}
                size={20}
                color={COLORS.navy900}
              />
            </Pressable>
            {showRawOcr ? (
              <Text style={styles.rawOcrText}>
                {extraction.raw_ocr_text?.trim() || 'No raw OCR text recorded.'}
              </Text>
            ) : null}
          </Card>

          <DuplicateResolutionModal
            visible={showDuplicateModal}
            matches={duplicateMatches}
            onCancel={() => setShowDuplicateModal(false)}
            onSaveAsNew={() => promptNativeConsentAndSave('create_new')}
            onUpdateExisting={(targetId) =>
              promptNativeConsentAndSave('update_existing', targetId)
            }
            onMergeExisting={(targetId, mergeFields) =>
              promptNativeConsentAndSave('merge_existing', targetId, mergeFields)
            }
            isSubmitting={saveContactMutation.isPending}
          />
          <EnrichmentReviewModal
            visible={showEnrichModal}
            result={enrichmentResult}
            onClose={() => setShowEnrichModal(false)}
            onApplySelected={handleApplyEnrichmentSuggestions}
          />
        </>
      ) : null}
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  backButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 4,
  },
  backText: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  imageCard: {
    gap: SPACING.sm,
  },
  sideToggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  cardHeading: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  sideTabs: {
    flexDirection: 'row',
    gap: SPACING.xs,
  },
  sideTab: {
    paddingHorizontal: SPACING.md,
    paddingVertical: 6,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.surfaceAlt,
  },
  sideTabActive: {
    backgroundColor: COLORS.navy900,
  },
  sideTabText: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.textSecondary,
  },
  sideTabTextActive: {
    color: COLORS.textInverse,
  },
  cardPreviewImage: {
    width: '100%',
    height: 190,
    borderRadius: RADII.md,
    backgroundColor: COLORS.navy900,
  },
  imagePlaceholder: {
    height: 160,
    borderRadius: RADII.md,
    backgroundColor: COLORS.surfaceAlt,
    alignItems: 'center',
    justifyContent: 'center',
    gap: SPACING.xs,
  },
  placeholderText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
  },
  statusCard: {
    gap: SPACING.sm,
  },
  helperText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  errorCard: {
    gap: SPACING.sm,
    borderColor: COLORS.error,
    backgroundColor: COLORS.errorSoft,
  },
  errorTitle: {
    ...TYPOGRAPHY.subtitle,
    color: '#B91C1C',
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: '#991B1B',
  },
  summaryCard: {
    gap: SPACING.sm,
  },
  heroTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.textInverse,
  },
  heroSub: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textInverseMuted,
  },
  lowAlertText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.cyan400,
    fontWeight: '600',
  },
  warningCard: {
    gap: SPACING.xs,
    borderColor: COLORS.warning,
    backgroundColor: COLORS.warningSoft,
  },
  warningTitle: {
    ...TYPOGRAPHY.subtitle,
    color: '#B45309',
  },
  issueRow: {
    gap: 2,
    paddingTop: 4,
  },
  issueField: {
    fontSize: 13,
    fontWeight: '700',
    color: '#92400E',
  },
  issueText: {
    ...TYPOGRAPHY.caption,
    color: '#78350F',
  },
  issueSub: {
    fontSize: 12,
    color: '#92400E',
  },
  formCard: {
    gap: SPACING.md,
  },
  fieldGroup: {
    gap: 4,
  },
  fieldMetaHeader: {
    gap: 4,
  },
  fieldMetaTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.xs,
  },
  badgeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.xs,
  },
  confirmPill: {
    paddingHorizontal: SPACING.sm,
    paddingVertical: 4,
    borderRadius: RADII.pill,
    borderWidth: 1,
    borderColor: COLORS.warning,
    backgroundColor: COLORS.warningSoft,
  },
  confirmPillChecked: {
    borderColor: COLORS.success,
    backgroundColor: COLORS.successSoft,
  },
  confirmPillText: {
    fontSize: 11,
    fontWeight: '700',
    color: '#B45309',
  },
  confirmPillTextChecked: {
    color: '#065F46',
  },
  confirmReasonText: {
    fontSize: 12,
    color: '#B45309',
    fontWeight: '600',
  },
  fieldLabel: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  lowConfidenceLabel: {
    color: '#B91C1C',
  },
  evidenceText: {
    fontSize: 12,
    color: COLORS.textSecondary,
    fontStyle: 'italic',
  },
  successText: {
    ...TYPOGRAPHY.caption,
    color: '#047857',
    fontWeight: '600',
  },
  formActions: {
    gap: SPACING.sm,
    marginTop: SPACING.xs,
  },
  rawCard: {
    gap: SPACING.sm,
  },
  rawOcrText: {
    fontSize: 12,
    lineHeight: 18,
    color: COLORS.textSecondary,
    backgroundColor: COLORS.surfaceAlt,
    padding: SPACING.sm,
    borderRadius: RADII.sm,
  },
});
