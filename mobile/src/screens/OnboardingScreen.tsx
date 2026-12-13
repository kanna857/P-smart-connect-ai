import React, { useState } from 'react';
import { StyleSheet, Switch, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import { Button, Card, ScreenContainer, StatusBadge, TextField } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { useProfileMutations } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';

export function OnboardingScreen() {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const { updateOnboarding, createBusiness, updatePrivacy } = useProfileMutations();

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [fullName, setFullName] = useState(
    (user?.user_metadata?.full_name as string | undefined) ?? ''
  );
  const [jobTitle, setJobTitle] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [workEmail, setWorkEmail] = useState(user?.email ?? '');
  const [deviceConsent, setDeviceConsent] = useState(false);
  const [publicDefault, setPublicDefault] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleNextFromProfile = async () => {
    if (!fullName.trim()) {
      setError('Please enter your full name.');
      return;
    }
    setError(null);
    setSaving(true);
    try {
      await updateOnboarding.mutateAsync({
        onboarding_step: 'business_card',
        onboarding_completed: false,
        full_name: fullName.trim(),
      });
      setStep(2);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save onboarding step.');
    } finally {
      setSaving(false);
    }
  };

  const handleCreateFirstCard = async () => {
    setError(null);
    setSaving(true);
    try {
      await createBusiness.mutateAsync({
        profile_label: 'Primary',
        display_name: fullName.trim() || 'SmartConnect Member',
        job_title: jobTitle.trim() || null,
        company_name: companyName.trim() || null,
        department: null,
        office_location: null,
        work_email: workEmail.trim() || null,
        work_phone: null,
        website_url: null,
        linkedin_url: null,
        bio: null,
        is_default: true,
        public_slug: null,
        is_public: false,
        card_theme: 'navy',
        accent_color: '#2563EB',
        layout_style: 'modern',
        font_style: 'modern_sans',
        brand_tagline: null,
        logo_url: null,
        show_email: true,
        show_phone: true,
        show_website: true,
        show_linkedin: true,
        show_bio: true,
        show_company: true,
        allow_vcf_download: true,
      });
      setStep(3);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save business card.');
    } finally {
      setSaving(false);
    }
  };

  const handleCompleteOnboarding = async () => {
    setError(null);
    setSaving(true);
    try {
      await updatePrivacy.mutateAsync({
        device_contacts_consent: deviceConsent,
        profile_visibility_default: publicDefault ? 'public' : 'private',
      });
      await updateOnboarding.mutateAsync({
        onboarding_step: 'completed',
        onboarding_completed: true,
      });
      router.replace(ROUTES.TABS_HOME);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to complete onboarding.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer>
      <View style={styles.header}>
        <StatusBadge label={`Onboarding Step ${step} of 3`} tone="blue" />
        <Button
          title="Skip for now"
          onPress={() => router.replace(ROUTES.TABS_HOME)}
          variant="ghost"
          style={styles.skipBtn}
        />
      </View>

      <View style={styles.progressTrack}>
        <View style={[styles.progressFill, { width: `${(step / 3) * 100}%` }]} />
      </View>

      {error ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorText}>{error}</Text>
        </Card>
      ) : null}

      {step === 1 ? (
        <Card style={styles.card}>
          <Text style={styles.title}>Personalize your identity</Text>
          <Text style={styles.subtitle}>
            This updates your personal profile stored in Supabase PostgreSQL.
          </Text>
          <TextField
            label="Full Name"
            value={fullName}
            onChangeText={setFullName}
            placeholder="Alex Mercer"
          />
          <Button
            title="Continue to Business Card"
            onPress={handleNextFromProfile}
            loading={saving}
            icon={<Ionicons name="arrow-forward" size={18} color={COLORS.textInverse} />}
          />
        </Card>
      ) : null}

      {step === 2 ? (
        <Card style={styles.card}>
          <Text style={styles.title}>Create your primary card</Text>
          <Text style={styles.subtitle}>
            You can customize themes, public links, and field visibility anytime.
          </Text>
          <TextField
            label="Job Title"
            value={jobTitle}
            onChangeText={setJobTitle}
            placeholder="Principal Architect"
          />
          <TextField
            label="Company"
            value={companyName}
            onChangeText={setCompanyName}
            placeholder="SmartConnect Labs"
          />
          <TextField
            label="Work Email"
            value={workEmail}
            onChangeText={setWorkEmail}
            placeholder="alex@smartconnect.ai"
            keyboardType="email-address"
            autoCapitalize="none"
          />
          <Button
            title="Save Business Card"
            onPress={handleCreateFirstCard}
            loading={saving}
          />
        </Card>
      ) : null}

      {step === 3 ? (
        <Card style={styles.card}>
          <Text style={styles.title}>Privacy & Consent Controls</Text>
          <Text style={styles.subtitle}>
            SmartConnect AI never imports phone contacts or exposes your business card
            publicly without your explicit choice.
          </Text>

          <View style={styles.toggleRow}>
            <View style={styles.toggleText}>
              <Text style={styles.rowTitle}>Device Contacts Permission</Text>
              <Text style={styles.rowSub}>
                Allow saving scanned contacts when explicitly requested
              </Text>
            </View>
            <Switch value={deviceConsent} onValueChange={setDeviceConsent} />
          </View>

          <View style={styles.toggleRow}>
            <View style={styles.toggleText}>
              <Text style={styles.rowTitle}>Default Public Discovery</Text>
              <Text style={styles.rowSub}>
                Off keeps newly created profiles private until published
              </Text>
            </View>
            <Switch value={publicDefault} onValueChange={setPublicDefault} />
          </View>

          <Button
            title="Finish Setup"
            onPress={handleCompleteOnboarding}
            loading={saving}
          />
        </Card>
      ) : null}
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  skipBtn: {
    minHeight: 34,
    paddingHorizontal: 0,
  },
  progressTrack: {
    height: 6,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.border,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: COLORS.blue600,
  },
  errorCard: {
    backgroundColor: COLORS.errorSoft,
    borderColor: '#FECACA',
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: '#B91C1C',
  },
  card: {
    gap: SPACING.md,
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.body,
    color: COLORS.textSecondary,
  },
  toggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.md,
    paddingVertical: SPACING.xs,
  },
  toggleText: {
    flex: 1,
    gap: 2,
  },
  rowTitle: {
    fontSize: 15,
    fontWeight: '600',
    color: COLORS.textPrimary,
  },
  rowSub: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
});
