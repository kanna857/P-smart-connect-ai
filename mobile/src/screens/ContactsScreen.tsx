import React, { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import { Card, EmptyStateView, ScreenContainer, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';

export function ContactsScreen() {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState('');

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.title}>Contacts</Text>
          <Text style={styles.subtitle}>RLS-protected private contact vault</Text>
        </View>
        <StatusBadge label="Consent First" tone="success" />
      </View>

      <View style={styles.searchBar}>
        <Ionicons name="search-outline" size={18} color={COLORS.textMuted} />
        <TextInput
          value={searchQuery}
          onChangeText={setSearchQuery}
          placeholder="Search saved contacts (Phase 2)"
          placeholderTextColor={COLORS.textMuted}
          style={styles.searchInput}
        />
      </View>

      <EmptyStateView
        icon="people-outline"
        title={searchQuery ? `No matches for "${searchQuery}"` : 'Your Contact Vault is Empty'}
        description="SmartConnect AI never imports device contacts without explicit consent. Scanned business cards confirmed by you will appear here in Phase 2."
        actionLabel="Go to AI Scanner"
        onAction={() => router.push(ROUTES.TABS_SCANNER)}
      />

      <Card style={styles.privacyNote}>
        <View style={styles.privacyHeader}>
          <Ionicons name="lock-closed-outline" size={18} color={COLORS.blue600} />
          <Text style={styles.privacyTitle}>Database Privacy Guarantee</Text>
        </View>
        <Text style={styles.privacyBody}>
          Contacts are scoped per authenticated user via PostgreSQL Row Level Security
          (`saved_contacts.user_id = auth.uid()`).
        </Text>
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
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  searchBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 10,
  },
  searchInput: {
    flex: 1,
    fontSize: 15,
    color: COLORS.textPrimary,
  },
  privacyNote: {
    gap: SPACING.xs,
    backgroundColor: COLORS.blueSoft,
    borderColor: COLORS.blueBorder,
  },
  privacyHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.xs,
  },
  privacyTitle: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 14,
    color: COLORS.navy900,
  },
  privacyBody: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
    lineHeight: 19,
  },
});
