import React, { useState } from 'react';
import { Alert, Image, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { type Href, useLocalSearchParams, useRouter } from 'expo-router';

import {
  BusinessCardPreview,
  Button,
  Card,
  ErrorView,
  LoadingView,
  ScreenContainer,
  SharedProfilePickerModal,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useConnectionMutations,
  useProfileConnectionStatus,
} from '@/src/hooks/useConnections';
import {
  useBusinessProfiles,
  useDiscoverProfileDetail,
} from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import type { RelationshipStatus } from '@/src/types/api';
import { exportBusinessCardVcf } from '@/src/utils/vcf';

function getRelationshipBadge(status: RelationshipStatus): {
  label: string;
  tone: 'blue' | 'success' | 'warning' | 'error' | 'navy';
} {
  switch (status) {
    case 'connected':
      return { label: 'Connected', tone: 'success' };
    case 'request_sent':
      return { label: 'Request Sent', tone: 'blue' };
    case 'request_received':
      return { label: 'Request Received', tone: 'warning' };
    case 'request_rejected':
      return { label: 'Request Rejected', tone: 'error' };
    case 'request_cancelled':
      return { label: 'Request Cancelled', tone: 'navy' };
    default:
      return { label: 'Not Connected', tone: 'navy' };
  }
}

export function DiscoverProfileDetailScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ profileId?: string }>();
  const profileId = typeof params.profileId === 'string' ? params.profileId : '';

  const { data: profile, isLoading, isError, error, refetch } =
    useDiscoverProfileDetail(profileId);
  const { data: relation } = useProfileConnectionStatus(profileId);
  const { data: myProfiles = [] } = useBusinessProfiles();
  const { sendRequest, acceptRequest, rejectRequest, cancelConnection } =
    useConnectionMutations();

  const [introNote, setIntroNote] = useState('');
  const [pickerMode, setPickerMode] = useState<'connect' | 'accept' | null>(null);
  const [exportNotice, setExportNotice] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const handleDownloadVcf = async () => {
    if (!profile) return;
    try {
      const res = await exportBusinessCardVcf(profile, true);
      setExportNotice(`Exported ${res.filename}`);
    } catch (err) {
      setExportNotice(
        err instanceof Error ? err.message : 'Unable to export VCF file.'
      );
    }
  };

  const handleConfirmPicker = async (selectedProfileId: string | null) => {
    setActionNotice(null);
    setActionError(null);
    try {
      if (pickerMode === 'connect') {
        await sendRequest.mutateAsync({
          recipient_profile_id: profileId,
          shared_profile_id: selectedProfileId,
          note: introNote.trim() || undefined,
        });
        setIntroNote('');
        setActionNotice('Connection request sent.');
      } else if (pickerMode === 'accept' && relation?.connection_id) {
        await acceptRequest.mutateAsync({
          connectionId: relation.connection_id,
          sharedProfileId: selectedProfileId,
        });
        setActionNotice('Connection request accepted.');
      }
      setPickerMode(null);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Unable to complete connection action.'
      );
    }
  };

  const handleCancelPending = () => {
    if (!relation?.connection_id) return;
    Alert.alert(
      'Cancel Pending Request',
      'Withdraw your outgoing connection request?',
      [
        { text: 'Keep', style: 'cancel' },
        {
          text: 'Cancel Request',
          style: 'destructive',
          onPress: async () => {
            setActionNotice(null);
            setActionError(null);
            try {
              await cancelConnection.mutateAsync(relation.connection_id as string);
              setActionNotice('Connection request cancelled.');
            } catch (err) {
              setActionError(
                err instanceof Error ? err.message : 'Unable to cancel request.'
              );
            }
          },
        },
      ]
    );
  };

  const handleRejectIncoming = () => {
    if (!relation?.connection_id) return;
    Alert.alert(
      'Reject Connection Request',
      'Decline this incoming request?',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Reject',
          style: 'destructive',
          onPress: async () => {
            setActionNotice(null);
            setActionError(null);
            try {
              await rejectRequest.mutateAsync(relation.connection_id as string);
              setActionNotice('Connection request rejected.');
            } catch (err) {
              setActionError(
                err instanceof Error ? err.message : 'Unable to reject request.'
              );
            }
          },
        },
      ]
    );
  };

  const relationshipStatus: RelationshipStatus =
    relation?.relationship_status ?? 'not_connected';
  const relBadge = getRelationshipBadge(relationshipStatus);
  const canSendNewRequest =
    relation?.can_connect ??
    (relationshipStatus === 'not_connected' ||
      relationshipStatus === 'request_rejected' ||
      relationshipStatus === 'request_cancelled');

  const defaultEligibleProfileId =
    myProfiles.find(
      (p) =>
        p.is_default &&
        (p.visibility_scope === 'public' ||
          p.visibility_scope === 'connections_only' ||
          p.is_public)
    )?.id ?? null;

  return (
    <ScreenContainer>
      <View style={styles.header}>
        <Button
          title="Back"
          onPress={() => router.back()}
          variant="ghost"
          icon={<Ionicons name="arrow-back" size={18} color={COLORS.blue600} />}
          style={styles.backBtn}
        />
        <StatusBadge label={relBadge.label} tone={relBadge.tone} />
      </View>

      {isLoading ? (
        <LoadingView message="Loading privacy-masked professional profile..." />
      ) : isError || !profile ? (
        <ErrorView
          title="Profile Unavailable"
          message={
            error instanceof Error
              ? error.message
              : 'This profile is private, restricted to connections, or does not exist.'
          }
          onRetry={() => refetch()}
        />
      ) : (
        <View style={styles.content}>
          {actionNotice ? (
            <Card style={styles.successCard}>
              <Text style={styles.successText}>{actionNotice}</Text>
            </Card>
          ) : null}
          {actionError ? (
            <Card style={styles.errorCard}>
              <Text style={styles.errorText}>{actionError}</Text>
            </Card>
          ) : null}

          <Card style={styles.identityCard}>
            <View style={styles.identityRow}>
              {profile.avatar_url ? (
                <Image
                  source={{ uri: profile.avatar_url }}
                  style={styles.avatarImage}
                />
              ) : (
                <View style={styles.avatarFallback}>
                  <Ionicons name="person" size={26} color={COLORS.blue600} />
                </View>
              )}
              <View style={styles.identityMeta}>
                <Text style={styles.name}>{profile.display_name}</Text>
                {profile.headline ? (
                  <Text style={styles.headline}>{profile.headline}</Text>
                ) : null}
                {profile.industry ? (
                  <StatusBadge label={profile.industry} tone="navy" />
                ) : null}
              </View>
            </View>
          </Card>

          <Card style={styles.connectCard}>
            <View style={styles.connectHeader}>
              <Text style={styles.sectionTitle}>Connection Status</Text>
              <StatusBadge label={relBadge.label} tone={relBadge.tone} />
            </View>

            {relationshipStatus === 'connected' && relation?.connection_id ? (
              <Button
                title="View Connection & Shared Cards"
                onPress={() =>
                  router.push(
                    ROUTES.CONNECTION_DETAIL(
                      relation.connection_id as string
                    ) as unknown as Href
                  )
                }
                icon={
                  <Ionicons
                    name="people-outline"
                    size={18}
                    color={COLORS.textInverse}
                  />
                }
              />
            ) : relationshipStatus === 'request_sent' ? (
              <View style={styles.connectActionsWrap}>
                <Text style={styles.connectHint}>
                  Your invitation is pending acceptance.
                </Text>
                <View style={styles.actionRow}>
                  {relation?.connection_id ? (
                    <Button
                      title="Cancel Request"
                      variant="danger"
                      onPress={handleCancelPending}
                      loading={cancelConnection.isPending}
                      style={styles.flexBtn}
                    />
                  ) : null}
                  <Button
                    title="Outgoing List"
                    variant="outline"
                    onPress={() =>
                      router.push(ROUTES.OUTGOING_REQUESTS as unknown as Href)
                    }
                    style={styles.flexBtn}
                  />
                </View>
              </View>
            ) : relationshipStatus === 'request_received' && relation?.connection_id ? (
              <View style={styles.connectActionsWrap}>
                <Text style={styles.connectHint}>
                  This professional sent you a connection request.
                </Text>
                <View style={styles.actionRow}>
                  <Button
                    title="Reject"
                    variant="outline"
                    onPress={handleRejectIncoming}
                    loading={rejectRequest.isPending}
                    style={styles.flexBtn}
                  />
                  <Button
                    title="Accept & Share Card"
                    onPress={() => setPickerMode('accept')}
                    loading={acceptRequest.isPending}
                    style={styles.flexBtn}
                  />
                </View>
              </View>
            ) : canSendNewRequest ? (
              <View style={styles.connectActionsWrap}>
                <TextField
                  label="Intro Note (optional)"
                  value={introNote}
                  onChangeText={setIntroNote}
                  placeholder="Hi! Great connecting at the conference."
                  maxLength={300}
                />
                <Button
                  title="Connect"
                  onPress={() => setPickerMode('connect')}
                  loading={sendRequest.isPending}
                  icon={
                    <Ionicons
                      name="person-add-outline"
                      size={18}
                      color={COLORS.textInverse}
                    />
                  }
                />
              </View>
            ) : (
              <Text style={styles.connectHint}>
                Connection actions are unavailable for this profile.
              </Text>
            )}
          </Card>

          <BusinessCardPreview
            displayName={profile.display_name}
            jobTitle={profile.job_title}
            companyName={profile.company_name}
            department={profile.department}
            officeLocation={profile.office_location}
            workEmail={profile.work_email}
            workPhone={profile.work_phone}
            websiteUrl={profile.website_url}
            linkedinUrl={profile.linkedin_url}
            bio={profile.bio}
            cardTheme={profile.card_theme}
            accentColor={profile.accent_color}
            layoutStyle={profile.layout_style}
            fontStyle={profile.font_style}
            brandTagline={profile.brand_tagline}
            logoUrl={profile.logo_url}
          />

          {profile.skills && profile.skills.length > 0 ? (
            <Card style={styles.sectionCard}>
              <Text style={styles.sectionTitle}>Skills & Expertise</Text>
              <View style={styles.skillsWrap}>
                {profile.skills.map((skill) => (
                  <View key={skill} style={styles.skillChip}>
                    <Text style={styles.skillChipText}>{skill}</Text>
                  </View>
                ))}
              </View>
            </Card>
          ) : null}

          {profile.experience_summary ? (
            <Card style={styles.sectionCard}>
              <Text style={styles.sectionTitle}>Experience</Text>
              <Text style={styles.bodyText}>{profile.experience_summary}</Text>
            </Card>
          ) : null}

          {exportNotice ? (
            <Card>
              <Text style={styles.noticeText}>{exportNotice}</Text>
            </Card>
          ) : null}

          {profile.allow_vcf_download ? (
            <Button
              title="Download Approved Card (.vcf)"
              variant="outline"
              onPress={handleDownloadVcf}
              icon={
                <Ionicons
                  name="download-outline"
                  size={18}
                  color={COLORS.navy900}
                />
              }
            />
          ) : (
            <Card>
              <Text style={styles.noticeText}>
                VCF download is disabled by this profile&apos;s privacy settings.
              </Text>
            </Card>
          )}
        </View>
      )}

      <SharedProfilePickerModal
        visible={pickerMode !== null}
        title={
          pickerMode === 'accept'
            ? 'Accept & Choose Card to Share'
            : `Connect with ${profile?.display_name ?? 'Professional'}`
        }
        subtitle="Optionally share one of your eligible (Public or Connections Only) business cards."
        profiles={myProfiles}
        initialProfileId={defaultEligibleProfileId}
        confirmLabel={pickerMode === 'accept' ? 'Accept Request' : 'Send Request'}
        loading={sendRequest.isPending || acceptRequest.isPending}
        onConfirm={handleConfirmPicker}
        onCancel={() => setPickerMode(null)}
        onManageProfiles={() => {
          setPickerMode(null);
          router.push(ROUTES.BUSINESS_PROFILES);
        }}
      />
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  backBtn: {
    paddingHorizontal: 0,
    minHeight: 36,
  },
  content: {
    gap: SPACING.md,
  },
  identityCard: {
    gap: SPACING.sm,
  },
  identityRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  avatarImage: {
    width: 60,
    height: 60,
    borderRadius: RADII.pill,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  avatarFallback: {
    width: 60,
    height: 60,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.blueSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  identityMeta: {
    flex: 1,
    gap: 4,
    alignItems: 'flex-start',
  },
  name: {
    fontSize: 18,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  headline: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  connectCard: {
    gap: SPACING.sm,
  },
  connectHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  connectActionsWrap: {
    gap: SPACING.sm,
  },
  connectHint: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  actionRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  flexBtn: {
    flex: 1,
  },
  sectionCard: {
    gap: SPACING.sm,
  },
  sectionTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  bodyText: {
    ...TYPOGRAPHY.body,
    color: COLORS.textSecondary,
  },
  skillsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  skillChip: {
    backgroundColor: COLORS.blueSoft,
    borderColor: COLORS.blueBorder,
    borderWidth: 1,
    borderRadius: RADII.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  skillChipText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.blue600,
  },
  noticeText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  successCard: {
    backgroundColor: COLORS.successSoft,
  },
  successText: {
    ...TYPOGRAPHY.caption,
    color: '#047857',
    fontWeight: '600',
  },
  errorCard: {
    backgroundColor: COLORS.errorSoft,
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.error,
  },
});
