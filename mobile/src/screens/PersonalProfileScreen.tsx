import React, { useEffect, useState } from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import {
  Button,
  Card,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { usePersonalProfile, useProfileMutations } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';

export function PersonalProfileScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);
  const { data: profile, isLoading, isError, error, refetch } = usePersonalProfile();
  const { updatePersonal, uploadAvatar } = useProfileMutations();

  const [fullName, setFullName] = useState('');
  const [headline, setHeadline] = useState('');
  const [industry, setIndustry] = useState('');
  const [location, setLocation] = useState('');
  const [skillsText, setSkillsText] = useState('');
  const [phone, setPhone] = useState('');
  const [bio, setBio] = useState('');
  const [locale, setLocale] = useState('en');
  const [timezone, setTimezone] = useState('UTC');
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (profile) {
      setFullName(profile.full_name ?? '');
      setHeadline(profile.headline ?? '');
      setIndustry(profile.industry ?? '');
      setLocation(profile.location ?? '');
      setSkillsText((profile.skills ?? []).join(', '));
      setPhone(profile.phone ?? '');
      setBio(profile.bio ?? '');
      setLocale(profile.locale ?? 'en');
      setTimezone(profile.timezone ?? 'UTC');
    }
  }, [profile]);

  const handlePickAndUploadAvatar = async () => {
    setSavedNotice(null);
    setSaveError(null);
    try {
      const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!perm.granted) {
        setSaveError('Media library permission is required to select an avatar photo.');
        return;
      }

      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsEditing: true,
        aspect: [1, 1],
        quality: 0.8,
      });

      if (result.canceled || !result.assets?.[0]) {
        return;
      }

      const asset = result.assets[0];
      await uploadAvatar.mutateAsync({
        uri: asset.uri,
        mimeType: asset.mimeType ?? 'image/jpeg',
        fileName: asset.fileName ?? 'avatar.jpg',
      });
      setSavedNotice('Avatar uploaded to Supabase Storage.');
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Unable to upload avatar.');
    }
  };

  const handleSave = async () => {
    setSavedNotice(null);
    setSaveError(null);
    try {
      const parsedSkills = skillsText
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean);
      await updatePersonal.mutateAsync({
        full_name: fullName.trim() || undefined,
        headline: headline.trim() || undefined,
        industry: industry.trim() || undefined,
        location: location.trim() || undefined,
        skills: parsedSkills,
        phone: phone.trim() || undefined,
        bio: bio.trim() || undefined,
        locale: locale.trim() || 'en',
        timezone: timezone.trim() || 'UTC',
      });
      setSavedNotice('Personal profile updated in PostgreSQL.');
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Unable to save profile.');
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
        <StatusBadge label="Personal Profile" tone="blue" />
      </View>

      <Text style={styles.title}>Personal Details</Text>

      {!session ? (
        <ErrorView
          title="Sign in required"
          message="Personal profiles are protected by Row Level Security. Sign in to view and edit your profile."
          onRetry={() => router.push(ROUTES.LOGIN)}
        />
      ) : isLoading ? (
        <LoadingView message="Loading your personal profile..." />
      ) : isError ? (
        <ErrorView
          title="Could not load profile"
          message={error instanceof Error ? error.message : 'Backend unavailable.'}
          onRetry={() => refetch()}
        />
      ) : (
        <Card style={styles.formCard}>
          {savedNotice ? <Text style={styles.successText}>{savedNotice}</Text> : null}
          {saveError ? <Text style={styles.errorText}>{saveError}</Text> : null}

          <View style={styles.avatarRow}>
            {profile?.avatar_url ? (
              <Image source={{ uri: profile.avatar_url }} style={styles.avatarImage} />
            ) : (
              <View style={styles.avatarFallback}>
                <Ionicons name="person" size={28} color={COLORS.blue600} />
              </View>
            )}
            <View style={styles.avatarActions}>
              <Button
                title="Upload Avatar Photo"
                onPress={handlePickAndUploadAvatar}
                loading={uploadAvatar.isPending}
                variant="outline"
                icon={<Ionicons name="cloud-upload-outline" size={18} color={COLORS.navy900} />}
              />
            </View>
          </View>

          <TextField
            label="Full Name"
            value={fullName}
            onChangeText={setFullName}
            placeholder="Alex Mercer"
          />
          <TextField
            label="Professional Headline"
            value={headline}
            onChangeText={setHeadline}
            placeholder="Principal Architect • AI & Mobile Systems"
          />
          <TextField
            label="Industry"
            value={industry}
            onChangeText={setIndustry}
            placeholder="Software Engineering"
          />
          <TextField
            label="Location (optional)"
            value={location}
            onChangeText={setLocation}
            placeholder="Bengaluru, IN"
          />
          <TextField
            label="Skills (comma-separated)"
            value={skillsText}
            onChangeText={setSkillsText}
            placeholder="FastAPI, TypeScript, OCR, Product"
          />
          <TextField
            label="Personal Phone"
            value={phone}
            onChangeText={setPhone}
            placeholder="+1 555-0100"
            keyboardType="phone-pad"
          />
          <TextField
            label="Bio"
            value={bio}
            onChangeText={setBio}
            placeholder="Short personal introduction"
            multiline
          />
          <TextField
            label="Locale"
            value={locale}
            onChangeText={setLocale}
            placeholder="en"
          />
          <TextField
            label="Timezone"
            value={timezone}
            onChangeText={setTimezone}
            placeholder="UTC"
          />

          <Button
            title="Save Personal Profile"
            onPress={handleSave}
            loading={updatePersonal.isPending}
          />
        </Card>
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
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  formCard: {
    gap: SPACING.md,
  },
  avatarRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  avatarImage: {
    width: 64,
    height: 64,
    borderRadius: RADII.pill,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  avatarFallback: {
    width: 64,
    height: 64,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.blueSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarActions: {
    flex: 1,
  },
  successText: {
    ...TYPOGRAPHY.caption,
    color: '#047857',
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.error,
  },
});
