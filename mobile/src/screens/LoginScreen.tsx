import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Controller, useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge, TextField } from '@/src/components';
import { isSupabaseConfigured } from '@/src/constants/env';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';
import { authService } from '@/src/services/authService';
import { profileService } from '@/src/services/profileService';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginScreen() {
  const router = useRouter();
  const [authError, setAuthError] = useState<string | null>(null);
  const [needsVerificationEmail, setNeedsVerificationEmail] = useState<string | null>(null);
  const supabaseReady = isSupabaseConfigured();

  const {
    control,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setAuthError(null);
    setNeedsVerificationEmail(null);
    try {
      await authService.login({ email: values.email, password: values.password });
      try {
        const profile = await profileService.getPersonalProfile();
        if (!profile.onboarding_completed) {
          router.replace(ROUTES.ONBOARDING);
          return;
        }
      } catch {
        // Backend may be offline while Supabase Auth succeeded; proceed to Home.
      }
      router.replace(ROUTES.TABS_HOME);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unable to sign in.';
      setAuthError(message);
      if (message.toLowerCase().includes('email not confirmed')) {
        setNeedsVerificationEmail(values.email.trim());
      }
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
        <StatusBadge
          label={supabaseReady ? 'Supabase Auth Ready' : 'Supabase Not Configured'}
          tone={supabaseReady ? 'success' : 'warning'}
        />
      </View>

      <View style={styles.titleBlock}>
        <Text style={styles.title}>Welcome back</Text>
        <Text style={styles.subtitle}>
          Sign in with your verified SmartConnect AI account. Sessions are stored in
          encrypted device storage.
        </Text>
      </View>

      {authError ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorTitle}>Sign-in failed</Text>
          <Text style={styles.errorBody}>{authError}</Text>
          {needsVerificationEmail ? (
            <Button
              title="Resend Verification Email"
              variant="outline"
              onPress={() =>
                router.push({
                  pathname: ROUTES.VERIFY_EMAIL,
                  params: { email: needsVerificationEmail },
                })
              }
            />
          ) : null}
        </Card>
      ) : null}

      <Card style={styles.formCard}>
        <Controller
          control={control}
          name="email"
          render={({ field: { onChange, onBlur, value } }) => (
            <TextField
              label="Work Email"
              placeholder="alex@company.com"
              keyboardType="email-address"
              autoCapitalize="none"
              onBlur={onBlur}
              onChangeText={onChange}
              value={value}
              error={errors.email?.message}
            />
          )}
        />

        <Controller
          control={control}
          name="password"
          render={({ field: { onChange, onBlur, value } }) => (
            <TextField
              label="Password"
              placeholder="Minimum 8 characters"
              secureTextEntry
              onBlur={onBlur}
              onChangeText={onChange}
              value={value}
              error={errors.password?.message}
            />
          )}
        />

        <Button
          title="Forgot Password?"
          onPress={() => router.push(ROUTES.FORGOT_PASSWORD)}
          variant="ghost"
          style={styles.forgotBtn}
        />

        <Button
          title="Sign In"
          onPress={handleSubmit(onSubmit)}
          loading={isSubmitting}
          variant="primary"
        />
      </Card>

      <View style={styles.footerRow}>
        <Text style={styles.footerText}>Need an account?</Text>
        <Button
          title="Create Account"
          onPress={() => router.replace(ROUTES.REGISTER)}
          variant="ghost"
        />
      </View>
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
  errorCard: {
    backgroundColor: COLORS.errorSoft,
    borderColor: '#FECACA',
    borderRadius: RADII.md,
    gap: SPACING.sm,
  },
  errorTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: '#991B1B',
  },
  errorBody: {
    ...TYPOGRAPHY.caption,
    color: '#B91C1C',
  },
  formCard: {
    gap: SPACING.md,
  },
  forgotBtn: {
    alignSelf: 'flex-end',
    minHeight: 34,
    paddingHorizontal: 0,
  },
  footerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
  },
  footerText: {
    ...TYPOGRAPHY.body,
    color: COLORS.textSecondary,
  },
});
