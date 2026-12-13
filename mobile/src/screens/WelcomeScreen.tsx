import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge } from '@/src/components';
import { BRAND, COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';
import { useAppStore } from '@/src/store/useAppStore';
import { useAuthStore } from '@/src/store/useAuthStore';

const HIGHLIGHTS = [
  {
    icon: 'scan-outline' as const,
    title: 'AI Card Recognition',
    desc: 'Structured OCR and entity extraction with confidence scoring.',
  },
  {
    icon: 'shield-checkmark-outline' as const,
    title: 'Privacy & Consent First',
    desc: 'Row-level security on user-owned contacts. Zero unauthorized sync.',
  },
  {
    icon: 'sparkles-outline' as const,
    title: 'Intelligent Networking',
    desc: 'Clean digital contact vault with AI follow-up assistance.',
  },
];

export function WelcomeScreen() {
  const router = useRouter();
  const enterPreviewMode = useAppStore((s) => s.enterPreviewMode);
  const authUser = useAuthStore((s) => s.user);

  const handleExploreDashboard = () => {
    enterPreviewMode('Guest Preview');
    router.replace(ROUTES.TABS_HOME);
  };

  return (
    <ScreenContainer darkBackground contentContainerStyle={styles.container}>
      <View style={styles.heroHeader}>
        <View style={styles.brandRow}>
          <View style={styles.logoMark}>
            <Ionicons name="layers-outline" size={26} color={COLORS.cyan400} />
          </View>
          <StatusBadge label={BRAND.phaseLabel} tone="navy" />
        </View>

        <Text style={styles.brandName}>{BRAND.name}</Text>
        <Text style={styles.tagline}>{BRAND.tagline}</Text>
        <Text style={styles.subtitle}>
          Turn physical business cards into verified, structured relationships with an
          AI-first contact platform built for modern professionals.
        </Text>
      </View>

      <Card variant="light" style={styles.highlightsCard}>
        {HIGHLIGHTS.map((item, idx) => (
          <View
            key={item.title}
            style={[styles.highlightRow, idx < HIGHLIGHTS.length - 1 && styles.rowDivider]}
          >
            <View style={styles.iconBox}>
              <Ionicons name={item.icon} size={20} color={COLORS.blue600} />
            </View>
            <View style={styles.highlightText}>
              <Text style={styles.highlightTitle}>{item.title}</Text>
              <Text style={styles.highlightDesc}>{item.desc}</Text>
            </View>
          </View>
        ))}
      </Card>

      <View style={styles.actions}>
        {authUser ? (
          <Button
            title={`Continue as ${authUser.email ?? 'Member'}`}
            onPress={() => router.replace(ROUTES.TABS_HOME)}
            variant="primary"
            icon={<Ionicons name="arrow-forward" size={18} color={COLORS.textInverse} />}
          />
        ) : (
          <Button
            title="Explore App Foundation"
            onPress={handleExploreDashboard}
            variant="primary"
            icon={<Ionicons name="arrow-forward" size={18} color={COLORS.textInverse} />}
          />
        )}
        <View style={styles.authRow}>
          <Button
            title="Sign In"
            onPress={() => router.push(ROUTES.LOGIN)}
            variant="outline"
            style={styles.halfBtn}
          />
          <Button
            title="Create Account"
            onPress={() => router.push(ROUTES.REGISTER)}
            variant="navy"
            style={[styles.halfBtn, styles.navyBorder]}
          />
        </View>
      </View>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  container: {
    flexGrow: 1,
    justifyContent: 'space-between',
    gap: SPACING.xl,
  },
  heroHeader: {
    gap: SPACING.md,
    paddingTop: SPACING.sm,
  },
  brandRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  logoMark: {
    width: 48,
    height: 48,
    borderRadius: RADII.md,
    backgroundColor: COLORS.navy800,
    borderWidth: 1,
    borderColor: COLORS.navy700,
    alignItems: 'center',
    justifyContent: 'center',
  },
  brandName: {
    ...TYPOGRAPHY.hero,
    color: COLORS.textInverse,
    marginTop: SPACING.xs,
  },
  tagline: {
    fontSize: 18,
    fontWeight: '700',
    color: COLORS.cyan400,
  },
  subtitle: {
    ...TYPOGRAPHY.body,
    color: COLORS.textInverseMuted,
  },
  highlightsCard: {
    gap: SPACING.md,
  },
  highlightRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: SPACING.md,
    paddingBottom: SPACING.md,
  },
  rowDivider: {
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
  },
  iconBox: {
    width: 40,
    height: 40,
    borderRadius: RADII.md,
    backgroundColor: COLORS.blueSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  highlightText: {
    flex: 1,
    gap: 2,
  },
  highlightTitle: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 15,
    color: COLORS.textPrimary,
  },
  highlightDesc: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
    lineHeight: 18,
  },
  actions: {
    gap: SPACING.md,
  },
  authRow: {
    flexDirection: 'row',
    gap: SPACING.md,
  },
  halfBtn: {
    flex: 1,
  },
  navyBorder: {
    borderWidth: 1,
    borderColor: COLORS.navy700,
  },
});
