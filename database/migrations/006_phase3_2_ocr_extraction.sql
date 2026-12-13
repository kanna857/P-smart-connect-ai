-- =============================================================================
-- SmartConnect AI - Migration 006: Phase 3.2 OCR & Structured Extraction
-- Preserves existing RLS policies (user_id = auth.uid() & card ownership checks).
-- =============================================================================

ALTER TABLE public.scanned_cards
    ADD COLUMN IF NOT EXISTS image_sha256 TEXT,
    ADD COLUMN IF NOT EXISTS back_image_sha256 TEXT,
    ADD COLUMN IF NOT EXISTS retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    ADD COLUMN IF NOT EXISTS last_processed_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_scanned_cards_user_sha256
    ON public.scanned_cards(user_id, image_sha256)
    WHERE image_sha256 IS NOT NULL;

ALTER TABLE public.extracted_contacts
    ADD COLUMN IF NOT EXISTS linkedin_url TEXT,
    ADD COLUMN IF NOT EXISTS social_links JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS company_tagline TEXT,
    ADD COLUMN IF NOT EXISTS additional_info JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS ocr_blocks JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS ocr_warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS validation_issues JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS conflicts JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS overall_confidence_level TEXT NOT NULL DEFAULT 'low',
    ADD COLUMN IF NOT EXISTS ocr_provider TEXT,
    ADD COLUMN IF NOT EXISTS extraction_provider TEXT;

ALTER TABLE public.extracted_contacts
    DROP CONSTRAINT IF EXISTS chk_extracted_confidence_level,
    ADD CONSTRAINT chk_extracted_confidence_level CHECK (
        overall_confidence_level IN ('high', 'medium', 'low')
    );
