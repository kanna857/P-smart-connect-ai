import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Controller, useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge, TextField } from '@/src/components';
import { isSupabaseConfigured } from '@/src/constants/env';
import { COLORS, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';
import { authService } from '@/src/services/authService';

const registerSchema = z
  .object({
    fullName: z.string().min(2, 'Full name is required'),
    email: z.string().email('Enter a valid email address'),
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters')
      .regex(/[A-Za-z]/, 'Include at least one letter')
      .regex(/\d/, 'Include at least one number'),
    confirmPassword: z.string().min(8, 'Please confirm your password'),
  })
  .refine((data) => data.password === data.confirmPassword, {
    path: ['confirmPassword'],
    message: 'Passwords do not match',
  });

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterScreen() {
  const router = useRouter();
  const [registerError, setRegisterError] = useState<string | null>(null);
  const supabaseReady = isSupabaseConfigured();

  const {
    control,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      fullName: '',
      email: '',
      password: '',
      confirmPassword: '',
    },
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setRegisterError(null);
    try {
      const result = await authService.register({
        fullName: values.fullName,
        email: values.email,
        password: values.password,
      });

      if (result.requiresEmailVerification) {
        router.replace({
          pathname: ROUTES.VERIFY_EMAIL,
          params: { email: values.email.trim() },
        });
        return;
      }

      router.replace(ROUTES.ONBOARDING);
    } catch (err) {
      setRegisterError(
        err instanceof Error ? err.message : 'Unable to create account.'
      );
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
        <Text style={styles.title}>Create your account</Text>
        <Text style={styles.subtitle}>
          Register with Supabase Auth. We will send an email verification link before
          activating your workspace.
        </Text>
      </View>

      {registerError ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorTitle}>Registration failed</Text>
          <Text style={styles.errorBody}>{registerError}</Text>
        </Card>
      ) : null}

      <Card style={styles.formCard}>
        <Controller
          control={control}
          name="fullName"
          render={({ field: { onChange, onBlur, value } }) => (
            <TextField
              label="Full Name"
              placeholder="Alex Mercer"
              onBlur={onBlur}
              onChangeText={onChange}
              value={value}
              error={errors.fullName?.message}
            />
          )}
        />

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
              placeholder="At least 8 chars with letters & numbers"
              secureTextEntry
              onBlur={onBlur}
              onChangeText={onChange}
              value={value}
              error={errors.password?.message}
            />
          )}
        />

        <Controller
          control={control}
          name="confirmPassword"
          render={({ field: { onChange, onBlur, value } }) => (
            <TextField
              label="Confirm Password"
              placeholder="Re-enter password"
              secureTextEntry
              onBlur={onBlur}
              onChangeText={onChange}
              value={value}
              error={errors.confirmPassword?.message}
            />
          )}
        />

        <Button
          title="Create Account"
          onPress={handleSubmit(onSubmit)}
          loading={isSubmitting}
          variant="primary"
        />
      </Card>

      <View style={styles.footerRow}>
        <Text style={styles.footerText}>Already registered?</Text>
        <Button
          title="Sign In"
          onPress={() => router.replace(ROUTES.LOGIN)}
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
    gap: SPACING.xs,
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
