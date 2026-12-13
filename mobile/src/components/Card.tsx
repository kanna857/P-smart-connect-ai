import React from 'react';
import { StyleProp, StyleSheet, View, ViewStyle } from 'react-native';

import { COLORS, RADII, SHADOWS, SPACING } from '@/src/constants/theme';

interface CardProps {
  children: React.ReactNode;
  variant?: 'light' | 'navy';
  style?: StyleProp<ViewStyle>;
}

export function Card({ children, variant = 'light', style }: CardProps) {
  return (
    <View
      style={[
        styles.base,
        variant === 'navy' ? styles.navy : styles.light,
        style,
      ]}
    >
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  base: {
    borderRadius: RADII.lg,
    padding: SPACING.lg,
  },
  light: {
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    ...SHADOWS.card,
  },
  navy: {
    backgroundColor: COLORS.navy900,
    borderWidth: 1,
    borderColor: COLORS.navy700,
    ...SHADOWS.elevated,
  },
});
