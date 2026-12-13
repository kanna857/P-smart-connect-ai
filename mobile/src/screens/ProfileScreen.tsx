import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';
import { useAppStore } from '@/src/store/useAppStore';

export function ProfileScreen() {
  const router = useRouter();
  const displayName = useAppStore((s) => s.previewDisplayName);
  const exitPreviewMode = useAppStore((s) => s.exitPreviewMode);

  const handleReturnToWelcome = () => {
    exitPreviewMode();
    router.replace(ROUTES.WELCOME);
  };

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <Text style={styles.title}>Profile</Text>
        <StatusBadge label="Preview Identity" tone="blue" />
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
            <Text style={styles.cardRole}>Digital Business Profile (Placeholder)</Text>
          </View>
        </View>
        <Text style={styles.cardHint}>
          Your shareable business card profile (`business_profiles`) will be editable here
          once authentication is enabled in Phase 2.
        </Text>
      </Card>

      <Card style={styles.menuCard}>
        <View style={styles.infoRow}>
          <Ionicons name="shield-outline" size={20} color={COLORS.blue600} />
          <View style={styles.infoText}>
            <Text style={styles.infoTitle}>Device Contacts Sync</Text>
            <Text style={styles.infoSub}>Disabled • Explicit user consent required</Text>
          </View>
        </View>
        <Button
          title="Open Application Settings"
          onPress={() => router.push(ROUTES.SETTINGS)}
          variant="outline"
          icon={<Ionicons name="settings-outline" size={18} color={COLORS.navy900} />}
        />
        <Button
          title="Return to Welcome Screen"
          onPress={handleReturnToWelcome}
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
    gap: SPACING.md,
  },
  infoRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
    paddingBottom: SPACING.sm,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
  },
  infoText: {
    flex: 1,
  },
  infoTitle: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 15,
    color: COLORS.textPrimary,
  },
  infoSub: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
});
