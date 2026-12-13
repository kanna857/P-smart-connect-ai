-- =============================================================================
-- SmartConnect AI - Migration 004: Privacy-Masked Public Profile RPC & Storage
-- Security Rule: Public callers NEVER receive user_id, account email, or any
-- business profile field disabled via show_* privacy flags.
-- =============================================================================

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

-- -----------------------------------------------------------------------------
-- Supabase Storage bucket & RLS for user avatar uploads (user-scoped folders)
-- -----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'avatars',
    'avatars',
    TRUE,
    5242880,
    ARRAY['image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- Keep the bucket public for direct avatar object URLs, while dropping broad
-- storage.objects SELECT policy to block anonymous bucket listing/enumeration.
DROP POLICY IF EXISTS "avatars_public_read" ON storage.objects;

DROP POLICY IF EXISTS "avatars_user_insert" ON storage.objects;
CREATE POLICY "avatars_user_insert"
    ON storage.objects FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "avatars_user_update" ON storage.objects;
CREATE POLICY "avatars_user_update"
    ON storage.objects FOR UPDATE
    TO authenticated
    USING (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    )
    WITH CHECK (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "avatars_user_delete" ON storage.objects;
CREATE POLICY "avatars_user_delete"
    ON storage.objects FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );
