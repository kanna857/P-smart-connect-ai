-- =============================================================================
-- SmartConnect AI - Migration 007: Phase 3.3 Verified Contact Vault & Privacy
-- Extends saved_contacts with multi-value fields, scan references,
-- normalized duplicate keys, VCF privacy controls, and strict RLS ownership.
-- =============================================================================

ALTER TABLE public.saved_contacts
    ADD COLUMN IF NOT EXISTS scanned_card_id UUID REFERENCES public.scanned_cards(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS first_name TEXT,
    ADD COLUMN IF NOT EXISTS last_name TEXT,
    ADD COLUMN IF NOT EXISTS company_tagline TEXT,
    ADD COLUMN IF NOT EXISTS emails TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS phones TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS normalized_emails TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS normalized_phones TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS websites TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS linkedin_url TEXT,
    ADD COLUMN IF NOT EXISTS social_links TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS native_contact_id TEXT,
    ADD COLUMN IF NOT EXISTS confirmed_fields JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS share_email_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS share_phone_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS share_company_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS share_address_in_vcf BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS share_notes_in_vcf BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS idx_saved_contacts_scanned_card_id
    ON public.saved_contacts(scanned_card_id);

CREATE INDEX IF NOT EXISTS idx_saved_contacts_norm_emails
    ON public.saved_contacts USING GIN(normalized_emails);

CREATE INDEX IF NOT EXISTS idx_saved_contacts_norm_phones
    ON public.saved_contacts USING GIN(normalized_phones);

CREATE INDEX IF NOT EXISTS idx_saved_contacts_user_created_desc
    ON public.saved_contacts(user_id, created_at DESC);

-- Prevent accidental duplicate saves pointing to the same extracted contact record
CREATE UNIQUE INDEX IF NOT EXISTS idx_saved_contacts_unique_extraction
    ON public.saved_contacts(user_id, extracted_contact_id)
    WHERE extracted_contact_id IS NOT NULL;

-- Tighten RLS policies so scanned_card_id links can only reference user-owned cards
DROP POLICY IF EXISTS "saved_contacts_insert_own" ON public.saved_contacts;
CREATE POLICY "saved_contacts_insert_own"
    ON public.saved_contacts FOR INSERT
    TO authenticated
    WITH CHECK (
        user_id = auth.uid()
        AND (
            extracted_contact_id IS NULL
            OR EXISTS (
                SELECT 1 FROM public.extracted_contacts ec
                WHERE ec.id = extracted_contact_id AND ec.user_id = auth.uid()
            )
        )
        AND (
            scanned_card_id IS NULL
            OR EXISTS (
                SELECT 1 FROM public.scanned_cards sc
                WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()
            )
        )
    );

DROP POLICY IF EXISTS "saved_contacts_update_own" ON public.saved_contacts;
CREATE POLICY "saved_contacts_update_own"
    ON public.saved_contacts FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (
        user_id = auth.uid()
        AND (
            extracted_contact_id IS NULL
            OR EXISTS (
                SELECT 1 FROM public.extracted_contacts ec
                WHERE ec.id = extracted_contact_id AND ec.user_id = auth.uid()
            )
        )
        AND (
            scanned_card_id IS NULL
            OR EXISTS (
                SELECT 1 FROM public.scanned_cards sc
                WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()
            )
        )
    );
