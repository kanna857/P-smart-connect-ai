import React from 'react';
import { StyleSheet, Switch, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge } from '@/src/components';
import { ENV, isSupabaseConfigured } from '@/src/constants/env';
import { COLORS, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { useAppStore } from '@/src/store/useAppStore';

export function SettingsScreen() {
  const router = useRouter();
  const autoEnhanceScans = useAppStore((s) => s.autoEnhanceScans);
  const hapticFeedbackEnabled = useAppStore((s) => s.hapticFeedbackEnabled);
  const compactContactCards = useAppStore((s) => s.compactContactCards);
  const togglePreference = useAppStore((s) => s.togglePreference);

  const supabaseReady = isSupabaseConfigured();

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <Button
          title="Back"
          onPress={() => router.back()}
          variant="ghost"
          icon={<Ionicons name="arrow-back" size={18} color={COLORS.blue600} />}
          style={styles.backBtn}
        />
        <StatusBadge label="Phase 1 Settings" tone="blue" />
      </View>

      <Text style={styles.title}>Application Settings</Text>

      <Card style={styles.sectionCard}>
        <Text style={styles.sectionTitle}>Workspace Preferences</Text>

        <View style={styles.switchRow}>
          <View style={styles.switchLabel}>
            <Text style={styles.rowTitle}>Auto-enhance scan contrast</Text>
            <Text style={styles.rowSub}>Applies preprocessing normalization before OCR</Text>
          </View>
          <Switch
            value={autoEnhanceScans}
            onValueChange={() => togglePreference('autoEnhanceScans')}
            trackColor={{ false: COLORS.borderStrong, true: COLORS.blue500 }}
          />
        </View>

        <View style={styles.switchRow}>
          <View style={styles.switchLabel}>
            <Text style={styles.rowTitle}>Haptic feedback</Text>
            <Text style={styles.rowSub}>Subtle confirmation on card capture</Text>
          </View>
          <Switch
            value={hapticFeedbackEnabled}
            onValueChange={() => togglePreference('hapticFeedbackEnabled')}
            trackColor={{ false: COLORS.borderStrong, true: COLORS.blue500 }}
          />
        </View>

        <View style={styles.switchRow}>
          <View style={styles.switchLabel}>
            <Text style={styles.rowTitle}>Compact contact cards</Text>
            <Text style={styles.rowSub}>Dense list layout for large directories</Text>
          </View>
          <Switch
            value={compactContactCards}
            onValueChange={() => togglePreference('compactContactCards')}
            trackColor={{ false: COLORS.borderStrong, true: COLORS.blue500 }}
          />
        </View>
      </Card>

      <Card style={styles.sectionCard}>
        <Text style={styles.sectionTitle}>Client Environment (Public Only)</Text>
        <View style={styles.envRow}>
          <Text style={styles.envKey}>Environment</Text>
          <Text style={styles.envValue}>{ENV.APP_ENV}</Text>
        </View>
        <View style={styles.envRow}>
          <Text style={styles.envKey}>Backend API</Text>
          <Text style={styles.envValue}>{ENV.API_URL}</Text>
        </View>
        <View style={styles.envRow}>
          <Text style={styles.envKey}>Supabase Client</Text>
          <Text style={styles.envValue}>
            {supabaseReady ? 'Configured (Anon Key)' : 'Not configured (placeholder)'}
          </Text>
        </View>
      </Card>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  headerRow: {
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
  sectionCard: {
    gap: SPACING.md,
  },
  sectionTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  switchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.md,
    paddingVertical: SPACING.xs,
  },
  switchLabel: {
    flex: 1,
    gap: 2,
  },
  rowTitle: {
    fontSize: 15,
    fontWeight: '600',
    color: COLORS.textPrimary,
  },
  rowSub: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  envRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: SPACING.md,
    paddingVertical: 4,
  },
  envKey: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
  },
  envValue: {
    ...TYPOGRAPHY.caption,
    color: COLORS.navy900,
    fontWeight: '600',
    flexShrink: 1,
    textAlign: 'right',
  },
});
