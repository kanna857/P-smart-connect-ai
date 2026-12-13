import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Card, ScreenContainer, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';

const PROMPT_TEMPLATES = [
  {
    id: 'followup',
    label: 'Draft follow-up email',
    preview:
      'In Phase 3, SmartConnect AI will draft personalized follow-up messages based on the event and role captured on a business card.',
  },
  {
    id: 'enrich',
    label: 'Summarize company context',
    preview:
      'Generate structured meeting prep notes from verified card metadata before your next call.',
  },
  {
    id: 'dedupe',
    label: 'Detect duplicate contacts',
    preview:
      'Compare newly scanned cards against your existing vault to prevent duplicate entries.',
  },
];

export function AssistantScreen() {
  const [selectedId, setSelectedId] = useState(PROMPT_TEMPLATES[0].id);
  const selected = PROMPT_TEMPLATES.find((p) => p.id === selectedId) ?? PROMPT_TEMPLATES[0];

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.title}>AI Assistant</Text>
          <Text style={styles.subtitle}>Intelligent networking workflows</Text>
        </View>
        <StatusBadge label="Phase 3 Placeholder" tone="navy" />
      </View>

      <Card variant="navy" style={styles.banner}>
        <View style={styles.bannerHeader}>
          <Ionicons name="sparkles" size={22} color={COLORS.cyan400} />
          <Text style={styles.bannerTitle}>Provider-Independent AI Core</Text>
        </View>
        <Text style={styles.bannerBody}>
          No paid LLM providers are active in Phase 1. Select a workflow below to inspect
          planned assistant capabilities.
        </Text>
      </Card>

      <View style={styles.chipGroup}>
        {PROMPT_TEMPLATES.map((item) => {
          const active = item.id === selectedId;
          return (
            <Pressable
              key={item.id}
              onPress={() => setSelectedId(item.id)}
              style={[styles.chip, active && styles.chipActive]}
            >
              <Text style={[styles.chipText, active && styles.chipTextActive]}>
                {item.label}
              </Text>
            </Pressable>
          );
        })}
      </View>

      <Card style={styles.previewCard}>
        <Text style={styles.previewTitle}>{selected.label}</Text>
        <Text style={styles.previewBody}>{selected.preview}</Text>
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
  banner: {
    gap: SPACING.sm,
  },
  bannerHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  bannerTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.textInverse,
  },
  bannerBody: {
    ...TYPOGRAPHY.body,
    color: COLORS.textInverseMuted,
  },
  chipGroup: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  chip: {
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  chipActive: {
    backgroundColor: COLORS.blue600,
    borderColor: COLORS.blue600,
  },
  chipText: {
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.textPrimary,
  },
  chipTextActive: {
    color: COLORS.textInverse,
  },
  previewCard: {
    gap: SPACING.sm,
  },
  previewTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  previewBody: {
    ...TYPOGRAPHY.body,
    color: COLORS.textSecondary,
  },
});
