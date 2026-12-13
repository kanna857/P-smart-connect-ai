import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter, type Href } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { useBusinessProfiles, usePersonalProfile } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { authService } from '@/src/services/authService';
import { useAppStore } from '@/src/store/useAppStore';
import { useAuthStore } from '@/src/store/useAuthStore';

export function ProfileScreen() {
  const router = useRouter();
  const previewName = useAppStore((s) => s.previewDisplayName);
  const exitPreviewMode = useAppStore((s) => s.exitPreviewMode);
  const authUser = useAuthStore((s) => s.user);
  const { data: personalProfile } = usePersonalProfile();
  const { data: businessProfiles } = useBusinessProfiles();

  const displayName =
    personalProfile?.full_name ||
    (authUser?.user_metadata?.full_name as string | undefined) ||
    authUser?.email ||
    previewName;

  const handleSignOut = async () => {
    if (authUser) {
      await authService.logout();
    }
    exitPreviewMode();
    router.replace(ROUTES.WELCOME);
  };

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <Text style={styles.title}>Profile</Text>
        <StatusBadge
          label={authUser ? 'Authenticated Session' : 'Guest Preview'}
          tone={authUser ? 'success' : 'blue'}
        />
      </View>

      <Card variant="navy" style={styles.businessCard}>
        <View style={styles.avatarRow}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>
              {displayName.slice(0, 2).toUpperCase()}
            </Text>
          </View>
          <View style={styles.identity}>
            <Text style={styles.cardName}>{displayName}</Text>
            <Text style={styles.cardRole}>
              {authUser?.email ?? 'Sign in to sync Supabase profile & cards'}
            </Text>
          </View>
        </View>
        <Text style={styles.cardHint}>
          {authUser
            ? `${businessProfiles?.length ?? 0} digital business card(s) • Onboarding ${
                personalProfile?.onboarding_completed ? 'complete' : 'in progress'
              }`
            : 'Use Supabase Auth to persist personal profiles, digital business cards, public URLs, and VCF exports.'}
        </Text>
      </Card>

      <Card style={styles.menuCard}>
        <Button
          title="Personal Details"
          onPress={() => router.push(ROUTES.PERSONAL_PROFILE)}
          variant="outline"
          icon={<Ionicons name="person-outline" size={18} color={COLORS.navy900} />}
        />
        <Button
          title="Digital Business Cards & VCF"
          onPress={() => router.push(ROUTES.BUSINESS_PROFILES)}
          variant="primary"
          icon={<Ionicons name="card-outline" size={18} color={COLORS.textInverse} />}
        />
        <Button
          title="My Network & Requests"
          onPress={() => router.push(ROUTES.MY_CONNECTIONS as unknown as Href)}
          variant="outline"
          icon={<Ionicons name="git-network-outline" size={18} color={COLORS.navy900} />}
        />
        <Button
          title="Privacy & Consent Settings"
          onPress={() => router.push(ROUTES.PRIVACY_SETTINGS)}
          variant="outline"
          icon={<Ionicons name="shield-checkmark-outline" size={18} color={COLORS.navy900} />}
        />
        <Button
          title="Onboarding Wizard"
          onPress={() => router.push(ROUTES.ONBOARDING)}
          variant="outline"
          icon={<Ionicons name="sparkles-outline" size={18} color={COLORS.navy900} />}
        />
        <Button
          title="Application Settings"
          onPress={() => router.push(ROUTES.SETTINGS)}
          variant="outline"
          icon={<Ionicons name="settings-outline" size={18} color={COLORS.navy900} />}
        />
        <Button
          title={authUser ? 'Sign Out' : 'Return to Welcome Screen'}
          onPress={handleSignOut}
          variant="ghost"
        />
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
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  businessCard: {
    gap: SPACING.md,
  },
  avatarRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  avatar: {
    width: 54,
    height: 54,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.blue600,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarText: {
    fontSize: 18,
    fontWeight: '800',
    color: COLORS.textInverse,
  },
  identity: {
    flex: 1,
    gap: 2,
  },
  cardName: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 18,
    color: COLORS.textInverse,
  },
  cardRole: {
    ...TYPOGRAPHY.caption,
    color: COLORS.cyan400,
  },
  cardHint: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textInverseMuted,
    lineHeight: 19,
  },
  menuCard: {
    gap: SPACING.sm,
  },
});
