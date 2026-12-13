import React from 'react';
import { Image, Platform, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { COLORS, RADII, SHADOWS, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import type { CardTheme, FontStyle, LayoutStyle } from '@/src/types/api';

interface BusinessCardPreviewProps {
  displayName: string;
  jobTitle?: string | null;
  companyName?: string | null;
  department?: string | null;
  officeLocation?: string | null;
  workEmail?: string | null;
  workPhone?: string | null;
  websiteUrl?: string | null;
  linkedinUrl?: string | null;
  bio?: string | null;
  cardTheme?: CardTheme;
  accentColor?: string;
  layoutStyle?: LayoutStyle;
  fontStyle?: FontStyle;
  brandTagline?: string | null;
  logoUrl?: string | null;
  showEmail?: boolean;
  showPhone?: boolean;
  showWebsite?: boolean;
  showLinkedin?: boolean;
  showBio?: boolean;
  showCompany?: boolean;
}

const THEME_PALETTES: Record<
  CardTheme,
  { bg: string; text: string; muted: string; border: string }
> = {
  navy: {
    bg: COLORS.navy900,
    text: COLORS.textInverse,
    muted: COLORS.textInverseMuted,
    border: COLORS.navy700,
  },
  electric_blue: {
    bg: '#0D2A6B',
    text: '#FFFFFF',
    muted: '#DBEAFE',
    border: '#1D4ED8',
  },
  slate: {
    bg: '#1E293B',
    text: '#F8FAFC',
    muted: '#CBD5E1',
    border: '#334155',
  },
  light: {
    bg: '#FFFFFF',
    text: '#0F172A',
    muted: '#475569',
    border: '#CBD5E1',
  },
};

function resolveFontFamily(fontStyle: FontStyle): string | undefined {
  if (fontStyle === 'classic_serif') {
    return Platform.select({ ios: 'Georgia', android: 'serif', default: 'Georgia, serif' });
  }
  if (fontStyle === 'mono_tech') {
    return Platform.select({ ios: 'Courier New', android: 'monospace', default: 'monospace' });
  }
  return undefined;
}

export function BusinessCardPreview({
  displayName,
  jobTitle,
  companyName,
  department,
  officeLocation,
  workEmail,
  workPhone,
  websiteUrl,
  linkedinUrl,
  bio,
  cardTheme = 'navy',
  accentColor = '#2563EB',
  layoutStyle = 'modern',
  fontStyle = 'modern_sans',
  brandTagline,
  logoUrl,
  showEmail = true,
  showPhone = true,
  showWebsite = true,
  showLinkedin = true,
  showBio = true,
  showCompany = true,
}: BusinessCardPreviewProps) {
  const palette = THEME_PALETTES[cardTheme] ?? THEME_PALETTES.navy;
  const isClassic = layoutStyle === 'classic';
  const isMinimal = layoutStyle === 'minimal';
  const fontFamily = resolveFontFamily(fontStyle);

  return (
    <View
      style={[
        styles.card,
        {
          backgroundColor: palette.bg,
          borderColor: palette.border,
          borderTopWidth: isClassic ? 5 : 1,
          borderTopColor: isClassic ? accentColor : palette.border,
        },
      ]}
    >
      {showCompany && (brandTagline || logoUrl) ? (
        <View style={styles.brandBar}>
          {logoUrl ? (
            <Image source={{ uri: logoUrl }} style={styles.brandLogo} resizeMode="contain" />
          ) : null}
          {brandTagline ? (
            <Text style={[styles.brandTagline, { color: accentColor, fontFamily }]}>
              {brandTagline}
            </Text>
          ) : null}
        </View>
      ) : null}

      <View style={[styles.header, isClassic && styles.headerCentered]}>
        <View
          style={[
            styles.avatar,
            { backgroundColor: accentColor },
            isMinimal && styles.avatarMinimal,
          ]}
        >
          <Text style={[styles.avatarText, { fontFamily }]}>
            {(displayName || 'SC').slice(0, 2).toUpperCase()}
          </Text>
        </View>
        <View style={[styles.identity, isClassic && styles.identityCentered]}>
          <Text style={[styles.name, { color: palette.text, fontFamily }]}>
            {displayName || 'Your Name'}
          </Text>
          {jobTitle ? (
            <Text style={[styles.role, { color: accentColor, fontFamily }]}>{jobTitle}</Text>
          ) : null}
          {showCompany && companyName ? (
            <Text style={[styles.company, { color: palette.muted, fontFamily }]}>
              {[companyName, department].filter(Boolean).join(' • ')}
            </Text>
          ) : null}
        </View>
      </View>

      {!isMinimal && showBio && bio ? (
        <Text style={[styles.bio, { color: palette.muted, fontFamily }]}>{bio}</Text>
      ) : null}

      <View style={[styles.divider, { backgroundColor: palette.border }]} />

      <View style={styles.details}>
        {showEmail && workEmail ? (
          <View style={styles.row}>
            <Ionicons name="mail-outline" size={15} color={accentColor} />
            <Text style={[styles.detailText, { color: palette.text, fontFamily }]}>
              {workEmail}
            </Text>
          </View>
        ) : null}
        {showPhone && workPhone ? (
          <View style={styles.row}>
            <Ionicons name="call-outline" size={15} color={accentColor} />
            <Text style={[styles.detailText, { color: palette.text, fontFamily }]}>
              {workPhone}
            </Text>
          </View>
        ) : null}
        {showWebsite && websiteUrl ? (
          <View style={styles.row}>
            <Ionicons name="globe-outline" size={15} color={accentColor} />
            <Text style={[styles.detailText, { color: palette.text, fontFamily }]}>
              {websiteUrl}
            </Text>
          </View>
        ) : null}
        {showLinkedin && linkedinUrl ? (
          <View style={styles.row}>
            <Ionicons name="logo-linkedin" size={15} color={accentColor} />
            <Text style={[styles.detailText, { color: palette.text, fontFamily }]}>
              {linkedinUrl}
            </Text>
          </View>
        ) : null}
        {showCompany && officeLocation ? (
          <View style={styles.row}>
            <Ionicons name="location-outline" size={15} color={accentColor} />
            <Text style={[styles.detailText, { color: palette.muted, fontFamily }]}>
              {officeLocation}
            </Text>
          </View>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: RADII.xl,
    borderWidth: 1,
    padding: SPACING.xl,
    gap: SPACING.md,
    ...SHADOWS.elevated,
  },
  brandBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  brandLogo: {
    width: 24,
    height: 24,
    borderRadius: 6,
  },
  brandTagline: {
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  headerCentered: {
    flexDirection: 'column',
    alignItems: 'center',
  },
  avatar: {
    width: 54,
    height: 54,
    borderRadius: RADII.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarMinimal: {
    width: 42,
    height: 42,
  },
  avatarText: {
    color: '#FFFFFF',
    fontWeight: '800',
    fontSize: 18,
  },
  identity: {
    flex: 1,
    gap: 2,
  },
  identityCentered: {
    alignItems: 'center',
  },
  name: {
    ...TYPOGRAPHY.title,
    fontSize: 20,
  },
  role: {
    fontSize: 14,
    fontWeight: '700',
  },
  company: {
    ...TYPOGRAPHY.caption,
  },
  bio: {
    ...TYPOGRAPHY.body,
    fontSize: 13.5,
    lineHeight: 19,
  },
  divider: {
    height: 1,
  },
  details: {
    gap: 8,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  detailText: {
    fontSize: 13.5,
    fontWeight: '500',
    flexShrink: 1,
  },
});
