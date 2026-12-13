-- =============================================================================
-- SmartConnect AI - Migration 003: Phase 2 Profiles, Customization & Privacy
-- Target: Supabase PostgreSQL 15+
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Extend user_profiles with onboarding & granular privacy preferences
-- -----------------------------------------------------------------------------
ALTER TABLE public.user_profiles
    ADD COLUMN IF NOT EXISTS phone TEXT,
    ADD COLUMN IF NOT EXISTS bio TEXT,
    ADD COLUMN IF NOT EXISTS onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS onboarding_step TEXT NOT NULL DEFAULT 'welcome',
    ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS analytics_consent BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS profile_visibility_default TEXT NOT NULL DEFAULT 'private';

ALTER TABLE public.user_profiles
    DROP CONSTRAINT IF EXISTS chk_onboarding_step,
    ADD CONSTRAINT chk_onboarding_step CHECK (
        onboarding_step IN ('welcome', 'profile', 'business_card', 'privacy', 'completed')
    );

ALTER TABLE public.user_profiles
    DROP CONSTRAINT IF EXISTS chk_profile_visibility_default,
    ADD CONSTRAINT chk_profile_visibility_default CHECK (
        profile_visibility_default IN ('private', 'public')
    );

ALTER TABLE public.user_profiles
    DROP CONSTRAINT IF EXISTS chk_onboarding_completed_at,
    ADD CONSTRAINT chk_onboarding_completed_at CHECK (
        (onboarding_completed = FALSE) OR (onboarding_completed_at IS NOT NULL)
    );

-- -----------------------------------------------------------------------------
-- 2. Extend business_profiles with customization, public slug & field privacy
-- -----------------------------------------------------------------------------
ALTER TABLE public.business_profiles
    ADD COLUMN IF NOT EXISTS public_slug TEXT,
    ADD COLUMN IF NOT EXISTS is_public BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS card_theme TEXT NOT NULL DEFAULT 'navy',
    ADD COLUMN IF NOT EXISTS accent_color TEXT NOT NULL DEFAULT '#2563EB',
    ADD COLUMN IF NOT EXISTS layout_style TEXT NOT NULL DEFAULT 'modern',
    ADD COLUMN IF NOT EXISTS font_style TEXT NOT NULL DEFAULT 'modern_sans',
    ADD COLUMN IF NOT EXISTS brand_tagline TEXT,
    ADD COLUMN IF NOT EXISTS logo_url TEXT,
    ADD COLUMN IF NOT EXISTS department TEXT,
    ADD COLUMN IF NOT EXISTS office_location TEXT,
    ADD COLUMN IF NOT EXISTS show_email BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS show_phone BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS show_website BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS show_linkedin BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS show_bio BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS show_company BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS allow_vcf_download BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_business_card_theme,
    ADD CONSTRAINT chk_business_card_theme CHECK (
        card_theme IN ('navy', 'electric_blue', 'slate', 'light')
    );

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_business_accent_color,
    ADD CONSTRAINT chk_business_accent_color CHECK (
        accent_color ~ '^#[0-9A-Fa-f]{6}$'
    );

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_business_layout_style,
    ADD CONSTRAINT chk_business_layout_style CHECK (
        layout_style IN ('modern', 'classic', 'minimal')
    );

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_business_font_style,
    ADD CONSTRAINT chk_business_font_style CHECK (
        font_style IN ('modern_sans', 'classic_serif', 'mono_tech')
    );

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_public_slug_format,
    ADD CONSTRAINT chk_public_slug_format CHECK (
        public_slug IS NULL OR public_slug ~ '^[a-z0-9][a-z0-9-]{2,48}[a-z0-9]$'
    );

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_public_requires_slug,
    ADD CONSTRAINT chk_public_requires_slug CHECK (
        (is_public = FALSE) OR (public_slug IS NOT NULL)
    );

CREATE UNIQUE INDEX IF NOT EXISTS idx_business_profiles_public_slug
    ON public.business_profiles(LOWER(public_slug))
    WHERE public_slug IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_business_profiles_public_lookup
    ON public.business_profiles(LOWER(public_slug))
    WHERE public_slug IS NOT NULL AND is_public = TRUE;
