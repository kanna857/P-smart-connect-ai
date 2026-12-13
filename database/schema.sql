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
    locale TEXT NOT NULL DEFAULT 'en',
    timezone TEXT NOT NULL DEFAULT 'UTC',
    device_contacts_consent BOOLEAN NOT NULL DEFAULT FALSE,
    device_contacts_consent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_consent_timestamp CHECK (
        (device_contacts_consent = FALSE) OR (device_contacts_consent_at IS NOT NULL)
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
    work_email TEXT,
    work_phone TEXT,
    website_url TEXT,
    linkedin_url TEXT,
    bio TEXT,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_business_profiles_user_id ON public.business_profiles(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_business_profiles_one_default
    ON public.business_profiles(user_id)
    WHERE is_default = TRUE;

CREATE TRIGGER trg_business_profiles_updated_at
    BEFORE UPDATE ON public.business_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4. scanned_cards
CREATE TABLE IF NOT EXISTS public.scanned_cards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    storage_bucket TEXT NOT NULL DEFAULT 'scanned-cards',
    storage_path TEXT NOT NULL,
    mime_type TEXT NOT NULL DEFAULT 'image/jpeg',
    file_size_bytes INTEGER CHECK (file_size_bytes IS NULL OR file_size_bytes > 0),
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
    raw_ocr_text TEXT,
    field_confidence JSONB NOT NULL DEFAULT '{}'::jsonb,
    overall_confidence NUMERIC(4, 3) CHECK (
        overall_confidence IS NULL OR (overall_confidence >= 0.0 AND overall_confidence <= 1.0)
    ),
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
    full_name TEXT NOT NULL,
    job_title TEXT,
    company_name TEXT,
    primary_email TEXT,
    primary_phone TEXT,
    website_url TEXT,
    address TEXT,
    notes TEXT,
    tags TEXT[] NOT NULL DEFAULT '{}',
    source TEXT NOT NULL DEFAULT 'card_scan'
        CHECK (source IN ('card_scan', 'manual_entry', 'exchange')),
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
