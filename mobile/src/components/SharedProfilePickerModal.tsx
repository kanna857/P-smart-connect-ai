import React, { useEffect, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Button, Card, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import type { BusinessProfile } from '@/src/types/api';

interface SharedProfilePickerModalProps {
  visible: boolean;
  title: string;
  subtitle?: string;
  profiles: BusinessProfile[];
  initialProfileId?: string | null;
  confirmLabel?: string;
  allowNone?: boolean;
  loading?: boolean;
  onConfirm: (selectedProfileId: string | null) => void;
  onCancel: () => void;
  onManageProfiles?: () => void;
}

export function SharedProfilePickerModal({
  visible,
  title,
  subtitle,
  profiles,
  initialProfileId = null,
  confirmLabel = 'Confirm Selection',
  allowNone = true,
  loading = false,
  onConfirm,
  onCancel,
  onManageProfiles,
}: SharedProfilePickerModalProps) {
  const [selectedId, setSelectedId] = useState<string | null>(initialProfileId ?? null);

  useEffect(() => {
    if (visible) {
      setSelectedId(initialProfileId ?? null);
    }
  }, [visible, initialProfileId]);

  const isShareable = (bp: BusinessProfile) =>
    bp.visibility_scope === 'public' ||
    bp.visibility_scope === 'connections_only' ||
    bp.is_public;

  const sortedProfiles = [...profiles].sort((a, b) => {
    const aOk = isShareable(a) ? 0 : 1;
    const bOk = isShareable(b) ? 0 : 1;
    if (aOk !== bOk) return aOk - bOk;
    return Number(b.is_default) - Number(a.is_default);
  });

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onCancel}>
      <View style={styles.backdrop}>
        <Card style={styles.sheet}>
          <View style={styles.header}>
            <Text style={styles.title}>{title}</Text>
            <Pressable
              onPress={onCancel}
              accessibilityRole="button"
              accessibilityLabel="Close profile picker"
            >
              <Ionicons name="close" size={22} color={COLORS.navy900} />
            </Pressable>
          </View>

          {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}

          <ScrollView style={styles.list} contentContainerStyle={styles.listContent}>
            {allowNone ? (
              <Pressable
                onPress={() => setSelectedId(null)}
                style={[styles.optionCard, selectedId === null && styles.optionCardSelected]}
                accessibilityRole="radio"
                accessibilityState={{ selected: selectedId === null }}
              >
                <View style={styles.optionRow}>
                  <Ionicons
                    name={selectedId === null ? 'radio-button-on' : 'radio-button-off'}
                    size={20}
                    color={selectedId === null ? COLORS.blue600 : COLORS.textMuted}
                  />
                  <View style={styles.optionTextWrap}>
                    <Text style={styles.optionTitle}>Do not share a business card yet</Text>
                    <Text style={styles.optionSub}>
                      Share only basic profile name & headline; you can share a card later.
                    </Text>
                  </View>
                </View>
              </Pressable>
            ) : null}

            {sortedProfiles.map((bp) => {
              const eligible = isShareable(bp);
              const active = selectedId === bp.id;
              const scopeLabel =
                bp.visibility_scope === 'public' || bp.is_public
                  ? 'Public'
                  : bp.visibility_scope === 'connections_only'
                    ? 'Connections Only'
                    : 'Private (Not Shareable)';
              const scopeTone =
                bp.visibility_scope === 'public' || bp.is_public
                  ? 'success'
                  : bp.visibility_scope === 'connections_only'
                    ? 'blue'
                    : 'warning';

              return (
                <Pressable
                  key={bp.id}
                  onPress={() => {
                    if (eligible) setSelectedId(bp.id);
                  }}
                  disabled={!eligible}
                  style={[
                    styles.optionCard,
                    active && styles.optionCardSelected,
                    !eligible && styles.optionCardDisabled,
                  ]}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: active, disabled: !eligible }}
                >
                  <View style={styles.optionRow}>
                    <Ionicons
                      name={active ? 'radio-button-on' : 'radio-button-off'}
                      size={20}
                      color={
                        !eligible
                          ? COLORS.borderStrong
                          : active
                            ? COLORS.blue600
                            : COLORS.textMuted
                      }
                    />
                    <View style={styles.optionTextWrap}>
                      <View style={styles.optionTitleRow}>
                        <Text style={styles.optionTitle} numberOfLines={1}>
                          {bp.profile_label || bp.display_name}
                        </Text>
                        <StatusBadge label={scopeLabel} tone={scopeTone} />
                      </View>
                      <Text style={styles.optionSub} numberOfLines={1}>
                        {[bp.display_name, bp.job_title, bp.company_name]
                          .filter(Boolean)
                          .join(' • ')}
                      </Text>
                      {!eligible ? (
                        <Text style={styles.ineligibleHint}>
                          Switch card visibility to Public or Connections Only in Business Cards
                          to share it.
                        </Text>
                      ) : null}
                    </View>
                  </View>
                </Pressable>
              );
            })}

            {profiles.length === 0 ? (
              <Text style={styles.emptyText}>
                You have not created a business card yet. Create one in Business Cards with
                Public or Connections Only visibility to share it.
              </Text>
            ) : null}
          </ScrollView>

          <View style={styles.footer}>
            {onManageProfiles ? (
              <Button
                title="Manage My Cards"
                variant="ghost"
                onPress={onManageProfiles}
              />
            ) : null}
            <View style={styles.actionRow}>
              <Button
                title="Cancel"
                variant="outline"
                onPress={onCancel}
                style={styles.flexBtn}
              />
              <Button
                title={confirmLabel}
                onPress={() => onConfirm(selectedId)}
                loading={loading}
                style={styles.flexBtn}
              />
            </View>
          </View>
        </Card>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(6, 14, 27, 0.55)',
    justifyContent: 'flex-end',
  },
  sheet: {
    borderBottomLeftRadius: 0,
    borderBottomRightRadius: 0,
    borderTopLeftRadius: RADII.xl,
    borderTopRightRadius: RADII.xl,
    maxHeight: '82%',
    gap: SPACING.md,
    paddingBottom: SPACING.xl,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  title: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  list: {
    maxHeight: 340,
  },
  listContent: {
    gap: SPACING.sm,
  },
  optionCard: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    padding: SPACING.md,
    backgroundColor: COLORS.surface,
  },
  optionCardSelected: {
    borderColor: COLORS.blue600,
    backgroundColor: COLORS.blueSoft,
  },
  optionCardDisabled: {
    opacity: 0.6,
    backgroundColor: COLORS.surfaceAlt,
  },
  optionRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: SPACING.sm,
  },
  optionTextWrap: {
    flex: 1,
    gap: 4,
  },
  optionTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.xs,
    flexWrap: 'wrap',
  },
  optionTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  optionSub: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  ineligibleHint: {
    fontSize: 11,
    color: '#B45309',
  },
  emptyText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
    paddingVertical: SPACING.md,
  },
  footer: {
    gap: SPACING.xs,
  },
  actionRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  flexBtn: {
    flex: 1,
  },
});
