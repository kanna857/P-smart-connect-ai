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
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useConnectionDetail,
  useConnectionMutations,
} from '@/src/hooks/useConnections';
import { useBusinessProfiles } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import type { RelationshipStatus } from '@/src/types/api';
import { exportBusinessCardVcf } from '@/src/utils/vcf';

function statusBadgeProps(status: RelationshipStatus): {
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

export function ConnectionDetailScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ connectionId?: string }>();
  const connectionId =
    typeof params.connectionId === 'string' ? params.connectionId : '';

  const { data, isLoading, isError, error, refetch } =
    useConnectionDetail(connectionId);
  const { data: myProfiles = [] } = useBusinessProfiles();
  const { acceptRequest, rejectRequest, cancelConnection, updateSharedProfile } =
    useConnectionMutations();

  const [pickerMode, setPickerMode] = useState<'accept' | 'update_share' | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const handleConfirmPicker = async (selectedProfileId: string | null) => {
    if (!data) return;
    setNotice(null);
    setActionError(null);
    try {
      if (pickerMode === 'accept') {
        await acceptRequest.mutateAsync({
          connectionId: data.connection.id,
          sharedProfileId: selectedProfileId,
        });
        setNotice('Connection request accepted.');
      } else if (pickerMode === 'update_share') {
        await updateSharedProfile.mutateAsync({
          connectionId: data.connection.id,
          sharedProfileId: selectedProfileId,
        });
        setNotice(
          selectedProfileId
            ? 'Updated the business profile you share on this connection.'
            : 'Cleared your shared business card on this connection.'
        );
      }
      setPickerMode(null);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Unable to update connection.'
      );
    }
  };

  const handleReject = () => {
    if (!data) return;
    Alert.alert(
      'Reject Request',
      `Decline the request from ${data.connection.peer_display_name}?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Reject',
          style: 'destructive',
          onPress: async () => {
            setNotice(null);
            setActionError(null);
            try {
              await rejectRequest.mutateAsync(data.connection.id);
              setNotice('Connection request rejected.');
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

  const handleCancelOrRemove = (isAccepted: boolean) => {
    if (!data) return;
    Alert.alert(
      isAccepted ? 'Remove Connection' : 'Cancel Pending Request',
      isAccepted
        ? `Remove ${data.connection.peer_display_name} from your connections? Mutual connections-only card access will stop immediately.`
        : `Withdraw your pending connection request to ${data.connection.peer_display_name}?`,
      [
        { text: 'Keep', style: 'cancel' },
        {
          text: isAccepted ? 'Remove Connection' : 'Cancel Request',
          style: 'destructive',
          onPress: async () => {
            setNotice(null);
            setActionError(null);
            try {
              await cancelConnection.mutateAsync(data.connection.id);
              setNotice(
                isAccepted ? 'Connection removed.' : 'Pending request cancelled.'
              );
            } catch (err) {
              setActionError(
                err instanceof Error ? err.message : 'Unable to update connection.'
              );
            }
          },
        },
      ]
    );
  };

  const handleExportVcf = async () => {
    if (!data?.peer_shared_profile) return;
    try {
      const res = await exportBusinessCardVcf(data.peer_shared_profile, true);
      setNotice(`Exported ${res.filename}`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to export VCF.');
    }
  };

  const conn = data?.connection;
  const badge = conn ? statusBadgeProps(conn.relationship_status) : null;
  const canEditMySharedProfile =
    conn &&
    (conn.status === 'accepted' ||
      (conn.status === 'pending' && conn.direction === 'outgoing'));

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
        {badge ? <StatusBadge label={badge.label} tone={badge.tone} /> : null}
      </View>

      {isLoading ? (
        <LoadingView message="Loading connection details..." />
      ) : isError || !data || !conn ? (
        <ErrorView
          title="Connection Unavailable"
          message={
            error instanceof Error
              ? error.message
              : 'You do not have access to this connection.'
          }
          onRetry={() => refetch()}
        />
      ) : (
        <View style={styles.content}>
          {notice ? (
            <Card style={styles.noticeCard}>
              <Text style={styles.noticeText}>{notice}</Text>
            </Card>
          ) : null}
          {actionError ? (
            <Card style={styles.errorCard}>
              <Text style={styles.errorText}>{actionError}</Text>
            </Card>
          ) : null}

          <Card style={styles.peerHeaderCard}>
            <View style={styles.rowHeader}>
              {conn.peer_avatar_url ? (
                <Image
                  source={{ uri: conn.peer_avatar_url }}
                  style={styles.avatarImage}
                />
              ) : (
                <View style={styles.avatarFallback}>
                  <Text style={styles.avatarInitial}>
                    {conn.peer_display_name.trim().charAt(0).toUpperCase() || '?'}
                  </Text>
                </View>
              )}
              <View style={styles.metaCol}>
                <Text style={styles.name}>{conn.peer_display_name}</Text>
                {conn.peer_headline ? (
                  <Text style={styles.headline}>{conn.peer_headline}</Text>
                ) : conn.peer_job_title || conn.peer_company_name ? (
                  <Text style={styles.headline}>
                    {[conn.peer_job_title, conn.peer_company_name]
                      .filter(Boolean)
                      .join(' • ')}
                  </Text>
                ) : null}
                <Text style={styles.dateText}>
                  Requested {new Date(conn.created_at).toLocaleDateString()}
                  {conn.responded_at
                    ? ` • Updated ${new Date(conn.responded_at).toLocaleDateString()}`
                    : ''}
                </Text>
              </View>
            </View>
            {conn.note ? (
              <View style={styles.noteBox}>
                <Text style={styles.noteText}>Request note: &ldquo;{conn.note}&rdquo;</Text>
              </View>
            ) : null}
          </Card>

          {conn.status === 'pending' && conn.direction === 'incoming' ? (
            <View style={styles.actionRow}>
              <Button
                title="Reject"
                variant="outline"
                onPress={handleReject}
                loading={rejectRequest.isPending}
                style={styles.flexBtn}
              />
              <Button
                title="Accept Request"
                onPress={() => setPickerMode('accept')}
                loading={acceptRequest.isPending}
                style={styles.flexBtn}
              />
            </View>
          ) : null}

          {conn.status === 'pending' && conn.direction === 'outgoing' ? (
            <Button
              title="Cancel Pending Request"
              variant="danger"
              onPress={() => handleCancelOrRemove(false)}
              loading={cancelConnection.isPending}
            />
          ) : null}

          <Card style={styles.sectionCard}>
            <View style={styles.sectionHeaderRow}>
              <Text style={styles.sectionTitle}>Your Shared Business Profile</Text>
              {canEditMySharedProfile ? (
                <Button
                  title={data.my_shared_profile ? 'Change' : 'Select Card'}
                  variant="outline"
                  onPress={() => setPickerMode('update_share')}
                />
              ) : null}
            </View>
            {data.my_shared_profile ? (
              <Text style={styles.bodyText}>
                Sharing{' '}
                <Text style={styles.bold}>
                  {data.my_shared_profile.profile_label ||
                    data.my_shared_profile.display_name}
                </Text>{' '}
                ({data.my_shared_profile.visibility_scope ?? 'private'})
              </Text>
            ) : (
              <Text style={styles.bodyText}>
                You have not attached a specific business card to this connection yet.
              </Text>
            )}
          </Card>

          <Card style={styles.sectionCard}>
            <Text style={styles.sectionTitle}>
              {conn.peer_display_name}&apos;s Shared Profile
            </Text>
            {data.peer_shared_profile ? (
              <View style={styles.sharedProfileContent}>
                <BusinessCardPreview
                  displayName={data.peer_shared_profile.display_name}
                  jobTitle={data.peer_shared_profile.job_title}
                  companyName={data.peer_shared_profile.company_name}
                  department={data.peer_shared_profile.department}
                  officeLocation={data.peer_shared_profile.office_location}
                  workEmail={data.peer_shared_profile.work_email}
                  workPhone={data.peer_shared_profile.work_phone}
                  websiteUrl={data.peer_shared_profile.website_url}
                  linkedinUrl={data.peer_shared_profile.linkedin_url}
                  bio={data.peer_shared_profile.bio}
                  cardTheme={data.peer_shared_profile.card_theme}
                  accentColor={data.peer_shared_profile.accent_color}
                  layoutStyle={data.peer_shared_profile.layout_style}
                  fontStyle={data.peer_shared_profile.font_style}
                  brandTagline={data.peer_shared_profile.brand_tagline}
                  logoUrl={data.peer_shared_profile.logo_url}
                />
                {data.peer_shared_profile.skills &&
                data.peer_shared_profile.skills.length > 0 ? (
                  <View style={styles.skillsWrap}>
                    {data.peer_shared_profile.skills.map((skill) => (
                      <View key={skill} style={styles.skillChip}>
                        <Text style={styles.skillChipText}>{skill}</Text>
                      </View>
                    ))}
                  </View>
                ) : null}
                {data.peer_shared_profile.experience_summary ? (
                  <Text style={styles.bodyText}>
                    {data.peer_shared_profile.experience_summary}
                  </Text>
                ) : null}
                {data.peer_shared_profile.allow_vcf_download ? (
                  <Button
                    title="Export Approved Card (.vcf)"
                    variant="outline"
                    onPress={handleExportVcf}
                    icon={
                      <Ionicons
                        name="download-outline"
                        size={18}
                        color={COLORS.navy900}
                      />
                    }
                  />
                ) : null}
              </View>
            ) : (
              <View style={styles.unsharedWrap}>
                <Text style={styles.bodyText}>
                  {conn.status === 'accepted'
                    ? `${conn.peer_display_name} has not shared a specific business card on this connection yet (only fields marked public/connections-only are ever shown).`
                    : 'Connections-only cards become visible only after the request is accepted.'}
                </Text>
                {conn.peer_discover_profile_id ? (
                  <Button
                    title="View Public Discover Card"
                    variant="outline"
                    onPress={() =>
                      router.push(
                        ROUTES.DISCOVER_PROFILE(
                          conn.peer_discover_profile_id as string
                        ) as unknown as Href
                      )
                    }
                  />
                ) : null}
              </View>
            )}
          </Card>

          {conn.status === 'accepted' ? (
            <Button
              title="Remove Connection"
              variant="danger"
              onPress={() => handleCancelOrRemove(true)}
              loading={cancelConnection.isPending}
            />
          ) : null}
        </View>
      )}

      <SharedProfilePickerModal
        visible={pickerMode !== null}
        title={
          pickerMode === 'accept'
            ? `Share Card & Accept ${conn?.peer_display_name ?? ''}`
            : 'Choose Your Shared Business Card'
        }
        subtitle="Only cards set to Public or Connections Only can be shared with connections."
        profiles={myProfiles}
        initialProfileId={data?.my_shared_profile?.id ?? null}
        confirmLabel={pickerMode === 'accept' ? 'Accept Request' : 'Save Selection'}
        loading={acceptRequest.isPending || updateSharedProfile.isPending}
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
  peerHeaderCard: {
    gap: SPACING.sm,
  },
  rowHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  avatarImage: {
    width: 56,
    height: 56,
    borderRadius: RADII.pill,
  },
  avatarFallback: {
    width: 56,
    height: 56,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.blueSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarInitial: {
    fontSize: 20,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  metaCol: {
    flex: 1,
    gap: 2,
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
  dateText: {
    fontSize: 11,
    color: COLORS.textMuted,
  },
  noteBox: {
    backgroundColor: COLORS.surfaceAlt,
    borderRadius: RADII.sm,
    padding: SPACING.sm,
  },
  noteText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.navy800,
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
  sectionHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  sectionTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  bodyText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
    lineHeight: 19,
  },
  bold: {
    fontWeight: '700',
    color: COLORS.navy900,
  },
  sharedProfileContent: {
    gap: SPACING.md,
  },
  unsharedWrap: {
    gap: SPACING.sm,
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
    paddingVertical: 4,
  },
  skillChipText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.blue600,
  },
  noticeCard: {
    backgroundColor: COLORS.successSoft,
  },
  noticeText: {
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
