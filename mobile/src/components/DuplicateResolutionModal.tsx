import React, { useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Button, Card, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import type { DuplicateMatchItem } from '@/src/types/api';

interface DuplicateResolutionModalProps {
  visible: boolean;
  matches: DuplicateMatchItem[];
  onCancel: () => void;
  onSaveAsNew: () => void;
  onUpdateExisting: (targetContactId: string) => void;
  onMergeExisting: (targetContactId: string, mergeFields: string[]) => void;
  isSubmitting?: boolean;
}

const MERGEABLE_FIELD_LABELS: Array<{ key: string; label: string }> = [
  { key: 'phones', label: 'Phone Numbers' },
  { key: 'emails', label: 'Email Addresses' },
  { key: 'websites', label: 'Websites' },
  { key: 'job_title', label: 'Designation' },
  { key: 'company_name', label: 'Company' },
  { key: 'category', label: 'Category' },
  { key: 'address', label: 'Address' },
  { key: 'linkedin_url', label: 'LinkedIn' },
  { key: 'notes', label: 'Append Notes' },
  { key: 'tags', label: 'Tags' },
];

export function DuplicateResolutionModal({
  visible,
  matches,
  onCancel,
  onSaveAsNew,
  onUpdateExisting,
  onMergeExisting,
  isSubmitting = false,
}: DuplicateResolutionModalProps) {
  const [selectedId, setSelectedId] = useState<string | null>(matches[0]?.contact.id ?? null);
  const [selectedMergeFields, setSelectedMergeFields] = useState<string[]>([
    'phones',
    'emails',
    'websites',
    'notes',
    'tags',
  ]);

  const activeTargetId = selectedId ?? matches[0]?.contact.id ?? '';

  const toggleMergeField = (fieldKey: string) => {
    setSelectedMergeFields((prev) =>
      prev.includes(fieldKey) ? prev.filter((k) => k !== fieldKey) : [...prev, fieldKey]
    );
  };

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onCancel}>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <View style={styles.header}>
            <View style={styles.titleRow}>
              <Ionicons name="git-compare-outline" size={22} color={COLORS.warning} />
              <Text style={styles.title}>Possible Duplicate Found</Text>
            </View>
            <Pressable onPress={onCancel} hitSlop={8}>
              <Ionicons name="close" size={22} color={COLORS.textSecondary} />
            </Pressable>
          </View>

          <Text style={styles.subtitle}>
            SmartConnect never merges or overwrites contacts silently. Choose how to handle these
            matching contact(s):
          </Text>

          <ScrollView style={styles.scrollArea} contentContainerStyle={styles.scrollContent}>
            {matches.map((match) => {
              const isSelected = activeTargetId === match.contact.id;
              return (
                <Pressable
                  key={match.contact.id}
                  onPress={() => setSelectedId(match.contact.id)}
                >
                  <Card
                    style={[
                      styles.matchCard,
                      isSelected ? styles.matchCardSelected : undefined,
                    ]}
                  >
                    <View style={styles.matchTop}>
                      <Text style={styles.matchName}>{match.contact.full_name}</Text>
                      <StatusBadge
                        label={`Match: ${match.match_reasons.join(', ')}`}
                        tone="warning"
                      />
                    </View>
                    {match.match_details && match.match_details.length > 0 ? (
                      <Text style={{ fontSize: 12, fontWeight: '600', color: COLORS.warning }}>
                        {match.match_details.join(' • ')}
                      </Text>
                    ) : null}
                    {match.contact.job_title || match.contact.company_name ? (
                      <Text style={styles.matchMeta}>
                        {[match.contact.job_title, match.contact.company_name, match.contact.category]
                          .filter(Boolean)
                          .join(' • ')}
                      </Text>
                    ) : null}
                    {match.contact.emails.length > 0 ? (
                      <Text style={styles.matchMeta}>
                        Emails: {match.contact.emails.join(', ')}
                      </Text>
                    ) : null}
                    {match.contact.phones.length > 0 ? (
                      <Text style={styles.matchMeta}>
                        Phones: {match.contact.phones.join(', ')}
                      </Text>
                    ) : null}
                  </Card>
                </Pressable>
              );
            })}

            <Text style={styles.sectionLabel}>Fields to combine when merging:</Text>
            <View style={styles.chipWrap}>
              {MERGEABLE_FIELD_LABELS.map((item) => {
                const active = selectedMergeFields.includes(item.key);
                return (
                  <Pressable
                    key={item.key}
                    onPress={() => toggleMergeField(item.key)}
                    style={[styles.chip, active ? styles.chipActive : undefined]}
                  >
                    <Text style={[styles.chipText, active ? styles.chipTextActive : undefined]}>
                      {active ? '✓ ' : ''}
                      {item.label}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
          </ScrollView>

          <View style={styles.actions}>
            <Button
              title="Merge Selected Fields"
              onPress={() => onMergeExisting(activeTargetId, selectedMergeFields)}
              disabled={!activeTargetId || selectedMergeFields.length === 0}
              loading={isSubmitting}
            />
            <Button
              title="Update Existing Contact"
              onPress={() => onUpdateExisting(activeTargetId)}
              variant="outline"
              disabled={!activeTargetId}
              loading={isSubmitting}
            />
            <Button
              title="Save as New Contact"
              onPress={onSaveAsNew}
              variant="outline"
              loading={isSubmitting}
            />
            <Button title="Cancel" onPress={onCancel} variant="ghost" />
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
    color: COLORS.navy900,
    fontSize: 18,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  scrollArea: {
    maxHeight: 280,
  },
  scrollContent: {
    gap: SPACING.sm,
    paddingVertical: SPACING.xs,
  },
  matchCard: {
    gap: 4,
    padding: SPACING.md,
  },
  matchCardSelected: {
    borderColor: COLORS.blue600,
    borderWidth: 2,
    backgroundColor: COLORS.blueSoft,
  },
  matchTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.xs,
  },
  matchName: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
    flex: 1,
  },
  matchMeta: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  sectionLabel: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy900,
    marginTop: SPACING.xs,
  },
  chipWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
  },
  chip: {
    paddingHorizontal: SPACING.md,
    paddingVertical: 6,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.surfaceAlt,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  chipActive: {
    backgroundColor: COLORS.navy900,
    borderColor: COLORS.navy900,
  },
  chipText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  chipTextActive: {
    color: COLORS.textInverse,
  },
  actions: {
    gap: SPACING.xs,
    marginTop: SPACING.xs,
  },
});
