export const BRAND = {
  name: 'SmartConnect AI',
  tagline: 'Your Contacts. One Scan Away.',
  phaseLabel: 'Phase 1 • Foundation',
} as const;

export const COLORS = {
  // Brand Palette: Premium Dark Navy + Electric Blue + Clean Light Surface
  navy950: '#060E1B',
  navy900: '#0A1628',
  navy800: '#0F213E',
  navy700: '#173158',

  blue600: '#2563EB',
  blue500: '#3B82F6',
  blue400: '#60A5FA',
  cyan400: '#38BDF8',
  blueSoft: '#EFF6FF',
  blueBorder: '#BFDBFE',

  // Light theme surfaces
  background: '#F8FAFC',
  surface: '#FFFFFF',
  surfaceAlt: '#F1F5F9',
  border: '#E2E8F0',
  borderStrong: '#CBD5E1',

  // Typography
  textPrimary: '#0F172A',
  textSecondary: '#475569',
  textMuted: '#64748B',
  textInverse: '#FFFFFF',
  textInverseMuted: '#CBD5E1',

  // Semantic
  success: '#10B981',
  successSoft: '#ECFDF5',
  warning: '#F59E0B',
  warningSoft: '#FFFBEB',
  error: '#EF4444',
  errorSoft: '#FEF2F2',
} as const;

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
} as const;

export const RADII = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 22,
  pill: 999,
} as const;

export const TYPOGRAPHY = {
  hero: {
    fontSize: 30,
    fontWeight: '800' as const,
    letterSpacing: -0.6,
    lineHeight: 36,
  },
  title: {
    fontSize: 22,
    fontWeight: '700' as const,
    letterSpacing: -0.3,
    lineHeight: 28,
  },
  subtitle: {
    fontSize: 17,
    fontWeight: '600' as const,
    lineHeight: 23,
  },
  body: {
    fontSize: 15,
    fontWeight: '400' as const,
    lineHeight: 22,
  },
  caption: {
    fontSize: 13,
    fontWeight: '500' as const,
    lineHeight: 18,
  },
  overline: {
    fontSize: 11,
    fontWeight: '700' as const,
    letterSpacing: 1.1,
    textTransform: 'uppercase' as const,
  },
} as const;

export const SHADOWS = {
  card: {
    shadowColor: '#0A1628',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 3,
  },
  elevated: {
    shadowColor: '#0A1628',
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.14,
    shadowRadius: 20,
    elevation: 6,
  },
} as const;
