import React, { useState } from 'react';
import { Alert, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { type Href, useRouter } from 'expo-router';

import {
  Button,
  Card,
  EmptyStateView,
  ErrorView,
  LoadingView,
  ScreenContainer,
  SharedProfilePickerModal,
  StatusBadge,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useConnectionMutations,
  useIncomingRequests,
} from '@/src/hooks/useConnections';
import { useBusinessProfiles } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { ConnectionSummaryItem } from '@/src/types/api';

export function IncomingRequestsScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);

  const { data, isLoading, isError, error, refetch } = useIncomingRequests({
    limit: 30,
    offset: 0,
  });
  const { data: myProfiles = [] } = useBusinessProfiles();
  const { acceptRequest, rejectRequest } = useConnectionMutations();

  const [acceptingItem, setAcceptingItem] = useState<ConnectionSummaryItem | null>(
    null
  );
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const handleConfirmAccept = async (selectedProfileId: string | null) => {
    if (!acceptingItem) return;
    setNotice(null);
    setActionError(null);
    try {
      await acceptRequest.mutateAsync({
        connectionId: acceptingItem.id,
        sharedProfileId: selectedProfileId,
      });
      setNotice(`Connected with ${acceptingItem.peer_display_name}.`);
      setAcceptingItem(null);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Unable to accept connection request.'
      );
    }
  };

  const handleReject = (item: ConnectionSummaryItem) => {
    Alert.alert(
      'Reject Request',
      `Decline connection request from ${item.peer_display_name}?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Reject',
          style: 'destructive',
          onPress: async () => {
            setNotice(null);
            setActionError(null);
            try {
              await rejectRequest.mutateAsync(item.id);
              setNotice(`Rejected request from ${item.peer_display_name}.`);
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
        <StatusBadge label="Incoming" tone="blue" />
      </View>

      <Text style={styles.title}>Incoming Requests</Text>
      <Text style={styles.subtitle}>
        Accept requests and choose which of your cards to share mutually
      </Text>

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

      {!session ? (
        <ErrorView
          title="Sign in required"
          message="Sign in to view and respond to incoming connection requests."
          onRetry={() => router.push(ROUTES.LOGIN)}
        />
      ) : isLoading ? (
        <LoadingView message="Loading incoming requests..." />
      ) : isError ? (
        <ErrorView
          title="Could Not Load Requests"
          message={
            error instanceof Error ? error.message : 'Unable to load incoming requests.'
          }
          onRetry={() => refetch()}
        />
      ) : !data || data.items.length === 0 ? (
        <EmptyStateView
          icon="mail-open-outline"
          title="No incoming requests"
          description="Pending connection invitations sent to you will appear here."
          actionLabel="View My Connections"
          onAction={() => router.push(ROUTES.MY_CONNECTIONS as unknown as Href)}
        />
      ) : (
        <View style={styles.list}>
          {data.items.map((item) => (
            <Card key={item.id} style={styles.card}>
              <Pressable
                onPress={() =>
                  router.push(ROUTES.CONNECTION_DETAIL(item.id) as unknown as Href)
                }
                style={styles.rowHeader}
                accessibilityRole="button"
                accessibilityLabel={`Inspect request from ${item.peer_display_name}`}
              >
                {item.peer_avatar_url ? (
                  <Image
                    source={{ uri: item.peer_avatar_url }}
                    style={styles.avatarImage}
                  />
                ) : (
                  <View style={styles.avatarFallback}>
                    <Text style={styles.avatarInitial}>
                      {item.peer_display_name.trim().charAt(0).toUpperCase() || '?'}
                    </Text>
                  </View>
                )}
                <View style={styles.metaCol}>
                  <Text style={styles.name}>{item.peer_display_name}</Text>
                  {item.peer_headline ? (
                    <Text style={styles.headline}>{item.peer_headline}</Text>
                  ) : item.peer_job_title || item.peer_company_name ? (
                    <Text style={styles.headline}>
                      {[item.peer_job_title, item.peer_company_name]
                        .filter(Boolean)
                        .join(' • ')}
                    </Text>
                  ) : null}
                  <Text style={styles.dateText}>
                    Requested {new Date(item.created_at).toLocaleDateString()}
                  </Text>
                </View>
                <StatusBadge label="Request Received" tone="warning" />
              </Pressable>

              {item.note ? (
                <View style={styles.noteBox}>
                  <Text style={styles.noteText}>&ldquo;{item.note}&rdquo;</Text>
                </View>
              ) : null}

              <View style={styles.actionRow}>
                <Button
                  title="Reject"
                  variant="outline"
                  onPress={() => handleReject(item)}
                  loading={rejectRequest.isPending}
                  style={styles.flexBtn}
                />
                <Button
                  title="Accept & Share Card"
                  onPress={() => setAcceptingItem(item)}
                  loading={acceptRequest.isPending}
                  style={styles.flexBtn}
                />
              </View>
            </Card>
          ))}
        </View>
      )}

      <SharedProfilePickerModal
        visible={Boolean(acceptingItem)}
        title={`Accept ${acceptingItem?.peer_display_name ?? ''}`}
        subtitle="Select which of your eligible business cards to share upon connecting (optional)."
        profiles={myProfiles}
        initialProfileId={defaultEligibleProfileId}
        confirmLabel="Accept Request"
        loading={acceptRequest.isPending}
        onConfirm={handleConfirmAccept}
        onCancel={() => setAcceptingItem(null)}
        onManageProfiles={() => {
          setAcceptingItem(null);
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
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  list: {
    gap: SPACING.md,
  },
  card: {
    gap: SPACING.md,
  },
  rowHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  avatarImage: {
    width: 48,
    height: 48,
    borderRadius: RADII.pill,
  },
  avatarFallback: {
    width: 48,
    height: 48,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.blueSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarInitial: {
    fontSize: 18,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  metaCol: {
    flex: 1,
    gap: 2,
  },
  name: {
    fontSize: 16,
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
    fontStyle: 'italic',
  },
  actionRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  flexBtn: {
    flex: 1,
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
