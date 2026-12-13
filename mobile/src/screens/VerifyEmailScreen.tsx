import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge, TextField } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';
import { authService } from '@/src/services/authService';

export function VerifyEmailScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ email?: string }>();
  const [email, setEmail] = useState(params.email ?? '');
  const [sending, setSending] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleResend = async () => {
    if (!email.trim()) {
      setErrorMessage('Enter the email address used during registration.');
      return;
    }
    setSending(true);
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      await authService.resendVerification(email);
      setStatusMessage('Verification link requested. Please check your inbox.');
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Unable to resend verification email.'
      );
    } finally {
      setSending(false);
    }
  };

  return (
    <ScreenContainer>
      <View style={styles.header}>
        <Button
          title="Back"
          onPress={() => router.back()}
          variant="ghost"
          icon={<Ionicons name="arrow-back" size={18} color={COLORS.blue600} />}
          style={styles.backBtn}
        />
        <StatusBadge label="Email Verification" tone="blue" />
      </View>

      <Card variant="navy" style={styles.heroCard}>
        <View style={styles.iconCircle}>
          <Ionicons name="mail-open-outline" size={28} color={COLORS.cyan400} />
        </View>
        <Text style={styles.heroTitle}>Check your inbox</Text>
        <Text style={styles.heroBody}>
          Open the verification link sent by Supabase Auth to activate your SmartConnect AI
          account, then return here to sign in.
        </Text>
      </Card>

      {statusMessage ? (
        <Card style={styles.successCard}>
          <Text style={styles.successText}>{statusMessage}</Text>
        </Card>
      ) : null}

      {errorMessage ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorText}>{errorMessage}</Text>
        </Card>
      ) : null}

      <Card style={styles.formCard}>
        <TextField
          label="Email Address"
          value={email}
          onChangeText={setEmail}
          placeholder="alex@company.com"
          keyboardType="email-address"
          autoCapitalize="none"
        />
        <Button
          title="Resend Verification Email"
          onPress={handleResend}
          loading={sending}
          variant="outline"
        />
        <Button
          title="I Verified My Email — Sign In"
          onPress={() => router.replace(ROUTES.LOGIN)}
          variant="primary"
        />
      </Card>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  backBtn: {
    paddingHorizontal: 0,
    minHeight: 36,
  },
  heroCard: {
    alignItems: 'center',
    gap: SPACING.md,
  },
  iconCircle: {
    width: 56,
    height: 56,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.navy800,
    alignItems: 'center',
    justifyContent: 'center',
  },
  heroTitle: {
    ...TYPOGRAPHY.title,
    color: COLORS.textInverse,
  },
  heroBody: {
    ...TYPOGRAPHY.body,
    color: COLORS.textInverseMuted,
    textAlign: 'center',
  },
  successCard: {
    backgroundColor: COLORS.successSoft,
    borderColor: '#A7F3D0',
  },
  successText: {
    ...TYPOGRAPHY.caption,
    color: '#065F46',
  },
  errorCard: {
    backgroundColor: COLORS.errorSoft,
    borderColor: '#FECACA',
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: '#B91C1C',
  },
  formCard: {
    gap: SPACING.md,
  },
});
