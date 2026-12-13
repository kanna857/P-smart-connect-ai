export interface DependencyCheck {
  configured: boolean;
  status: string;
  detail: string;
}

export interface BackendHealthResponse {
  status: 'healthy' | 'degraded';
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  uptime_seconds: number;
  checks: Record<string, DependencyCheck>;
}

export interface BackendStatusResponse {
  service: string;
  version: string;
  environment: string;
  phase: string;
  python_version: string;
  ready: boolean;
  capabilities: Record<string, boolean>;
}

export interface PublicConfigResponse {
  app_name: string;
  app_version: string;
  environment: string;
  api_v1_prefix: string;
  integrations: Record<string, boolean>;
  features: Record<string, unknown>;
}

export type OnboardingStep =
  | 'welcome'
  | 'profile'
  | 'business_card'
  | 'privacy'
  | 'completed';

export type ProfileVisibility = 'private' | 'public';
export type CardTheme = 'navy' | 'electric_blue' | 'slate' | 'light';
export type LayoutStyle = 'modern' | 'classic' | 'minimal';
export type FontStyle = 'modern_sans' | 'classic_serif' | 'mono_tech';

export interface PersonalProfile {
  id: string;
  user_id: string;
  full_name: string | null;
  avatar_url: string | null;
  phone: string | null;
  bio: string | null;
  locale: string;
  timezone: string;
  device_contacts_consent: boolean;
  device_contacts_consent_at: string | null;
  onboarding_completed: boolean;
  onboarding_step: OnboardingStep;
  onboarding_completed_at: string | null;
  marketing_opt_in: boolean;
  analytics_consent: boolean;
  profile_visibility_default: ProfileVisibility;
  created_at: string;
  updated_at: string;
}

export interface BusinessProfile {
  id: string;
  user_id: string;
  profile_label: string;
  display_name: string;
  job_title: string | null;
  company_name: string | null;
  department: string | null;
  office_location: string | null;
  work_email: string | null;
  work_phone: string | null;
  website_url: string | null;
  linkedin_url: string | null;
  bio: string | null;
  is_default: boolean;
  public_slug: string | null;
  is_public: boolean;
  card_theme: CardTheme;
  accent_color: string;
  layout_style: LayoutStyle;
  font_style: FontStyle;
  brand_tagline: string | null;
  logo_url: string | null;
  show_email: boolean;
  show_phone: boolean;
  show_website: boolean;
  show_linkedin: boolean;
  show_bio: boolean;
  show_company: boolean;
  allow_vcf_download: boolean;
  created_at: string;
  updated_at: string;
}

export type BusinessProfileInput = Omit<
  BusinessProfile,
  'id' | 'user_id' | 'created_at' | 'updated_at'
>;

export interface PublicBusinessProfile {
  id: string;
  public_slug: string;
  display_name: string;
  job_title: string | null;
  company_name: string | null;
  department: string | null;
  office_location: string | null;
  work_email: string | null;
  work_phone: string | null;
  website_url: string | null;
  linkedin_url: string | null;
  bio: string | null;
  card_theme: CardTheme;
  accent_color: string;
  layout_style: LayoutStyle;
  font_style: FontStyle;
  brand_tagline: string | null;
  logo_url: string | null;
  allow_vcf_download: boolean;
  updated_at: string;
}
