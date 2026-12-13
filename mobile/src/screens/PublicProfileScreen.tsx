import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';

import {
  BusinessCardPreview,
  Button,
  Card,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
} from '@/src/components';
import { COLORS, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { usePublicProfile } from '@/src/hooks/useProfiles';
import { exportBusinessCardVcf } from '@/src/utils/vcf';

export function PublicProfileScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ slug?: string }>();
  const slug = typeof params.slug === 'string' ? params.slug : '';

  const { data: profile, isLoading, isError, error, refetch } = usePublicProfile(slug);
  const [exportStatus, setExportStatus] = useState<string | null>(null);

  const handleDownloadVcf = async () => {
    if (!profile) return;
    try {
      const res = await exportBusinessCardVcf(profile, true);
      setExportStatus(`Saved ${res.filename}`);
    } catch (err) {
      setExportStatus(err instanceof Error ? err.message : 'Unable to export VCF.');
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
        <StatusBadge label={`Public Card: /${slug || 'card'}`} tone="blue" />
      </View>

      {isLoading ? (
        <LoadingView message="Loading public business card..." />
      ) : isError || !profile ? (
        <ErrorView
          title="Public Profile Unavailable"
          message={
            error instanceof Error
              ? error.message
              : 'This public business card does not exist or is set to private.'
          }
          onRetry={() => refetch()}
        />
      ) : (
        <View style={styles.content}>
          <BusinessCardPreview
            displayName={profile.display_name}
            jobTitle={profile.job_title}
            companyName={profile.company_name}
            department={profile.department}
            officeLocation={profile.office_location}
            workEmail={profile.work_email}
            workPhone={profile.work_phone}
            websiteUrl={profile.website_url}
            linkedinUrl={profile.linkedin_url}
            bio={profile.bio}
            cardTheme={profile.card_theme}
            accentColor={profile.accent_color}
            layoutStyle={profile.layout_style}
            fontStyle={profile.font_style}
            brandTagline={profile.brand_tagline}
            logoUrl={profile.logo_url}
          />

          {exportStatus ? (
            <Card>
              <Text style={styles.statusText}>{exportStatus}</Text>
            </Card>
          ) : null}

          {profile.allow_vcf_download ? (
            <Button
              title="Save Contact (.vcf)"
              onPress={handleDownloadVcf}
              icon={<Ionicons name="download-outline" size={18} color={COLORS.textInverse} />}
            />
          ) : (
            <Card>
              <Text style={styles.statusText}>
                VCF downloads are disabled by the owner of this profile.
              </Text>
            </Card>
          )}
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
  content: {
    gap: SPACING.lg,
  },
  statusText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
    textAlign: 'center',
  },
});
