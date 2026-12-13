import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useRouter } from 'expo-router';

import { Button, ScreenContainer } from '@/src/components';
import { COLORS, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';

export default function NotFoundScreen() {
  const router = useRouter();

  return (
    <ScreenContainer scrollable={false} contentContainerStyle={styles.center}>
      <View style={styles.box}>
        <Text style={styles.title}>Screen Not Found</Text>
        <Text style={styles.subtitle}>
          The requested route does not exist in SmartConnect AI.
        </Text>
        <Button title="Go to Welcome" onPress={() => router.replace(ROUTES.WELCOME)} />
      </View>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  center: {
    justifyContent: 'center',
    alignItems: 'center',
  },
  box: {
    width: '100%',
    gap: SPACING.md,
    alignItems: 'center',
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.body,
    color: COLORS.textSecondary,
    textAlign: 'center',
  },
});
