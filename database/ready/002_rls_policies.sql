-- =============================================================================
-- SmartConnect AI - Migration 002: Row Level Security (RLS) Policies
-- Security Rule: Private contact records are NEVER publicly accessible.
-- All tables enforce user ownership via auth.uid().
-- =============================================================================

-- Enable RLS on all application tables
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.business_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scanned_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.extracted_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scan_history ENABLE ROW LEVEL SECURITY;

-- Force RLS even for table owners where appropriate (service_role still bypasses in Supabase)
ALTER TABLE public.users FORCE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles FORCE ROW LEVEL SECURITY;
ALTER TABLE public.business_profiles FORCE ROW LEVEL SECURITY;
ALTER TABLE public.scanned_cards FORCE ROW LEVEL SECURITY;
ALTER TABLE public.extracted_contacts FORCE ROW LEVEL SECURITY;
ALTER TABLE public.saved_contacts FORCE ROW LEVEL SECURITY;
ALTER TABLE public.scan_history FORCE ROW LEVEL SECURITY;

-- Revoke anonymous access explicitly
REVOKE ALL ON public.users FROM anon;
REVOKE ALL ON public.user_profiles FROM anon;
REVOKE ALL ON public.business_profiles FROM anon;
REVOKE ALL ON public.scanned_cards FROM anon;
REVOKE ALL ON public.extracted_contacts FROM anon;
REVOKE ALL ON public.saved_contacts FROM anon;
REVOKE ALL ON public.scan_history FROM anon;

-- -----------------------------------------------------------------------------
-- 1. users policies
-- Note: UPDATE/INSERT/DELETE on public.users are intentionally NOT granted to
-- authenticated clients so users cannot self-escalate `role` or `account_status`.
-- User-editable fields live in public.user_profiles.
-- -----------------------------------------------------------------------------
CREATE POLICY "users_select_own"
    ON public.users FOR SELECT
    TO authenticated
    USING (id = auth.uid());

-- -----------------------------------------------------------------------------
-- 2. user_profiles policies
-- -----------------------------------------------------------------------------
CREATE POLICY "user_profiles_select_own"
    ON public.user_profiles FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "user_profiles_insert_own"
    ON public.user_profiles FOR INSERT
    TO authenticated
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "user_profiles_update_own"
    ON public.user_profiles FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "user_profiles_delete_own"
    ON public.user_profiles FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- -----------------------------------------------------------------------------
-- 3. business_profiles policies
-- -----------------------------------------------------------------------------
CREATE POLICY "business_profiles_select_own"
    ON public.business_profiles FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "business_profiles_insert_own"
    ON public.business_profiles FOR INSERT
    TO authenticated
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "business_profiles_update_own"
    ON public.business_profiles FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "business_profiles_delete_own"
    ON public.business_profiles FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- -----------------------------------------------------------------------------
-- 4. scanned_cards policies
-- -----------------------------------------------------------------------------
CREATE POLICY "scanned_cards_select_own"
    ON public.scanned_cards FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "scanned_cards_insert_own"
    ON public.scanned_cards FOR INSERT
    TO authenticated
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "scanned_cards_update_own"
    ON public.scanned_cards FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "scanned_cards_delete_own"
    ON public.scanned_cards FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- -----------------------------------------------------------------------------
-- 5. extracted_contacts policies
-- -----------------------------------------------------------------------------
CREATE POLICY "extracted_contacts_select_own"
    ON public.extracted_contacts FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "extracted_contacts_insert_own"
    ON public.extracted_contacts FOR INSERT
    TO authenticated
    WITH CHECK (
        user_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM public.scanned_cards sc
            WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()
        )
    );

CREATE POLICY "extracted_contacts_update_own"
    ON public.extracted_contacts FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (
        user_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM public.scanned_cards sc
            WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()
        )
    );

CREATE POLICY "extracted_contacts_delete_own"
    ON public.extracted_contacts FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- -----------------------------------------------------------------------------
-- 6. saved_contacts policies
-- -----------------------------------------------------------------------------
CREATE POLICY "saved_contacts_select_own"
    ON public.saved_contacts FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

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
    );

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
    );

CREATE POLICY "saved_contacts_delete_own"
    ON public.saved_contacts FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- -----------------------------------------------------------------------------
-- 7. scan_history policies
-- -----------------------------------------------------------------------------
CREATE POLICY "scan_history_select_own"
    ON public.scan_history FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "scan_history_insert_own"
    ON public.scan_history FOR INSERT
    TO authenticated
    WITH CHECK (
        user_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM public.scanned_cards sc
            WHERE sc.id = scanned_card_id AND sc.user_id = auth.uid()
        )
    );
