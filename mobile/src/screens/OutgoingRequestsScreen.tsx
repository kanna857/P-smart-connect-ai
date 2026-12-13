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
  StatusBadge,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useConnectionMutations,
  useOutgoingRequests,
} from '@/src/hooks/useConnections';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { ConnectionSummaryItem, RelationshipStatus } from '@/src/types/api';

function mapStatusBadge(status: RelationshipStatus): {
  label: string;
  tone: 'blue' | 'success' | 'warning' | 'error' | 'navy';
} {
  switch (status) {
    case 'request_sent':
      return { label: 'Request Sent', tone: 'blue' };
    case 'request_rejected':
      return { label: 'Request Rejected', tone: 'error' };
    case 'request_cancelled':
      return { label: 'Request Cancelled', tone: 'navy' };
    default:
      return { label: status, tone: 'blue' };
  }
}

export function OutgoingRequestsScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);

  const { data, isLoading, isError, error, refetch } = useOutgoingRequests({
    limit: 30,
    offset: 0,
  });
  const { cancelConnection } = useConnectionMutations();

  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const handleCancel = (item: ConnectionSummaryItem) => {
    Alert.alert(
      'Cancel Pending Request',
      `Withdraw your connection request to ${item.peer_display_name}?`,
      [
        { text: 'Keep Request', style: 'cancel' },
        {
          text: 'Cancel Request',
          style: 'destructive',
          onPress: async () => {
            setNotice(null);
            setActionError(null);
            try {
              await cancelConnection.mutateAsync(item.id);
              setNotice(`Cancelled request to ${item.peer_display_name}.`);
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
        <StatusBadge label="Outgoing" tone="navy" />
      </View>

      <Text style={styles.title}>Outgoing Requests</Text>
      <Text style={styles.subtitle}>
        Track sent invitations and cancel pending requests anytime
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
          message="Sign in to track your sent connection requests."
          onRetry={() => router.push(ROUTES.LOGIN)}
        />
      ) : isLoading ? (
        <LoadingView message="Loading outgoing requests..." />
      ) : isError ? (
        <ErrorView
          title="Could Not Load Outgoing Requests"
          message={
            error instanceof Error ? error.message : 'Unable to load outgoing requests.'
          }
          onRetry={() => refetch()}
        />
      ) : !data || data.items.length === 0 ? (
        <EmptyStateView
          icon="paper-plane-outline"
          title="No outgoing requests"
          description="Invitations you send from Discover Profiles will appear here."
          actionLabel="Discover Professionals"
          onAction={() => router.push(ROUTES.TABS_DISCOVER as unknown as Href)}
        />
      ) : (
        <View style={styles.list}>
          {data.items.map((item) => {
            const badge = mapStatusBadge(item.relationship_status);
            return (
              <Card key={item.id} style={styles.card}>
                <Pressable
                  onPress={() =>
                    router.push(ROUTES.CONNECTION_DETAIL(item.id) as unknown as Href)
                  }
                  style={styles.rowHeader}
                  accessibilityRole="button"
                  accessibilityLabel={`Open outgoing request to ${item.peer_display_name}`}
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
                      Sent {new Date(item.created_at).toLocaleDateString()}
                    </Text>
                  </View>
                  <StatusBadge label={badge.label} tone={badge.tone} />
                </Pressable>

                <View style={styles.actionRow}>
                  <Button
                    title="Details"
                    variant="outline"
                    onPress={() =>
                      router.push(ROUTES.CONNECTION_DETAIL(item.id) as unknown as Href)
                    }
                    style={styles.flexBtn}
                  />
                  {item.status === 'pending' ? (
                    <Button
                      title="Cancel Request"
                      variant="danger"
                      onPress={() => handleCancel(item)}
                      loading={cancelConnection.isPending}
                      style={styles.flexBtn}
                    />
                  ) : item.peer_discover_profile_id ? (
                    <Button
                      title="View Profile"
                      variant="outline"
                      onPress={() =>
                        router.push(
                          ROUTES.DISCOVER_PROFILE(
                            item.peer_discover_profile_id as string
                          ) as unknown as Href
                        )
                      }
                      style={styles.flexBtn}
                    />
                  ) : null}
                </View>
              </Card>
            );
          })}
        </View>
      )}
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
