import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { COLORS, RADII, SPACING } from '@/src/constants/theme';

type BadgeTone = 'blue' | 'success' | 'warning' | 'error' | 'navy';

interface StatusBadgeProps {
  label: string;
  tone?: BadgeTone;
}

const TONE_MAP: Record<BadgeTone, { bg: string; text: string }> = {
  blue: { bg: COLORS.blueSoft, text: COLORS.blue600 },
  success: { bg: COLORS.successSoft, text: '#047857' },
  warning: { bg: COLORS.warningSoft, text: '#B45309' },
  error: { bg: COLORS.errorSoft, text: '#B91C1C' },
  navy: { bg: COLORS.navy800, text: COLORS.cyan400 },
};

export function StatusBadge({ label, tone = 'blue' }: StatusBadgeProps) {
  const palette = TONE_MAP[tone];
  return (
    <View style={[styles.badge, { backgroundColor: palette.bg }]}>
      <View style={[styles.dot, { backgroundColor: palette.text }]} />
      <Text style={[styles.text, { color: palette.text }]}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: 6,
    paddingHorizontal: SPACING.md,
    paddingVertical: 5,
    borderRadius: RADII.pill,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  text: {
    fontSize: 12,
    fontWeight: '700',
  },
});
