import React, { useState } from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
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
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useIncomingRequests,
  useMyConnections,
  useOutgoingRequests,
} from '@/src/hooks/useConnections';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { ConnectionSummaryItem } from '@/src/types/api';

const PAGE_SIZE = 15;

export function MyConnectionsScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);

  const [queryInput, setQueryInput] = useState('');
  const [appliedQuery, setAppliedQuery] = useState('');
  const [offset, setOffset] = useState(0);

  const { data, isLoading, isError, error, refetch, isFetching } = useMyConnections({
    q: appliedQuery || undefined,
    limit: PAGE_SIZE,
    offset,
  });
  const { data: incomingData } = useIncomingRequests({ limit: 1, offset: 0 });
  const { data: outgoingData } = useOutgoingRequests({ limit: 1, offset: 0 });

  const handleSearch = () => {
    setOffset(0);
    setAppliedQuery(queryInput.trim());
  };

  const renderConnectionCard = (item: ConnectionSummaryItem) => (
    <Pressable
      key={item.id}
      onPress={() => router.push(ROUTES.CONNECTION_DETAIL(item.id) as unknown as Href)}
      accessibilityRole="button"
      accessibilityLabel={`Open connection with ${item.peer_display_name}`}
    >
      <Card style={styles.connectionCard}>
        <View style={styles.rowHeader}>
          {item.peer_avatar_url ? (
            <Image source={{ uri: item.peer_avatar_url }} style={styles.avatarImage} />
          ) : (
            <View style={styles.avatarFallback}>
              <Text style={styles.avatarInitial}>
                {item.peer_display_name.trim().charAt(0).toUpperCase() || '?'}
              </Text>
            </View>
          )}

          <View style={styles.metaCol}>
            <Text style={styles.name} numberOfLines={1}>
              {item.peer_display_name}
            </Text>
            {item.peer_headline ? (
              <Text style={styles.headline} numberOfLines={2}>
                {item.peer_headline}
              </Text>
            ) : item.peer_job_title || item.peer_company_name ? (
              <Text style={styles.headline} numberOfLines={2}>
                {[item.peer_job_title, item.peer_company_name]
                  .filter(Boolean)
                  .join(' • ')}
              </Text>
            ) : null}
            <Text style={styles.dateText}>
              Connected{' '}
              {new Date(item.responded_at || item.updated_at).toLocaleDateString()}
            </Text>
          </View>

          <Ionicons name="chevron-forward" size={18} color={COLORS.textMuted} />
        </View>

        <View style={styles.badgesRow}>
          <StatusBadge label="Connected" tone="success" />
          <StatusBadge
            label={
              item.peer_shared_profile_id
                ? 'Shared Card Available'
                : 'Basic Identity Only'
            }
            tone={item.peer_shared_profile_id ? 'blue' : 'navy'}
          />
          {item.my_shared_profile_id ? (
            <StatusBadge label="You Shared Card" tone="blue" />
          ) : null}
        </View>
      </Card>
    </Pressable>
  );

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
        <StatusBadge label="My Network" tone="success" />
      </View>

      <Text style={styles.title}>My Connections</Text>
      <Text style={styles.subtitle}>
        Manage accepted professional connections and mutually shared digital cards
      </Text>

      {!session ? (
        <ErrorView
          title="Sign in required"
          message="Sign in to view your accepted connections and shared profiles."
          onRetry={() => router.push(ROUTES.LOGIN)}
        />
      ) : (
        <>
          <View style={styles.navGrid}>
            <Button
              title={`Incoming (${incomingData?.total_count ?? 0})`}
              variant="outline"
              onPress={() => router.push(ROUTES.INCOMING_REQUESTS as unknown as Href)}
              style={styles.flexBtn}
              icon={<Ionicons name="mail-unread-outline" size={16} color={COLORS.navy900} />}
            />
            <Button
              title={`Outgoing (${outgoingData?.total_count ?? 0})`}
              variant="outline"
              onPress={() => router.push(ROUTES.OUTGOING_REQUESTS as unknown as Href)}
              style={styles.flexBtn}
              icon={<Ionicons name="paper-plane-outline" size={16} color={COLORS.navy900} />}
            />
          </View>

          <Card style={styles.searchCard}>
            <TextField
              label="Search Connections"
              value={queryInput}
              onChangeText={setQueryInput}
              placeholder="Name, headline, role, company, or industry"
              onSubmitEditing={handleSearch}
              returnKeyType="search"
            />
            <View style={styles.navGrid}>
              <Button
                title="Search"
                onPress={handleSearch}
                loading={isFetching}
                style={styles.flexBtn}
              />
              {appliedQuery ? (
                <Button
                  title="Clear"
                  variant="ghost"
                  onPress={() => {
                    setQueryInput('');
                    setAppliedQuery('');
                    setOffset(0);
                  }}
                />
              ) : null}
            </View>
          </Card>

          {isLoading ? (
            <LoadingView message="Loading accepted connections..." />
          ) : isError ? (
            <ErrorView
              title="Unable to Load Connections"
              message={
                error instanceof Error ? error.message : 'Connection service unavailable.'
              }
              onRetry={() => refetch()}
            />
          ) : !data || data.items.length === 0 ? (
            <EmptyStateView
              icon="people-outline"
              title="No accepted connections yet"
              description="Discover registered professionals, send requests, or accept incoming invitations to build your network."
              actionLabel="Browse Discover"
              onAction={() => router.push(ROUTES.TABS_DISCOVER as unknown as Href)}
            />
          ) : (
            <View style={styles.list}>
              <Text style={styles.countText}>
                Showing {offset + 1}–{offset + data.items.length} of {data.total_count}{' '}
                connection{data.total_count === 1 ? '' : 's'}
              </Text>
              {data.items.map(renderConnectionCard)}
              <View style={styles.navGrid}>
                <Button
                  title="Previous"
                  variant="outline"
                  onPress={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                  disabled={offset === 0 || isFetching}
                  style={styles.flexBtn}
                />
                <Button
                  title="Next Page"
                  variant="outline"
                  onPress={() => setOffset(offset + PAGE_SIZE)}
                  disabled={!data.has_more || isFetching}
                  style={styles.flexBtn}
                />
              </View>
            </View>
          )}
        </>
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
  navGrid: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  flexBtn: {
    flex: 1,
  },
  searchCard: {
    gap: SPACING.sm,
  },
  list: {
    gap: SPACING.md,
  },
  countText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
    fontWeight: '600',
  },
  connectionCard: {
    gap: SPACING.sm,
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
    borderWidth: 1,
    borderColor: COLORS.border,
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
  badgesRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
  },
});
