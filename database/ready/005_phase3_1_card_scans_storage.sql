-- =============================================================================
-- SmartConnect AI - Migration 005: Phase 3.1 Card Scans & Private Storage Bucket
-- Security Rule: Scanned card images are strictly PRIVATE (public = FALSE) and
-- scoped to the authenticated owner's folder (`{auth.uid()}/{scan_id}/...`).
-- =============================================================================

ALTER TABLE public.scanned_cards
    ADD COLUMN IF NOT EXISTS back_storage_path TEXT,
    ADD COLUMN IF NOT EXISTS back_mime_type TEXT,
    ADD COLUMN IF NOT EXISTS back_file_size_bytes INTEGER,
    ADD COLUMN IF NOT EXISTS capture_source TEXT NOT NULL DEFAULT 'camera',
    ADD COLUMN IF NOT EXISTS front_width_px INTEGER,
    ADD COLUMN IF NOT EXISTS front_height_px INTEGER,
    ADD COLUMN IF NOT EXISTS back_width_px INTEGER,
    ADD COLUMN IF NOT EXISTS back_height_px INTEGER;

ALTER TABLE public.scanned_cards
    DROP CONSTRAINT IF EXISTS chk_scanned_cards_front_mime,
    ADD CONSTRAINT chk_scanned_cards_front_mime CHECK (
        mime_type IN ('image/jpeg', 'image/png')
    );

ALTER TABLE public.scanned_cards
    DROP CONSTRAINT IF EXISTS chk_scanned_cards_back_mime,
    ADD CONSTRAINT chk_scanned_cards_back_mime CHECK (
        back_mime_type IS NULL OR back_mime_type IN ('image/jpeg', 'image/png')
    );

ALTER TABLE public.scanned_cards
    DROP CONSTRAINT IF EXISTS chk_scanned_cards_back_size,
    ADD CONSTRAINT chk_scanned_cards_back_size CHECK (
        back_file_size_bytes IS NULL OR (back_file_size_bytes > 0 AND back_file_size_bytes <= 10485760)
    );

ALTER TABLE public.scanned_cards
    DROP CONSTRAINT IF EXISTS chk_scanned_cards_capture_source,
    ADD CONSTRAINT chk_scanned_cards_capture_source CHECK (
        capture_source IN ('camera', 'gallery', 'mixed')
    );

-- -----------------------------------------------------------------------------
-- Private Supabase Storage bucket for scanned business card originals
-- -----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'scanned-cards',
    'scanned-cards',
    FALSE,
    10485760,
    ARRAY['image/jpeg', 'image/png']
)
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

DROP POLICY IF EXISTS "scanned_cards_storage_select_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_select_own"
    ON storage.objects FOR SELECT
    TO authenticated
    USING (
        bucket_id = 'scanned-cards'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "scanned_cards_storage_insert_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_insert_own"
    ON storage.objects FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'scanned-cards'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "scanned_cards_storage_update_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_update_own"
    ON storage.objects FOR UPDATE
    TO authenticated
    USING (
        bucket_id = 'scanned-cards'
        AND (storage.foldername(name))[1] = auth.uid()::text
    )
    WITH CHECK (
        bucket_id = 'scanned-cards'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "scanned_cards_storage_delete_own" ON storage.objects;
CREATE POLICY "scanned_cards_storage_delete_own"
    ON storage.objects FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'scanned-cards'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );
