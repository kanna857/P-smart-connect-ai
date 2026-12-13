import React, { useState } from 'react';
import { Pressable, StyleSheet, Switch, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import {
  BusinessCardPreview,
  Button,
  Card,
  EmptyStateView,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { useBusinessProfiles, useProfileMutations } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';
import type {
  BusinessProfile,
  BusinessProfileInput,
  CardTheme,
  FontStyle,
  LayoutStyle,
} from '@/src/types/api';
import { exportBusinessCardVcf } from '@/src/utils/vcf';

const THEMES: CardTheme[] = ['navy', 'electric_blue', 'slate', 'light'];
const LAYOUTS: LayoutStyle[] = ['modern', 'classic', 'minimal'];
const FONTS: { value: FontStyle; label: string }[] = [
  { value: 'modern_sans', label: 'Modern Sans' },
  { value: 'classic_serif', label: 'Classic Serif' },
  { value: 'mono_tech', label: 'Mono Tech' },
];
const ACCENT_PRESETS = ['#2563EB', '#0EA5E9', '#10B981', '#6366F1', '#0F172A'];

const EMPTY_FORM: BusinessProfileInput = {
  profile_label: 'Primary',
  display_name: '',
  job_title: '',
  company_name: '',
  department: '',
  office_location: '',
  work_email: '',
  work_phone: '',
  website_url: '',
  linkedin_url: '',
  bio: '',
  is_default: true,
  public_slug: '',
  is_public: false,
  visibility_scope: 'private',
  is_discoverable: false,
  headline: '',
  industry: '',
  skills: [],
  experience_summary: '',
  card_theme: 'navy',
  accent_color: '#2563EB',
  layout_style: 'modern',
  font_style: 'modern_sans',
  brand_tagline: '',
  logo_url: '',
  show_email: true,
  show_phone: true,
  show_website: true,
  show_linkedin: true,
  show_bio: true,
  show_company: true,
  show_location: true,
  show_skills: true,
  show_experience: true,
  allow_vcf_download: true,
};

export function BusinessProfilesScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);
  const { data: profiles, isLoading, isError, error, refetch } = useBusinessProfiles();
  const { createBusiness, updateBusiness, deleteBusiness } = useProfileMutations();

  const [editingId, setEditingId] = useState<string | null>(null);
  const [showEditor, setShowEditor] = useState(false);
  const [form, setForm] = useState<BusinessProfileInput>(EMPTY_FORM);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const [skillsDraft, setSkillsDraft] = useState('');

  const openNew = () => {
    setEditingId(null);
    setForm({ ...EMPTY_FORM, is_default: !(profiles && profiles.length > 0) });
    setSkillsDraft('');
    setFormError(null);
    setFeedback(null);
    setShowEditor(true);
  };

  const openEdit = (profile: BusinessProfile) => {
    setEditingId(profile.id);
    setForm({
      profile_label: profile.profile_label,
      display_name: profile.display_name,
      job_title: profile.job_title ?? '',
      company_name: profile.company_name ?? '',
      department: profile.department ?? '',
      office_location: profile.office_location ?? '',
      work_email: profile.work_email ?? '',
      work_phone: profile.work_phone ?? '',
      website_url: profile.website_url ?? '',
      linkedin_url: profile.linkedin_url ?? '',
      bio: profile.bio ?? '',
      is_default: profile.is_default,
      public_slug: profile.public_slug ?? '',
      is_public: profile.is_public,
      visibility_scope: profile.visibility_scope ?? (profile.is_public ? 'public' : 'private'),
      is_discoverable: profile.is_discoverable ?? false,
      headline: profile.headline ?? '',
      industry: profile.industry ?? '',
      skills: profile.skills ?? [],
      experience_summary: profile.experience_summary ?? '',
      card_theme: profile.card_theme,
      accent_color: profile.accent_color,
      layout_style: profile.layout_style,
      font_style: profile.font_style,
      brand_tagline: profile.brand_tagline ?? '',
      logo_url: profile.logo_url ?? '',
      show_email: profile.show_email,
      show_phone: profile.show_phone,
      show_website: profile.show_website,
      show_linkedin: profile.show_linkedin,
      show_bio: profile.show_bio,
      show_company: profile.show_company,
      show_location: profile.show_location ?? true,
      show_skills: profile.show_skills ?? true,
      show_experience: profile.show_experience ?? true,
      allow_vcf_download: profile.allow_vcf_download,
    });
    setSkillsDraft((profile.skills ?? []).join(', '));
    setFormError(null);
    setFeedback(null);
    setShowEditor(true);
  };

  const handleSave = async () => {
    setFormError(null);
    setFeedback(null);
    if (!form.display_name.trim()) {
      setFormError('Display name is required.');
      return;
    }
    const cleanSlug = form.public_slug?.trim().toLowerCase() || null;
    const effectiveScope = form.visibility_scope ?? (form.is_public ? 'public' : 'private');
    const isPublicScope = effectiveScope === 'public';
    if ((isPublicScope || form.is_discoverable) && !cleanSlug) {
      setFormError('Set a public URL slug before making this card public or discoverable.');
      return;
    }

    const parsedSkills = skillsDraft
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

    const payload: BusinessProfileInput = {
      ...form,
      profile_label: form.profile_label.trim() || 'Primary',
      display_name: form.display_name.trim(),
      headline: form.headline?.trim() || null,
      job_title: form.job_title?.trim() || null,
      company_name: form.company_name?.trim() || null,
      department: form.department?.trim() || null,
      office_location: form.office_location?.trim() || null,
      industry: form.industry?.trim() || null,
      skills: parsedSkills,
      experience_summary: form.experience_summary?.trim() || null,
      work_email: form.work_email?.trim() || null,
      work_phone: form.work_phone?.trim() || null,
      website_url: form.website_url?.trim() || null,
      linkedin_url: form.linkedin_url?.trim() || null,
      bio: form.bio?.trim() || null,
      brand_tagline: form.brand_tagline?.trim() || null,
      logo_url: form.logo_url?.trim() || null,
      public_slug: cleanSlug,
      visibility_scope: effectiveScope,
      is_public: isPublicScope,
      is_discoverable: isPublicScope ? Boolean(form.is_discoverable) : false,
    };

    try {
      if (editingId) {
        await updateBusiness.mutateAsync({ id: editingId, payload });
        setFeedback('Business profile updated.');
      } else {
        await createBusiness.mutateAsync(payload);
        setFeedback('Business profile created.');
      }
      setShowEditor(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save business profile.');
    }
  };

  const handleExportVcf = async (profile: BusinessProfile) => {
    setFeedback(null);
    setFormError(null);
    try {
      const result = await exportBusinessCardVcf(profile, false);
      setFeedback(`Exported ${result.filename}`);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to export VCF.');
    }
  };

  const handleDelete = async (id: string) => {
    setFormError(null);
    try {
      await deleteBusiness.mutateAsync(id);
      setFeedback('Business profile deleted.');
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to delete profile.');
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
        {session && !showEditor ? (
          <Button
            title="New Card"
            onPress={openNew}
            variant="primary"
            style={styles.smallBtn}
          />
        ) : null}
      </View>

      <Text style={styles.title}>Digital Business Profiles</Text>

      {feedback ? (
        <Card style={styles.successCard}>
          <Text style={styles.successText}>{feedback}</Text>
        </Card>
      ) : null}

      {formError ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorText}>{formError}</Text>
        </Card>
      ) : null}

      {!session ? (
        <ErrorView
          title="Sign in required"
          message="Business profiles are stored in Supabase PostgreSQL with Row Level Security. Sign in to manage cards and export VCF."
          onRetry={() => router.push(ROUTES.LOGIN)}
        />
      ) : showEditor ? (
        <View style={styles.editorStack}>
          <Text style={styles.sectionTitle}>Live Card Preview</Text>
          <BusinessCardPreview
            displayName={form.display_name}
            jobTitle={form.job_title}
            companyName={form.company_name}
            department={form.department}
            officeLocation={form.office_location}
            workEmail={form.work_email}
            workPhone={form.work_phone}
            websiteUrl={form.website_url}
            linkedinUrl={form.linkedin_url}
            bio={form.bio}
            cardTheme={form.card_theme}
            accentColor={form.accent_color}
            layoutStyle={form.layout_style}
            fontStyle={form.font_style}
            brandTagline={form.brand_tagline}
            logoUrl={form.logo_url}
            showEmail={form.show_email}
            showPhone={form.show_phone}
            showWebsite={form.show_website}
            showLinkedin={form.show_linkedin}
            showBio={form.show_bio}
            showCompany={form.show_company}
          />

          <Card style={styles.formCard}>
            <Text style={styles.sectionTitle}>Identity & Contact Details</Text>
            <TextField
              label="Card Label"
              value={form.profile_label}
              onChangeText={(v) => setForm((f) => ({ ...f, profile_label: v }))}
              placeholder="Primary"
            />
            <TextField
              label="Display Name *"
              value={form.display_name}
              onChangeText={(v) => setForm((f) => ({ ...f, display_name: v }))}
              placeholder="Alex Mercer"
            />
            <TextField
              label="Job Title"
              value={form.job_title ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, job_title: v }))}
              placeholder="Principal Software Architect"
            />
            <TextField
              label="Company"
              value={form.company_name ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, company_name: v }))}
              placeholder="SmartConnect Labs"
            />
            <TextField
              label="Department"
              value={form.department ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, department: v }))}
              placeholder="Platform Engineering"
            />
            <TextField
              label="Office Location"
              value={form.office_location ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, office_location: v }))}
              placeholder="San Francisco, CA"
            />
            <TextField
              label="Work Email"
              value={form.work_email ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, work_email: v }))}
              placeholder="alex@smartconnect.ai"
              keyboardType="email-address"
              autoCapitalize="none"
            />
            <TextField
              label="Work Phone"
              value={form.work_phone ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, work_phone: v }))}
              placeholder="+1 555-0199"
              keyboardType="phone-pad"
            />
            <TextField
              label="Website URL"
              value={form.website_url ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, website_url: v }))}
              placeholder="https://smartconnect.ai"
              autoCapitalize="none"
            />
            <TextField
              label="LinkedIn URL"
              value={form.linkedin_url ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, linkedin_url: v }))}
              placeholder="https://linkedin.com/in/alexmercer"
              autoCapitalize="none"
            />
            <TextField
              label="Bio"
              value={form.bio ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, bio: v }))}
              placeholder="Short professional tagline"
              multiline
            />
            <TextField
              label="Professional Headline"
              value={form.headline ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, headline: v }))}
              placeholder="e.g. Cloud Security & AI Architecture Leader"
            />
            <TextField
              label="Industry"
              value={form.industry ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, industry: v }))}
              placeholder="e.g. FinTech, Enterprise SaaS, Robotics"
            />
            <TextField
              label="Professional Skills (comma-separated)"
              value={skillsDraft}
              onChangeText={setSkillsDraft}
              placeholder="e.g. TypeScript, FastAPI, AI Systems"
            />
            <TextField
              label="Experience Summary"
              value={form.experience_summary ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, experience_summary: v }))}
              placeholder="10+ years building distributed enterprise platforms"
              multiline
            />
          </Card>

          <Card style={styles.formCard}>
            <Text style={styles.sectionTitle}>Card Customization</Text>
            <Text style={styles.subLabel}>Theme</Text>
            <View style={styles.chipRow}>
              {THEMES.map((theme) => (
                <Pressable
                  key={theme}
                  onPress={() => setForm((f) => ({ ...f, card_theme: theme }))}
                  style={[
                    styles.chip,
                    form.card_theme === theme && styles.chipActive,
                  ]}
                >
                  <Text
                    style={[
                      styles.chipText,
                      form.card_theme === theme && styles.chipTextActive,
                    ]}
                  >
                    {theme.replace('_', ' ')}
                  </Text>
                </Pressable>
              ))}
            </View>

            <Text style={styles.subLabel}>Layout</Text>
            <View style={styles.chipRow}>
              {LAYOUTS.map((layout) => (
                <Pressable
                  key={layout}
                  onPress={() => setForm((f) => ({ ...f, layout_style: layout }))}
                  style={[
                    styles.chip,
                    form.layout_style === layout && styles.chipActive,
                  ]}
                >
                  <Text
                    style={[
                      styles.chipText,
                      form.layout_style === layout && styles.chipTextActive,
                    ]}
                  >
                    {layout}
                  </Text>
                </Pressable>
              ))}
            </View>

            <Text style={styles.subLabel}>Font Style</Text>
            <View style={styles.chipRow}>
              {FONTS.map((font) => (
                <Pressable
                  key={font.value}
                  onPress={() => setForm((f) => ({ ...f, font_style: font.value }))}
                  style={[
                    styles.chip,
                    form.font_style === font.value && styles.chipActive,
                  ]}
                >
                  <Text
                    style={[
                      styles.chipText,
                      form.font_style === font.value && styles.chipTextActive,
                    ]}
                  >
                    {font.label}
                  </Text>
                </Pressable>
              ))}
            </View>

            <Text style={styles.subLabel}>Accent Color</Text>
            <View style={styles.chipRow}>
              {ACCENT_PRESETS.map((hex) => (
                <Pressable
                  key={hex}
                  onPress={() => setForm((f) => ({ ...f, accent_color: hex }))}
                  style={[
                    styles.swatch,
                    { backgroundColor: hex },
                    form.accent_color === hex && styles.swatchActive,
                  ]}
                />
              ))}
            </View>

            <TextField
              label="Brand Tagline"
              value={form.brand_tagline ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, brand_tagline: v }))}
              placeholder="e.g. Enterprise AI Solutions"
            />
            <TextField
              label="Brand Logo URL (https://...)"
              value={form.logo_url ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, logo_url: v }))}
              placeholder="https://example.com/logo.png"
              autoCapitalize="none"
            />
          </Card>

          <Card style={styles.formCard}>
            <Text style={styles.sectionTitle}>Visibility, Discovery &amp; Privacy Controls</Text>
            <Text style={styles.subLabel}>Profile Visibility Scope</Text>
            <View style={styles.chipRow}>
              {(['private', 'connections_only', 'public'] as const).map((scope) => {
                const active = (form.visibility_scope ?? 'private') === scope;
                return (
                  <Pressable
                    key={scope}
                    onPress={() =>
                      setForm((f) => ({
                        ...f,
                        visibility_scope: scope,
                        is_public: scope === 'public',
                        is_discoverable: scope === 'public' ? f.is_discoverable : false,
                      }))
                    }
                    style={[styles.chip, active && styles.chipActive]}
                  >
                    <Text style={[styles.chipText, active && styles.chipTextActive]}>
                      {scope.replace('_', ' ')}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Allow Professional Discovery</Text>
              <Switch
                value={Boolean(form.is_discoverable && form.is_public)}
                onValueChange={(v) =>
                  setForm((f) => ({
                    ...f,
                    is_discoverable: v,
                    is_public: v ? true : f.is_public,
                    visibility_scope: v ? 'public' : (f.visibility_scope ?? 'private'),
                  }))
                }
              />
            </View>
            <TextField
              label="Public URL Slug (4-50 lowercase chars)"
              value={form.public_slug ?? ''}
              onChangeText={(v) => setForm((f) => ({ ...f, public_slug: v }))}
              placeholder="alex-mercer"
              autoCapitalize="none"
            />
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Show Email Publicly</Text>
              <Switch
                value={form.show_email}
                onValueChange={(v) => setForm((f) => ({ ...f, show_email: v }))}
              />
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Show Phone Publicly</Text>
              <Switch
                value={form.show_phone}
                onValueChange={(v) => setForm((f) => ({ ...f, show_phone: v }))}
              />
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Show Website & LinkedIn</Text>
              <Switch
                value={form.show_website && form.show_linkedin}
                onValueChange={(v) =>
                  setForm((f) => ({ ...f, show_website: v, show_linkedin: v }))
                }
              />
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Show Company</Text>
              <Switch
                value={form.show_company}
                onValueChange={(v) => setForm((f) => ({ ...f, show_company: v }))}
              />
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Show Office Location</Text>
              <Switch
                value={form.show_location ?? true}
                onValueChange={(v) => setForm((f) => ({ ...f, show_location: v }))}
              />
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Show Skills &amp; Experience</Text>
              <Switch
                value={Boolean(form.show_skills ?? true) && Boolean(form.show_experience ?? true)}
                onValueChange={(v) =>
                  setForm((f) => ({ ...f, show_skills: v, show_experience: v }))
                }
              />
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Allow VCF Download on Public Card</Text>
              <Switch
                value={form.allow_vcf_download}
                onValueChange={(v) => setForm((f) => ({ ...f, allow_vcf_download: v }))}
              />
            </View>
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Set as Default Card</Text>
              <Switch
                value={form.is_default}
                onValueChange={(v) => setForm((f) => ({ ...f, is_default: v }))}
              />
            </View>

            <View style={styles.editorActions}>
              <Button
                title="Cancel"
                onPress={() => setShowEditor(false)}
                variant="outline"
                style={styles.halfBtn}
              />
              <Button
                title="Save Card"
                onPress={handleSave}
                loading={createBusiness.isPending || updateBusiness.isPending}
                style={styles.halfBtn}
              />
            </View>
          </Card>
        </View>
      ) : isLoading ? (
        <LoadingView message="Loading your business profiles..." />
      ) : isError ? (
        <ErrorView
          title="Unable to load business profiles"
          message={error instanceof Error ? error.message : 'Backend unavailable.'}
          onRetry={() => refetch()}
        />
      ) : !profiles || profiles.length === 0 ? (
        <EmptyStateView
          icon="card-outline"
          title="No Business Profiles Yet"
          description="Create your first customizable digital business card with granular field privacy and VCF export."
          actionLabel="Create Business Card"
          onAction={openNew}
        />
      ) : (
        <View style={styles.list}>
          {profiles.map((item) => (
            <View key={item.id} style={styles.cardGroup}>
              <View style={styles.badgeRow}>
                <StatusBadge
                  label={item.is_default ? `${item.profile_label} • Default` : item.profile_label}
                  tone="blue"
                />
                <StatusBadge
                  label={item.is_public ? `Public: /${item.public_slug}` : 'Private'}
                  tone={item.is_public ? 'success' : 'navy'}
                />
              </View>
              <BusinessCardPreview
                displayName={item.display_name}
                jobTitle={item.job_title}
                companyName={item.company_name}
                department={item.department}
                officeLocation={item.office_location}
                workEmail={item.work_email}
                workPhone={item.work_phone}
                websiteUrl={item.website_url}
                linkedinUrl={item.linkedin_url}
                bio={item.bio}
                cardTheme={item.card_theme}
                accentColor={item.accent_color}
                layoutStyle={item.layout_style}
                fontStyle={item.font_style}
                brandTagline={item.brand_tagline}
                logoUrl={item.logo_url}
              />
              <View style={styles.cardActions}>
                <Button
                  title="Edit"
                  onPress={() => openEdit(item)}
                  variant="outline"
                  style={styles.actionBtn}
                />
                <Button
                  title="Export VCF"
                  onPress={() => handleExportVcf(item)}
                  variant="primary"
                  style={styles.actionBtn}
                />
                {item.is_public && item.public_slug ? (
                  <Button
                    title="Public View"
                    onPress={() =>
                      router.push({
                        pathname: '/public/[slug]',
                        params: { slug: item.public_slug as string },
                      })
                    }
                    variant="navy"
                    style={styles.actionBtn}
                  />
                ) : null}
                <Button
                  title="Delete"
                  onPress={() => handleDelete(item.id)}
                  variant="ghost"
                  style={styles.actionBtn}
                />
              </View>
            </View>
          ))}
        </View>
      )}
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
  smallBtn: {
    minHeight: 38,
    paddingVertical: 8,
    paddingHorizontal: SPACING.md,
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  sectionTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  subLabel: {
    ...TYPOGRAPHY.caption,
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
  editorStack: {
    gap: SPACING.lg,
  },
  formCard: {
    gap: SPACING.md,
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  chip: {
    paddingHorizontal: SPACING.md,
    paddingVertical: 7,
    borderRadius: RADII.pill,
    borderWidth: 1,
    borderColor: COLORS.border,
    backgroundColor: COLORS.surfaceAlt,
  },
  chipActive: {
    backgroundColor: COLORS.blue600,
    borderColor: COLORS.blue600,
  },
  chipText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.textPrimary,
    textTransform: 'capitalize',
  },
  chipTextActive: {
    color: COLORS.textInverse,
  },
  swatch: {
    width: 32,
    height: 32,
    borderRadius: 16,
  },
  swatchActive: {
    borderWidth: 3,
    borderColor: COLORS.navy900,
  },
  switchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.md,
  },
  switchLabel: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.textPrimary,
    flex: 1,
  },
  editorActions: {
    flexDirection: 'row',
    gap: SPACING.md,
    marginTop: SPACING.sm,
  },
  halfBtn: {
    flex: 1,
  },
  list: {
    gap: SPACING.xl,
  },
  cardGroup: {
    gap: SPACING.md,
  },
  badgeRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  cardActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  actionBtn: {
    minHeight: 40,
    paddingHorizontal: SPACING.md,
  },
});
