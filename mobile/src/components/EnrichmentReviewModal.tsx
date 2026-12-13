import React, { useEffect, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Button, Card, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import type { ContactEnrichmentResult, EnrichmentSuggestionItem } from '@/src/types/api';

interface EnrichmentReviewModalProps {
  visible: boolean;
  result: ContactEnrichmentResult | null;
  onClose: () => void;
  onApplySelected: (selected: EnrichmentSuggestionItem[]) => void;
  isApplying?: boolean;
}

function formatFactValue(val: unknown): string {
  if (Array.isArray(val)) return val.join(', ');
  if (val === null || val === undefined) return '—';
  return String(val);
}

export function EnrichmentReviewModal({
  visible,
  result,
  onClose,
  onApplySelected,
  isApplying = false,
}: EnrichmentReviewModalProps) {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  useEffect(() => {
    if (!result) {
      setSelectedIds([]);
      return;
    }
    setSelectedIds(result.suggestions.map((s) => s.id));
  }, [result]);

  if (!result) return null;

  const toggleSuggestion = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const selectedItems = result.suggestions.filter((s) => selectedIds.includes(s.id));

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <View style={styles.header}>
            <View style={styles.titleRow}>
              <Ionicons name="sparkles" size={20} color={COLORS.blue600} />
              <Text style={styles.title}>AI Contact Enrichment Review</Text>
            </View>
            <Pressable onPress={onClose} hitSlop={8}>
              <Ionicons name="close" size={22} color={COLORS.textSecondary} />
            </Pressable>
          </View>

          <Text style={styles.subtitle}>
            Facts remain separate from AI suggestions. Nothing is modified or saved without your
            confirmation.
          </Text>

          <ScrollView style={styles.scrollArea} contentContainerStyle={styles.scrollContent}>
            <Text style={styles.sectionTitle}>Verified Input Facts ({result.facts.length})</Text>
            <Card style={styles.factsCard}>
              {result.facts.length === 0 ? (
                <Text style={styles.mutedText}>No contact details supplied yet.</Text>
              ) : (
                result.facts.map((fact) => (
                  <View key={fact.field} style={styles.factRow}>
                    <Text style={styles.factLabel}>{fact.label}</Text>
                    <Text style={styles.factValue}>{formatFactValue(fact.value)}</Text>
                  </View>
                ))
              )}
            </Card>

            <Text style={styles.sectionTitle}>
              AI-Generated Suggestions ({result.suggestions.length})
            </Text>
            {result.suggestions.length === 0 ? (
              <Card style={styles.emptySugCard}>
                <Text style={styles.mutedText}>
                  {result.warnings[0] ?? 'All verified fields are already structured cleanly.'}
                </Text>
              </Card>
            ) : (
              result.suggestions.map((sug) => {
                const checked = selectedIds.includes(sug.id);
                return (
                  <Pressable key={sug.id} onPress={() => toggleSuggestion(sug.id)}>
                    <Card
                      style={[
                        styles.sugCard,
                        checked ? styles.sugCardSelected : undefined,
                      ]}
                    >
                      <View style={styles.sugTop}>
                        <View style={styles.sugTitleWrap}>
                          <Ionicons
                            name={checked ? 'checkbox' : 'square-outline'}
                            size={18}
                            color={checked ? COLORS.blue600 : COLORS.textMuted}
                          />
                          <Text style={styles.sugLabel}>{sug.label}</Text>
                        </View>
                        <StatusBadge
                          label={`${sug.confidence.toUpperCase()} • CONFIRM`}
                          tone={sug.confidence === 'high' ? 'blue' : 'warning'}
                        />
                      </View>
                      {sug.current_value ? (
                        <Text style={styles.beforeText}>
                          Current: {formatFactValue(sug.current_value)}
                        </Text>
                      ) : null}
                      <Text style={styles.afterText}>
                        Suggested: {formatFactValue(sug.suggested_value)}
                      </Text>
                      <Text style={styles.rationaleText}>{sug.rationale}</Text>
                    </Card>
                  </Pressable>
                );
              })
            )}
          </ScrollView>

          <View style={styles.actions}>
            {result.suggestions.length > 0 ? (
              <Button
                title={`Confirm & Apply (${selectedItems.length})`}
                onPress={() => onApplySelected(selectedItems)}
                disabled={selectedItems.length === 0}
                loading={isApplying}
              />
            ) : null}
            <Button title="Close" onPress={onClose} variant="ghost" />
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(6, 14, 27, 0.65)',
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: COLORS.background,
    borderTopLeftRadius: RADII.lg,
    borderTopRightRadius: RADII.lg,
    padding: SPACING.lg,
    maxHeight: '88%',
    gap: SPACING.sm,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.xs,
  },
  title: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 17.5,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  scrollArea: {
    maxHeight: 370,
  },
  scrollContent: {
    gap: SPACING.sm,
    paddingBottom: SPACING.xs,
  },
  sectionTitle: {
    ...TYPOGRAPHY.caption,
    fontWeight: '700',
    color: COLORS.navy900,
    marginTop: 4,
  },
  factsCard: {
    gap: 6,
    backgroundColor: COLORS.surface,
  },
  factRow: {
    gap: 1,
  },
  factLabel: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.textMuted,
    textTransform: 'uppercase',
  },
  factValue: {
    fontSize: 13.5,
    color: COLORS.textPrimary,
  },
  emptySugCard: {
    backgroundColor: COLORS.surface,
  },
  mutedText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  sugCard: {
    gap: 4,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  sugCardSelected: {
    borderColor: COLORS.blue600,
    backgroundColor: COLORS.blueSoft,
  },
  sugTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.xs,
  },
  sugTitleWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    flex: 1,
  },
  sugLabel: {
    fontSize: 13.5,
    fontWeight: '700',
    color: COLORS.navy900,
    flexShrink: 1,
  },
  beforeText: {
    fontSize: 12,
    color: COLORS.textMuted,
  },
  afterText: {
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.blue600,
  },
  rationaleText: {
    fontSize: 11.5,
    color: COLORS.textSecondary,
  },
  actions: {
    gap: SPACING.xs,
    marginTop: SPACING.xs,
  },
});
