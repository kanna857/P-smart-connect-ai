import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Controller, useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge, TextField } from '@/src/components';
import { COLORS, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';
import { authService } from '@/src/services/authService';

const emailSchema = z.object({
  email: z.string().email('Enter a valid email address'),
});

const resetSchema = z
  .object({
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters')
      .regex(/[A-Za-z]/, 'Include at least one letter')
      .regex(/\d/, 'Include at least one number'),
    confirmPassword: z.string().min(8, 'Confirm your new password'),
  })
  .refine((d) => d.password === d.confirmPassword, {
    path: ['confirmPassword'],
    message: 'Passwords do not match',
  });

export function ForgotPasswordScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ mode?: string }>();
  const isResetMode = params.mode === 'reset';

  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const requestForm = useForm<z.infer<typeof emailSchema>>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: '' },
  });

  const resetForm = useForm<z.infer<typeof resetSchema>>({
    resolver: zodResolver(resetSchema),
    defaultValues: { password: '', confirmPassword: '' },
  });

  const handleRequestReset = async (values: z.infer<typeof emailSchema>) => {
    setError(null);
    setMessage(null);
    try {
      await authService.sendPasswordReset(values.email);
      setMessage('If an account exists for that email, a password reset link has been sent.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to request password reset.');
    }
  };

  const handleUpdatePassword = async (values: z.infer<typeof resetSchema>) => {
    setError(null);
    setMessage(null);
    try {
      await authService.updatePassword(values.password);
      setMessage('Password updated successfully.');
      setTimeout(() => router.replace(ROUTES.LOGIN), 800);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update password.');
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
        <StatusBadge label="Password Recovery" tone="blue" />
      </View>

      <View style={styles.titleBlock}>
        <Text style={styles.title}>
          {isResetMode ? 'Set a new password' : 'Reset your password'}
        </Text>
        <Text style={styles.subtitle}>
          {isResetMode
            ? 'Enter a new strong password for your authenticated recovery session.'
            : 'Enter your registered email and Supabase Auth will send a recovery link.'}
        </Text>
      </View>

      {message ? (
        <Card style={styles.successCard}>
          <Text style={styles.successText}>{message}</Text>
        </Card>
      ) : null}

      {error ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorText}>{error}</Text>
        </Card>
      ) : null}

      <Card style={styles.formCard}>
        {isResetMode ? (
          <>
            <Controller
              control={resetForm.control}
              name="password"
              render={({ field: { onChange, onBlur, value } }) => (
                <TextField
                  label="New Password"
                  secureTextEntry
                  placeholder="At least 8 chars with letters & numbers"
                  onBlur={onBlur}
                  onChangeText={onChange}
                  value={value}
                  error={resetForm.formState.errors.password?.message}
                />
              )}
            />
            <Controller
              control={resetForm.control}
              name="confirmPassword"
              render={({ field: { onChange, onBlur, value } }) => (
                <TextField
                  label="Confirm Password"
                  secureTextEntry
                  placeholder="Re-enter password"
                  onBlur={onBlur}
                  onChangeText={onChange}
                  value={value}
                  error={resetForm.formState.errors.confirmPassword?.message}
                />
              )}
            />
            <Button
              title="Update Password"
              onPress={resetForm.handleSubmit(handleUpdatePassword)}
              loading={resetForm.formState.isSubmitting}
            />
          </>
        ) : (
          <>
            <Controller
              control={requestForm.control}
              name="email"
              render={({ field: { onChange, onBlur, value } }) => (
                <TextField
                  label="Account Email"
                  placeholder="alex@company.com"
                  keyboardType="email-address"
                  autoCapitalize="none"
                  onBlur={onBlur}
                  onChangeText={onChange}
                  value={value}
                  error={requestForm.formState.errors.email?.message}
                />
              )}
            />
            <Button
              title="Send Password Reset Link"
              onPress={requestForm.handleSubmit(handleRequestReset)}
              loading={requestForm.formState.isSubmitting}
            />
          </>
        )}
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
  titleBlock: {
    gap: SPACING.xs,
  },
  title: {
    ...TYPOGRAPHY.hero,
    fontSize: 26,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.body,
    color: COLORS.textSecondary,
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
