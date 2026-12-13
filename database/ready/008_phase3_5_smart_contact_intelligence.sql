-- =============================================================================
-- SmartConnect AI - Migration 008: Phase 3.5 Smart Contact Intelligence
-- Adds contact categories, AI enrichment metadata, full-text search indexing,
-- and a private RLS-enforced contact_interactions history table.
-- Backward-compatible with Migrations 001-007.
-- =============================================================================

-- 1. Extend saved_contacts with category, enrichment metadata & search vector
ALTER TABLE public.saved_contacts
    ADD COLUMN IF NOT EXISTS category TEXT,
    ADD COLUMN IF NOT EXISTS enrichment_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS search_tsv TSVECTOR;

ALTER TABLE public.saved_contacts
    DROP CONSTRAINT IF EXISTS chk_saved_contacts_category,
    ADD CONSTRAINT chk_saved_contacts_category CHECK (
        category IS NULL
        OR category IN (
            'Clients',
            'Investors',
            'Developers',
            'Colleagues',
            'Suppliers',
            'Friends'
        )
    );

-- Keep full-text search index current on insert/update without IMMUTABLE array limitations
CREATE OR REPLACE FUNCTION public.set_saved_contacts_search_tsv()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    NEW.search_tsv := to_tsvector(
        'simple',
        concat_ws(
            ' ',
            COALESCE(NEW.full_name, ''),
            COALESCE(NEW.job_title, ''),
            COALESCE(NEW.company_name, ''),
            COALESCE(NEW.primary_email, ''),
            COALESCE(NEW.primary_phone, ''),
            COALESCE(NEW.category, ''),
            array_to_string(COALESCE(NEW.emails, '{}'::text[]), ' '),
            array_to_string(COALESCE(NEW.phones, '{}'::text[]), ' '),
            array_to_string(COALESCE(NEW.normalized_phones, '{}'::text[]), ' '),
            array_to_string(COALESCE(NEW.tags, '{}'::text[]), ' ')
        )
    );
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_saved_contacts_search_tsv ON public.saved_contacts;
CREATE TRIGGER trg_saved_contacts_search_tsv
    BEFORE INSERT OR UPDATE ON public.saved_contacts
    FOR EACH ROW EXECUTE FUNCTION public.set_saved_contacts_search_tsv();

-- Backfill search_tsv for pre-existing contacts safely
UPDATE public.saved_contacts
SET search_tsv = to_tsvector(
    'simple',
    concat_ws(
        ' ',
        COALESCE(full_name, ''),
        COALESCE(job_title, ''),
        COALESCE(company_name, ''),
        COALESCE(primary_email, ''),
        COALESCE(primary_phone, ''),
        COALESCE(category, ''),
        array_to_string(COALESCE(emails, '{}'::text[]), ' '),
        array_to_string(COALESCE(phones, '{}'::text[]), ' '),
        array_to_string(COALESCE(normalized_phones, '{}'::text[]), ' '),
        array_to_string(COALESCE(tags, '{}'::text[]), ' ')
    )
)
WHERE search_tsv IS NULL;

-- High-volume search, sorting & category filter indexes
CREATE INDEX IF NOT EXISTS idx_saved_contacts_user_category
    ON public.saved_contacts(user_id, category)
    WHERE category IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_saved_contacts_user_full_name
    ON public.saved_contacts(user_id, full_name);

CREATE INDEX IF NOT EXISTS idx_saved_contacts_user_updated_desc
    ON public.saved_contacts(user_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_saved_contacts_search_tsv
    ON public.saved_contacts USING GIN(search_tsv);

-- 2. Private Contact Interaction History (meetings, calls, follow-ups)
CREATE TABLE IF NOT EXISTS public.contact_interactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES public.saved_contacts(id) ON DELETE CASCADE,
    interaction_type TEXT NOT NULL DEFAULT 'meeting' CHECK (
        interaction_type IN (
            'meeting',
            'call',
            'email',
            'conference',
            'coffee',
            'follow_up',
            'other'
        )
    ),
    interaction_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    location TEXT,
    notes TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_contact_interactions_user_contact_date
    ON public.contact_interactions(user_id, contact_id, interaction_date DESC);

CREATE INDEX IF NOT EXISTS idx_contact_interactions_user_date
    ON public.contact_interactions(user_id, interaction_date DESC);

DROP TRIGGER IF EXISTS trg_contact_interactions_updated_at ON public.contact_interactions;
CREATE TRIGGER trg_contact_interactions_updated_at
    BEFORE UPDATE ON public.contact_interactions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Strict Row Level Security: interactions remain private to the owner
ALTER TABLE public.contact_interactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contact_interactions FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.contact_interactions FROM PUBLIC;
REVOKE ALL ON TABLE public.contact_interactions FROM anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.contact_interactions TO authenticated;

DROP POLICY IF EXISTS "contact_interactions_select_own" ON public.contact_interactions;
CREATE POLICY "contact_interactions_select_own"
    ON public.contact_interactions FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

DROP POLICY IF EXISTS "contact_interactions_insert_own" ON public.contact_interactions;
CREATE POLICY "contact_interactions_insert_own"
    ON public.contact_interactions FOR INSERT
    TO authenticated
    WITH CHECK (
        user_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM public.saved_contacts sc
            WHERE sc.id = contact_id
              AND sc.user_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "contact_interactions_update_own" ON public.contact_interactions;
CREATE POLICY "contact_interactions_update_own"
    ON public.contact_interactions FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (
        user_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM public.saved_contacts sc
            WHERE sc.id = contact_id
              AND sc.user_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "contact_interactions_delete_own" ON public.contact_interactions;
CREATE POLICY "contact_interactions_delete_own"
    ON public.contact_interactions FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());
