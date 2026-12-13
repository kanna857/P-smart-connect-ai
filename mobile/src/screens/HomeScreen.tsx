import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import {
  Button,
  Card,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
} from '@/src/components';
import { ENV } from '@/src/constants/env';
import { BRAND, COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { useBackendHealth } from '@/src/hooks/useBackendHealth';
import { usePersonalProfile } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { useAppStore } from '@/src/store/useAppStore';
import { useAuthStore } from '@/src/store/useAuthStore';
import { formatShortTime, formatUptime } from '@/src/utils/formatters';

const QUICK_MODULES = [
  {
    title: 'Business Cards',
    subtitle: 'Customize & export VCF',
    icon: 'card-outline' as const,
    route: ROUTES.BUSINESS_PROFILES,
  },
  {
    title: 'AI Card Scanner',
    subtitle: 'Camera & OCR pipeline',
    icon: 'scan-outline' as const,
    route: ROUTES.TABS_SCANNER,
  },
  {
    title: 'Contacts Vault',
    subtitle: 'Consent-first directory',
    icon: 'people-outline' as const,
    route: ROUTES.TABS_CONTACTS,
  },
  {
    title: 'Privacy & Consent',
    subtitle: 'Visibility & data controls',
    icon: 'shield-checkmark-outline' as const,
    route: ROUTES.PRIVACY_SETTINGS,
  },
];

export function HomeScreen() {
  const router = useRouter();
  const previewName = useAppStore((s) => s.previewDisplayName);
  const authUser = useAuthStore((s) => s.user);
  const { data: personalProfile } = usePersonalProfile();
  const { data: health, isLoading, isError, error, refetch, isRefetching } = useBackendHealth();

  const displayName =
    personalProfile?.full_name ||
    (authUser?.user_metadata?.full_name as string | undefined) ||
    authUser?.email ||
    previewName;

  return (
    <ScreenContainer>
      <View style={styles.topBar}>
        <View>
          <Text style={styles.overline}>{BRAND.name}</Text>
          <Text style={styles.greeting}>Hello, {displayName}</Text>
        </View>
        <Pressable
          onPress={() => router.push(ROUTES.SETTINGS)}
          style={styles.settingsButton}
          accessibilityLabel="Open Settings"
        >
          <Ionicons name="settings-outline" size={22} color={COLORS.navy900} />
        </Pressable>
      </View>

      <Card variant="navy" style={styles.heroCard}>
        <View style={styles.heroTopRow}>
          <StatusBadge label="Phase 1 • Workspace Ready" tone="navy" />
          <Ionicons name="card-outline" size={24} color={COLORS.cyan400} />
        </View>
        <Text style={styles.heroTitle}>{BRAND.tagline}</Text>
        <Text style={styles.heroBody}>
          Navigation, state management, theme system, and backend API connectivity are
          ready for Phase 2 AI scanning.
        </Text>
        <Button
          title="Open AI Scanner Preview"
          onPress={() => router.push(ROUTES.TABS_SCANNER)}
          variant="primary"
          icon={<Ionicons name="scan" size={18} color={COLORS.textInverse} />}
        />
      </Card>

      <View style={styles.sectionHeader}>
        <Text style={styles.sectionTitle}>Platform Modules</Text>
      </View>

      <View style={styles.grid}>
        {QUICK_MODULES.map((item) => (
          <Pressable
            key={item.title}
            onPress={() => router.push(item.route)}
            style={({ pressed }) => [styles.gridItem, pressed && styles.pressed]}
          >
            <Card style={styles.moduleCard}>
              <View style={styles.moduleIcon}>
                <Ionicons name={item.icon} size={22} color={COLORS.blue600} />
              </View>
              <Text style={styles.moduleTitle}>{item.title}</Text>
              <Text style={styles.moduleSubtitle}>{item.subtitle}</Text>
            </Card>
          </Pressable>
        ))}
      </View>

      <View style={styles.sectionHeader}>
        <Text style={styles.sectionTitle}>Backend Connectivity</Text>
        <Text style={styles.endpointCaption}>{ENV.API_URL}/health</Text>
      </View>

      {isLoading ? (
        <LoadingView message="Checking FastAPI backend health..." />
      ) : isError ? (
        <ErrorView
          title="Backend Offline"
          message={
            error instanceof Error
              ? `${error.message} Start FastAPI on port 8000 and retry.`
              : 'Unable to reach backend.'
          }
          onRetry={() => refetch()}
        />
      ) : health ? (
        <Card style={styles.healthCard}>
          <View style={styles.healthRow}>
            <StatusBadge
              label={`API ${health.status.toUpperCase()}`}
              tone={health.status === 'healthy' ? 'success' : 'warning'}
            />
            <Text style={styles.metaText}>v{health.version}</Text>
          </View>
          <View style={styles.metricsRow}>
            <View style={styles.metricBox}>
              <Text style={styles.metricLabel}>Uptime</Text>
              <Text style={styles.metricValue}>{formatUptime(health.uptime_seconds)}</Text>
            </View>
            <View style={styles.metricBox}>
              <Text style={styles.metricLabel}>Database</Text>
              <Text style={styles.metricValue}>
                {health.checks.database?.status ?? 'unknown'}
              </Text>
            </View>
            <View style={styles.metricBox}>
              <Text style={styles.metricLabel}>Checked</Text>
              <Text style={styles.metricValue}>{formatShortTime(health.timestamp)}</Text>
            </View>
          </View>
          <Button
            title={isRefetching ? 'Refreshing...' : 'Refresh Health'}
            onPress={() => refetch()}
            loading={isRefetching}
            variant="outline"
          />
        </Card>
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
  overline: {
    ...TYPOGRAPHY.overline,
    color: COLORS.blue600,
  },
  greeting: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  settingsButton: {
    width: 44,
    height: 44,
    borderRadius: RADII.md,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  heroCard: {
    gap: SPACING.md,
  },
  heroTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  heroTitle: {
    ...TYPOGRAPHY.title,
    color: COLORS.textInverse,
  },
  heroBody: {
    ...TYPOGRAPHY.body,
    color: COLORS.textInverseMuted,
  },
  sectionHeader: {
    gap: 2,
  },
  sectionTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  endpointCaption: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.md,
  },
  gridItem: {
    width: '48%',
    flexGrow: 1,
  },
  pressed: {
    opacity: 0.9,
  },
  moduleCard: {
    gap: SPACING.xs,
  },
  moduleIcon: {
    width: 40,
    height: 40,
    borderRadius: RADII.md,
    backgroundColor: COLORS.blueSoft,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: SPACING.xs,
  },
  moduleTitle: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 15,
    color: COLORS.textPrimary,
  },
  moduleSubtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  healthCard: {
    gap: SPACING.md,
  },
  healthRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  metaText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
  },
  metricsRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  metricBox: {
    flex: 1,
    backgroundColor: COLORS.surfaceAlt,
    borderRadius: RADII.sm,
    padding: SPACING.sm,
    gap: 2,
  },
  metricLabel: {
    fontSize: 11,
    fontWeight: '600',
    color: COLORS.textMuted,
  },
  metricValue: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy900,
  },
});
