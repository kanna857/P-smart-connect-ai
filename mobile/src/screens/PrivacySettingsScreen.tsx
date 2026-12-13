import React, { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Switch, Text, View } from 'react-native';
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
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { usePersonalProfile, useProfileMutations } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { ProfileVisibility } from '@/src/types/api';

const VISIBILITY_OPTIONS: { value: ProfileVisibility; label: string }[] = [
  { value: 'private', label: 'Private' },
  { value: 'connections_only', label: 'Connections Only' },
  { value: 'public', label: 'Public' },
];

export function PrivacySettingsScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);
  const { data: profile, isLoading, isError, error, refetch } = usePersonalProfile();
  const { updatePrivacy } = useProfileMutations();

  const [deviceConsent, setDeviceConsent] = useState(false);
  const [marketingOptIn, setMarketingOptIn] = useState(false);
  const [analyticsConsent, setAnalyticsConsent] = useState(false);
  const [defaultVisibility, setDefaultVisibility] =
    useState<ProfileVisibility>('private');
  const [isDiscoverable, setIsDiscoverable] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (profile) {
      setDeviceConsent(profile.device_contacts_consent);
      setMarketingOptIn(profile.marketing_opt_in);
      setAnalyticsConsent(profile.analytics_consent);
      setDefaultVisibility(profile.profile_visibility_default ?? 'private');
      setIsDiscoverable(Boolean(profile.is_discoverable));
    }
  }, [profile]);

  const handleSave = async () => {
    setNotice(null);
    setSaveError(null);
    try {
      await updatePrivacy.mutateAsync({
        device_contacts_consent: deviceConsent,
        marketing_opt_in: marketingOptIn,
        analytics_consent: analyticsConsent,
        profile_visibility_default: defaultVisibility,
        is_discoverable: isDiscoverable,
      });
      setNotice('Privacy & consent preferences saved.');
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : 'Unable to save privacy settings.'
      );
    }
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
        <StatusBadge label="Privacy & Consent" tone="success" />
      </View>

      <Text style={styles.title}>Privacy Settings</Text>

      {!session ? (
        <ErrorView
          title="Sign in required"
          message="Sign in with Supabase Auth to manage persisted privacy and consent settings."
          onRetry={() => router.push(ROUTES.LOGIN)}
        />
      ) : isLoading ? (
        <LoadingView message="Loading privacy settings..." />
      ) : isError ? (
        <ErrorView
          title="Could not load settings"
          message={error instanceof Error ? error.message : 'Backend unavailable.'}
          onRetry={() => refetch()}
        />
      ) : (
        <Card style={styles.card}>
          {notice ? <Text style={styles.successText}>{notice}</Text> : null}
          {saveError ? <Text style={styles.errorText}>{saveError}</Text> : null}

          <View style={styles.row}>
            <View style={styles.rowText}>
              <Text style={styles.rowTitle}>Device Contacts Consent</Text>
              <Text style={styles.rowSub}>
                Explicit opt-in required before saving to or reading device address book
              </Text>
            </View>
            <Switch value={deviceConsent} onValueChange={setDeviceConsent} />
          </View>

          <View style={styles.visibilitySection}>
            <Text style={styles.rowTitle}>Default New Business Card Visibility</Text>
            <Text style={styles.rowSub}>
              Choose whether new cards default to Private, Connections Only, or Public
            </Text>
            <View style={styles.pillRow}>
              {VISIBILITY_OPTIONS.map((option) => {
                const active = defaultVisibility === option.value;
                return (
                  <Pressable
                    key={option.value}
                    onPress={() => setDefaultVisibility(option.value)}
                    style={[styles.pill, active && styles.pillActive]}
                  >
                    <Text style={[styles.pillText, active && styles.pillTextActive]}>
                      {option.label}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
          </View>

          <View style={styles.row}>
            <View style={styles.rowText}>
              <Text style={styles.rowTitle}>Allow Professional Discoverability</Text>
              <Text style={styles.rowSub}>
                Account-level opt-in for appearing in the Discover directory on public cards
              </Text>
            </View>
            <Switch value={isDiscoverable} onValueChange={setIsDiscoverable} />
          </View>

          <View style={styles.row}>
            <View style={styles.rowText}>
              <Text style={styles.rowTitle}>Usage Analytics Consent</Text>
              <Text style={styles.rowSub}>
                Optional anonymized scan performance diagnostics
              </Text>
            </View>
            <Switch value={analyticsConsent} onValueChange={setAnalyticsConsent} />
          </View>

          <View style={styles.row}>
            <View style={styles.rowText}>
              <Text style={styles.rowTitle}>Product Updates</Text>
              <Text style={styles.rowSub}>Optional release notes & feature announcements</Text>
            </View>
            <Switch value={marketingOptIn} onValueChange={setMarketingOptIn} />
          </View>

          <Button
            title="Save Privacy Settings"
            onPress={handleSave}
            loading={updatePrivacy.isPending}
          />
        </Card>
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
  card: {
    gap: SPACING.md,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.md,
    paddingVertical: SPACING.xs,
  },
  rowText: {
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
  visibilitySection: {
    gap: SPACING.xs,
    paddingVertical: SPACING.xs,
  },
  pillRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginTop: 4,
  },
  pill: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.pill,
    paddingHorizontal: 12,
    paddingVertical: 6,
    backgroundColor: COLORS.surface,
  },
  pillActive: {
    backgroundColor: COLORS.navy900,
    borderColor: COLORS.navy900,
  },
  pillText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  pillTextActive: {
    color: COLORS.textInverse,
  },
  successText: {
    ...TYPOGRAPHY.caption,
    color: '#047857',
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.error,
  },
});
