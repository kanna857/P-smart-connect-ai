import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Button } from '@/src/components/Button';
import { Card } from '@/src/components/Card';
import { COLORS, SPACING, TYPOGRAPHY } from '@/src/constants/theme';

export function LoadingView({ message = 'Loading...' }: { message?: string }) {
  return (
    <Card style={styles.centerCard}>
      <ActivityIndicator size="large" color={COLORS.blue600} />
      <Text style={styles.caption}>{message}</Text>
    </Card>
  );
}

export function ErrorView({
  title = 'Unable to connect',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card style={styles.centerCard}>
      <View style={[styles.iconCircle, { backgroundColor: COLORS.errorSoft }]}>
        <Ionicons name="alert-circle-outline" size={26} color={COLORS.error} />
      </View>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.message}>{message}</Text>
      {onRetry ? <Button title="Retry" onPress={onRetry} variant="outline" /> : null}
    </Card>
  );
}

export function EmptyStateView({
  icon,
  title,
  description,
  actionLabel,
  onAction,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <Card style={styles.centerCard}>
      <View style={[styles.iconCircle, { backgroundColor: COLORS.blueSoft }]}>
        <Ionicons name={icon} size={28} color={COLORS.blue600} />
      </View>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.message}>{description}</Text>
      {actionLabel && onAction ? (
        <Button title={actionLabel} onPress={onAction} variant="primary" />
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  centerCard: {
    alignItems: 'center',
    paddingVertical: SPACING.xxl,
    gap: SPACING.md,
  },
  iconCircle: {
    width: 56,
    height: 56,
    borderRadius: 28,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.textPrimary,
    textAlign: 'center',
  },
  message: {
    ...TYPOGRAPHY.body,
    color: COLORS.textSecondary,
    textAlign: 'center',
  },
  caption: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
});
