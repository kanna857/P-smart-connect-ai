-- =============================================================================
-- SmartConnect AI - Canonical Database Schema Snapshot (Phase 1)
-- Combines migrations 001_initial_schema.sql and 002_rls_policies.sql
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

-- 1. users
CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT UNIQUE,
    account_status TEXT NOT NULL DEFAULT 'active'
        CHECK (account_status IN ('active', 'suspended', 'deleted')),
    role TEXT NOT NULL DEFAULT 'user'
        CHECK (role IN ('user', 'admin')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON public.users
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2. user_profiles (references auth.users(id) directly for Supabase Auth alignment)
CREATE TABLE IF NOT EXISTS public.user_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT,
    avatar_url TEXT,
    phone TEXT,
    bio TEXT,
    locale TEXT NOT NULL DEFAULT 'en',
    timezone TEXT NOT NULL DEFAULT 'UTC',
    device_contacts_consent BOOLEAN NOT NULL DEFAULT FALSE,
    device_contacts_consent_at TIMESTAMPTZ,
    onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    onboarding_step TEXT NOT NULL DEFAULT 'welcome'
        CHECK (onboarding_step IN ('welcome', 'profile', 'business_card', 'privacy', 'completed')),
    onboarding_completed_at TIMESTAMPTZ,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    analytics_consent BOOLEAN NOT NULL DEFAULT FALSE,
    profile_visibility_default TEXT NOT NULL DEFAULT 'private'
        CHECK (profile_visibility_default IN ('private', 'public')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_consent_timestamp CHECK (
        (device_contacts_consent = FALSE) OR (device_contacts_consent_at IS NOT NULL)
    ),
    CONSTRAINT chk_onboarding_completed_at CHECK (
        (onboarding_completed = FALSE) OR (onboarding_completed_at IS NOT NULL)
    )
);

CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.users (id, email)
    VALUES (NEW.id, NULLIF(NEW.email, ''))
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.user_profiles (user_id, full_name)
    VALUES (NEW.id, NEW.raw_user_meta_data ->> 'full_name')
    ON CONFLICT (user_id) DO NOTHING;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_auth_user();

REVOKE ALL ON FUNCTION public.handle_new_auth_user() FROM PUBLIC;

CREATE INDEX IF NOT EXISTS idx_user_profiles_user_id ON public.user_profiles(user_id);

CREATE TRIGGER trg_user_profiles_updated_at
    BEFORE UPDATE ON public.user_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3. business_profiles
CREATE TABLE IF NOT EXISTS public.business_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    profile_label TEXT NOT NULL DEFAULT 'Primary',
    display_name TEXT NOT NULL,
    job_title TEXT,
    company_name TEXT,
    department TEXT,
    office_location TEXT,
    work_email TEXT,
    work_phone TEXT,
    website_url TEXT,
    linkedin_url TEXT,
    bio TEXT,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    public_slug TEXT,
    is_public BOOLEAN NOT NULL DEFAULT FALSE,
    card_theme TEXT NOT NULL DEFAULT 'navy'
        CHECK (card_theme IN ('navy', 'electric_blue', 'slate', 'light')),
    accent_color TEXT NOT NULL DEFAULT '#2563EB'
        CHECK (accent_color ~ '^#[0-9A-Fa-f]{6}$'),
    layout_style TEXT NOT NULL DEFAULT 'modern'
        CHECK (layout_style IN ('modern', 'classic', 'minimal')),
    font_style TEXT NOT NULL DEFAULT 'modern_sans'
        CHECK (font_style IN ('modern_sans', 'classic_serif', 'mono_tech')),
    brand_tagline TEXT,
    logo_url TEXT,
    show_email BOOLEAN NOT NULL DEFAULT TRUE,
    show_phone BOOLEAN NOT NULL DEFAULT TRUE,
    show_website BOOLEAN NOT NULL DEFAULT TRUE,
    show_linkedin BOOLEAN NOT NULL DEFAULT TRUE,
    show_bio BOOLEAN NOT NULL DEFAULT TRUE,
    show_company BOOLEAN NOT NULL DEFAULT TRUE,
    allow_vcf_download BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_public_slug_format CHECK (
        public_slug IS NULL OR public_slug ~ '^[a-z0-9][a-z0-9-]{2,48}[a-z0-9]$'
    ),
    CONSTRAINT chk_public_requires_slug CHECK (
        (is_public = FALSE) OR (public_slug IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_business_profiles_user_id ON public.business_profiles(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_business_profiles_one_default
    ON public.business_profiles(user_id)
    WHERE is_default = TRUE;
CREATE UNIQUE INDEX IF NOT EXISTS idx_business_profiles_public_slug
    ON public.business_profiles(LOWER(public_slug))
    WHERE public_slug IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_business_profiles_public_lookup
    ON public.business_profiles(LOWER(public_slug))
    WHERE public_slug IS NOT NULL AND is_public = TRUE;

CREATE TRIGGER trg_business_profiles_updated_at
    BEFORE UPDATE ON public.business_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4. scanned_cards
CREATE TABLE IF NOT EXISTS public.scanned_cards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    storage_bucket TEXT NOT NULL DEFAULT 'scanned-cards',
    storage_path TEXT NOT NULL,
    mime_type TEXT NOT NULL DEFAULT 'image/jpeg'
        CHECK (mime_type IN ('image/jpeg', 'image/png')),
    file_size_bytes INTEGER CHECK (file_size_bytes IS NULL OR (file_size_bytes > 0 AND file_size_bytes <= 10485760)),
    back_storage_path TEXT,
    back_mime_type TEXT CHECK (back_mime_type IS NULL OR back_mime_type IN ('image/jpeg', 'image/png')),
    back_file_size_bytes INTEGER CHECK (back_file_size_bytes IS NULL OR (back_file_size_bytes > 0 AND back_file_size_bytes <= 10485760)),
    capture_source TEXT NOT NULL DEFAULT 'camera'
        CHECK (capture_source IN ('camera', 'gallery', 'mixed')),
    front_width_px INTEGER,
    front_height_px INTEGER,
    back_width_px INTEGER,
    back_height_px INTEGER,
    image_sha256 TEXT,
    back_image_sha256 TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    last_processed_at TIMESTAMPTZ,
    processing_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (processing_status IN ('pending', 'processing', 'completed', 'failed')),
    ocr_provider TEXT,
    ai_provider TEXT,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_scanned_cards_user_id_created
    ON public.scanned_cards(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scanned_cards_status
    ON public.scanned_cards(processing_status);

CREATE TRIGGER trg_scanned_cards_updated_at
    BEFORE UPDATE ON public.scanned_cards
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 5. extracted_contacts
CREATE TABLE IF NOT EXISTS public.extracted_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    scanned_card_id UUID NOT NULL UNIQUE REFERENCES public.scanned_cards(id) ON DELETE CASCADE,
    full_name TEXT,
    first_name TEXT,
    last_name TEXT,
    job_title TEXT,
    company_name TEXT,
    emails JSONB NOT NULL DEFAULT '[]'::jsonb,
    phones JSONB NOT NULL DEFAULT '[]'::jsonb,
    websites JSONB NOT NULL DEFAULT '[]'::jsonb,
    address TEXT,
    linkedin_url TEXT,
    social_links JSONB NOT NULL DEFAULT '[]'::jsonb,
    company_tagline TEXT,
    additional_info JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_ocr_text TEXT,
    ocr_blocks JSONB NOT NULL DEFAULT '[]'::jsonb,
    ocr_warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
    validation_issues JSONB NOT NULL DEFAULT '[]'::jsonb,
    conflicts JSONB NOT NULL DEFAULT '[]'::jsonb,
    field_confidence JSONB NOT NULL DEFAULT '{}'::jsonb,
    overall_confidence NUMERIC(4, 3) CHECK (
        overall_confidence IS NULL OR (overall_confidence >= 0.0 AND overall_confidence <= 1.0)
    ),
    overall_confidence_level TEXT NOT NULL DEFAULT 'low'
        CHECK (overall_confidence_level IN ('high', 'medium', 'low')),
    ocr_provider TEXT,
    extraction_provider TEXT,
    review_status TEXT NOT NULL DEFAULT 'unreviewed'
        CHECK (review_status IN ('unreviewed', 'confirmed', 'discarded')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_extracted_contacts_user_id
    ON public.extracted_contacts(user_id);
CREATE INDEX IF NOT EXISTS idx_extracted_contacts_card_id
    ON public.extracted_contacts(scanned_card_id);

CREATE TRIGGER trg_extracted_contacts_updated_at
    BEFORE UPDATE ON public.extracted_contacts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6. saved_contacts
CREATE TABLE IF NOT EXISTS public.saved_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    extracted_contact_id UUID REFERENCES public.extracted_contacts(id) ON DELETE SET NULL,
    scanned_card_id UUID REFERENCES public.scanned_cards(id) ON DELETE SET NULL,
    full_name TEXT NOT NULL,
    first_name TEXT,
    last_name TEXT,
    job_title TEXT,
    company_name TEXT,
    company_tagline TEXT,
    primary_email TEXT,
    primary_phone TEXT,
    emails TEXT[] NOT NULL DEFAULT '{}',
    phones TEXT[] NOT NULL DEFAULT '{}',
    normalized_emails TEXT[] NOT NULL DEFAULT '{}',
    normalized_phones TEXT[] NOT NULL DEFAULT '{}',
    website_url TEXT,
    websites TEXT[] NOT NULL DEFAULT '{}',
    address TEXT,
    linkedin_url TEXT,
    social_links TEXT[] NOT NULL DEFAULT '{}',
    notes TEXT,
    tags TEXT[] NOT NULL DEFAULT '{}',
    source TEXT NOT NULL DEFAULT 'card_scan'
        CHECK (source IN ('card_scan', 'manual_entry', 'exchange')),
    native_contact_id TEXT,
    confirmed_fields JSONB NOT NULL DEFAULT '{}'::jsonb,
    share_email_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    share_phone_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    share_company_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    share_address_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    share_notes_in_vcf BOOLEAN NOT NULL DEFAULT FALSE,
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_saved_contacts_user_id_name
    ON public.saved_contacts(user_id, full_name);
CREATE INDEX IF NOT EXISTS idx_saved_contacts_user_id_company
    ON public.saved_contacts(user_id, company_name);
CREATE INDEX IF NOT EXISTS idx_saved_contacts_tags
    ON public.saved_contacts USING GIN(tags);
CREATE INDEX IF NOT EXISTS idx_saved_contacts_scanned_card_id
    ON public.saved_contacts(scanned_card_id);
CREATE INDEX IF NOT EXISTS idx_saved_contacts_norm_emails
    ON public.saved_contacts USING GIN(normalized_emails);
CREATE INDEX IF NOT EXISTS idx_saved_contacts_norm_phones
    ON public.saved_contacts USING GIN(normalized_phones);
CREATE INDEX IF NOT EXISTS idx_saved_contacts_user_created_desc
    ON public.saved_contacts(user_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_saved_contacts_unique_extraction
    ON public.saved_contacts(user_id, extracted_contact_id)
    WHERE extracted_contact_id IS NOT NULL;

CREATE TRIGGER trg_saved_contacts_updated_at
    BEFORE UPDATE ON public.saved_contacts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 7. scan_history
CREATE TABLE IF NOT EXISTS public.scan_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    scanned_card_id UUID NOT NULL REFERENCES public.scanned_cards(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL
        CHECK (event_type IN ('uploaded', 'ocr_started', 'ai_extracted', 'confirmed', 'failed', 'deleted')),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_scan_history_user_id_created
    ON public.scan_history(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scan_history_card_id
    ON public.scan_history(scanned_card_id);

CREATE TRIGGER trg_scan_history_updated_at
    BEFORE UPDATE ON public.scan_history
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.users (id, email)
SELECT id, NULLIF(email, '')
FROM auth.users
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.user_profiles (user_id, full_name)
SELECT id, raw_user_meta_data ->> 'full_name'
FROM auth.users
ON CONFLICT (user_id) DO NOTHING;

-- Row Level Security (RLS)
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.business_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scanned_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.extracted_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scan_history ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.users FORCE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles FORCE ROW LEVEL SECURITY;
ALTER TABLE public.business_profiles FORCE ROW LEVEL SECURITY;
ALTER TABLE public.scanned_cards FORCE ROW LEVEL SECURITY;
ALTER TABLE public.extracted_contacts FORCE ROW LEVEL SECURITY;
ALTER TABLE public.saved_contacts FORCE ROW LEVEL SECURITY;
ALTER TABLE public.scan_history FORCE ROW LEVEL SECURITY;

REVOKE ALL ON public.users FROM anon;
REVOKE ALL ON public.user_profiles FROM anon;
REVOKE ALL ON public.business_profiles FROM anon;
REVOKE ALL ON public.scanned_cards FROM anon;
REVOKE ALL ON public.extracted_contacts FROM anon;
REVOKE ALL ON public.saved_contacts FROM anon;
REVOKE ALL ON public.scan_history FROM anon;

CREATE POLICY "users_select_own" ON public.users FOR SELECT TO authenticated USING (id = auth.uid());

CREATE POLICY "user_profiles_select_own" ON public.user_profiles FOR SELECT TO authenticated USING (user_id = auth.uid());
CREATE POLICY "user_profiles_insert_own" ON public.user_profiles FOR INSERT TO authenticated WITH CHECK (user_id = auth.uid());
CREATE POLICY "user_profiles_update_own" ON public.user_profiles FOR UPDATE TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());
CREATE POLICY "user_profiles_delete_own" ON public.user_profiles FOR DELETE TO authenticated USING (user_id = auth.uid());

CREATE POLICY "business_profiles_select_own" ON public.business_profiles FOR SELECT TO authenticated USING (user_id = auth.uid());
CREATE POLICY "business_profiles_insert_own" ON public.business_profiles FOR INSERT TO authenticated WITH CHECK (user_id = auth.uid());
CREATE POLICY "business_profiles_update_own" ON public.business_profiles FOR UPDATE TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());
CREATE POLICY "business_profiles_delete_own" ON public.business_profiles FOR DELETE TO authenticated USING (user_id = auth.uid());

CREATE POLICY "scanned_cards_select_own" ON public.scanned_cards FOR SELECT TO authenticated USING (user_id = auth.uid());
CREATE POLICY "scanned_cards_insert_own" ON public.scanned_cards FOR INSERT TO authenticated WITH CHECK (user_id = auth.uid());
CREATE POLICY "scanned_cards_update_own" ON public.scanned_cards FOR UPDATE TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());
CREATE POLICY "scanned_cards_delete_own" ON public.scanned_cards FOR DELETE TO authenticated USING (user_id = auth.uid());

CREATE POLICY "extracted_contacts_select_own" ON public.extracted_contacts FOR SELECT TO authenticated USING (user_id = auth.uid());
CREATE POLICY "extracted_contacts_insert_own" ON public.extracted_contacts FOR INSERT TO authenticated WITH CHECK (user_id = auth.uid() AND EXISTS (SELECT 1 FROM public.scanned_cards sc WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()));
CREATE POLICY "extracted_contacts_update_own" ON public.extracted_contacts FOR UPDATE TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid() AND EXISTS (SELECT 1 FROM public.scanned_cards sc WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()));
CREATE POLICY "extracted_contacts_delete_own" ON public.extracted_contacts FOR DELETE TO authenticated USING (user_id = auth.uid());

CREATE POLICY "saved_contacts_select_own" ON public.saved_contacts FOR SELECT TO authenticated USING (user_id = auth.uid());
CREATE POLICY "saved_contacts_insert_own" ON public.saved_contacts FOR INSERT TO authenticated WITH CHECK (user_id = auth.uid() AND (extracted_contact_id IS NULL OR EXISTS (SELECT 1 FROM public.extracted_contacts ec WHERE ec.id = extracted_contact_id AND ec.user_id = auth.uid())));
CREATE POLICY "saved_contacts_update_own" ON public.saved_contacts FOR UPDATE TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid() AND (extracted_contact_id IS NULL OR EXISTS (SELECT 1 FROM public.extracted_contacts ec WHERE ec.id = extracted_contact_id AND ec.user_id = auth.uid())));
CREATE POLICY "saved_contacts_delete_own" ON public.saved_contacts FOR DELETE TO authenticated USING (user_id = auth.uid());

CREATE POLICY "scan_history_select_own" ON public.scan_history FOR SELECT TO authenticated USING (user_id = auth.uid());
CREATE POLICY "scan_history_insert_own" ON public.scan_history FOR INSERT TO authenticated WITH CHECK (user_id = auth.uid() AND EXISTS (SELECT 1 FROM public.scanned_cards sc WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()));

DROP FUNCTION IF EXISTS public.get_public_business_profile(TEXT);

CREATE OR REPLACE FUNCTION public.get_public_business_profile(p_slug TEXT)
RETURNS TABLE (
    id UUID,
    public_slug TEXT,
    display_name TEXT,
    job_title TEXT,
    company_name TEXT,
    department TEXT,
    office_location TEXT,
    work_email TEXT,
    work_phone TEXT,
    website_url TEXT,
    linkedin_url TEXT,
    bio TEXT,
    card_theme TEXT,
    accent_color TEXT,
    layout_style TEXT,
    font_style TEXT,
    brand_tagline TEXT,
    logo_url TEXT,
    allow_vcf_download BOOLEAN,
    updated_at TIMESTAMPTZ
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT
        bp.id,
        bp.public_slug,
        bp.display_name,
        bp.job_title,
        CASE WHEN bp.show_company THEN bp.company_name ELSE NULL END AS company_name,
        CASE WHEN bp.show_company THEN bp.department ELSE NULL END AS department,
        CASE WHEN bp.show_company THEN bp.office_location ELSE NULL END AS office_location,
        CASE WHEN bp.show_email THEN bp.work_email ELSE NULL END AS work_email,
        CASE WHEN bp.show_phone THEN bp.work_phone ELSE NULL END AS work_phone,
        CASE WHEN bp.show_website THEN bp.website_url ELSE NULL END AS website_url,
        CASE WHEN bp.show_linkedin THEN bp.linkedin_url ELSE NULL END AS linkedin_url,
        CASE WHEN bp.show_bio THEN bp.bio ELSE NULL END AS bio,
        bp.card_theme,
        bp.accent_color,
        bp.layout_style,
        bp.font_style,
        CASE WHEN bp.show_company THEN bp.brand_tagline ELSE NULL END AS brand_tagline,
        CASE WHEN bp.show_company THEN bp.logo_url ELSE NULL END AS logo_url,
        bp.allow_vcf_download,
        bp.updated_at
    FROM public.business_profiles bp
    WHERE bp.is_public = TRUE
      AND bp.public_slug IS NOT NULL
      AND LOWER(bp.public_slug) = LOWER(TRIM(p_slug))
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION public.get_public_business_profile(TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.get_public_business_profile(TEXT) TO anon, authenticated;

-- Avatars storage bucket & user-scoped RLS
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES ('avatars', 'avatars', TRUE, 5242880, ARRAY['image/jpeg', 'image/png', 'image/webp'])
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

DROP POLICY IF EXISTS "avatars_public_read" ON storage.objects;
CREATE POLICY "avatars_public_read" ON storage.objects FOR SELECT USING (bucket_id = 'avatars');
DROP POLICY IF EXISTS "avatars_user_insert" ON storage.objects;
CREATE POLICY "avatars_user_insert" ON storage.objects FOR INSERT TO authenticated WITH CHECK (bucket_id = 'avatars' AND (storage.foldername(name))[1] = auth.uid()::text);
DROP POLICY IF EXISTS "avatars_user_update" ON storage.objects;
CREATE POLICY "avatars_user_update" ON storage.objects FOR UPDATE TO authenticated USING (bucket_id = 'avatars' AND (storage.foldername(name))[1] = auth.uid()::text) WITH CHECK (bucket_id = 'avatars' AND (storage.foldername(name))[1] = auth.uid()::text);
DROP POLICY IF EXISTS "avatars_user_delete" ON storage.objects;
CREATE POLICY "avatars_user_delete" ON storage.objects FOR DELETE TO authenticated USING (bucket_id = 'avatars' AND (storage.foldername(name))[1] = auth.uid()::text);

-- Scanned cards private storage bucket & user-scoped RLS
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES ('scanned-cards', 'scanned-cards', FALSE, 10485760, ARRAY['image/jpeg', 'image/png'])
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

DROP POLICY IF EXISTS "scanned_cards_storage_select_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_select_own" ON storage.objects FOR SELECT TO authenticated USING (bucket_id = 'scanned-cards' AND (storage.foldername(name))[1] = auth.uid()::text);
DROP POLICY IF EXISTS "scanned_cards_storage_insert_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_insert_own" ON storage.objects FOR INSERT TO authenticated WITH CHECK (bucket_id = 'scanned-cards' AND (storage.foldername(name))[1] = auth.uid()::text);
DROP POLICY IF EXISTS "scanned_cards_storage_update_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_update_own" ON storage.objects FOR UPDATE TO authenticated USING (bucket_id = 'scanned-cards' AND (storage.foldername(name))[1] = auth.uid()::text) WITH CHECK (bucket_id = 'scanned-cards' AND (storage.foldername(name))[1] = auth.uid()::text);
DROP POLICY IF EXISTS "scanned_cards_storage_delete_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_delete_own" ON storage.objects FOR DELETE TO authenticated USING (bucket_id = 'scanned-cards' AND (storage.foldername(name))[1] = auth.uid()::text);
