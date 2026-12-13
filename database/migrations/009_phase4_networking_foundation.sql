-- =============================================================================
-- SmartConnect AI - Migration 009: Phase 4 Smart Networking & Discovery
-- Security Rules:
--   - Refuses self-connections & protects opposite-direction simultaneous requests
--     with partial unique index idx_connections_active_pair while permitting safe
--     re-requests after rejection or cancellation.
--   - Blocking lives exclusively in user_blocks (never inside connections.status).
--   - All new tables ENABLE and FORCE RLS with REVOKE ALL FROM PUBLIC, anon.
--   - Privacy masking is enforced consistently across discovery RPC, public card
--     RPC, and connection-visible profile RPC with pinned search_path = public.
--   - Notifications & audit logs block client spoofing/mutation via privilege separation.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Extend user_profiles (visibility options, professional details & preferences)
-- -----------------------------------------------------------------------------
ALTER TABLE public.user_profiles
    ADD COLUMN IF NOT EXISTS is_discoverable BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS headline TEXT,
    ADD COLUMN IF NOT EXISTS industry TEXT,
    ADD COLUMN IF NOT EXISTS location TEXT,
    ADD COLUMN IF NOT EXISTS skills TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS experience JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS notification_preferences JSONB NOT NULL DEFAULT
        '{"connection_requests": true, "connection_accepted": true, "connection_rejected": false, "connection_removed": true, "profile_activity": true}'::jsonb;

ALTER TABLE public.user_profiles
    DROP CONSTRAINT IF EXISTS chk_profile_visibility_default,
    ADD CONSTRAINT chk_profile_visibility_default CHECK (
        profile_visibility_default IN ('private', 'connections_only', 'public')
    );

CREATE INDEX IF NOT EXISTS idx_user_profiles_discoverable
    ON public.user_profiles(is_discoverable, profile_visibility_default)
    WHERE is_discoverable = TRUE;

CREATE INDEX IF NOT EXISTS idx_user_profiles_skills_gin
    ON public.user_profiles USING GIN(skills);

-- -----------------------------------------------------------------------------
-- 2. Extend business_profiles (3-tier visibility, discoverability & professional metadata)
-- -----------------------------------------------------------------------------
ALTER TABLE public.business_profiles
    ADD COLUMN IF NOT EXISTS visibility_scope TEXT NOT NULL DEFAULT 'private',
    ADD COLUMN IF NOT EXISTS is_discoverable BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS headline TEXT,
    ADD COLUMN IF NOT EXISTS industry TEXT,
    ADD COLUMN IF NOT EXISTS skills TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS experience_summary TEXT,
    ADD COLUMN IF NOT EXISTS show_location BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS show_skills BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS show_experience BOOLEAN NOT NULL DEFAULT TRUE;

UPDATE public.business_profiles
SET visibility_scope = CASE WHEN is_public = TRUE THEN 'public' ELSE 'private' END
WHERE visibility_scope IS NULL
   OR (is_public = TRUE AND visibility_scope <> 'public');

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_bp_visibility_scope,
    ADD CONSTRAINT chk_bp_visibility_scope CHECK (
        visibility_scope IN ('private', 'connections_only', 'public')
    );

ALTER TABLE public.business_profiles
    DROP CONSTRAINT IF EXISTS chk_bp_public_sync,
    ADD CONSTRAINT chk_bp_public_sync CHECK (
        (visibility_scope = 'public') = is_public
    );

-- Synchronize legacy is_public <-> visibility_scope transparently for Phase 2/4 callers
CREATE OR REPLACE FUNCTION public.sync_business_profile_visibility()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.visibility_scope = 'public' OR NEW.is_public = TRUE THEN
            NEW.visibility_scope := 'public';
            NEW.is_public := TRUE;
        ELSIF NEW.visibility_scope = 'connections_only' THEN
            NEW.is_public := FALSE;
        ELSE
            NEW.visibility_scope := 'private';
            NEW.is_public := FALSE;
        END IF;
    ELSE
        IF NEW.visibility_scope IS DISTINCT FROM OLD.visibility_scope THEN
            NEW.is_public := (NEW.visibility_scope = 'public');
        ELSIF NEW.is_public IS DISTINCT FROM OLD.is_public THEN
            IF NEW.is_public = TRUE THEN
                NEW.visibility_scope := 'public';
            ELSIF OLD.visibility_scope = 'public' THEN
                NEW.visibility_scope := 'private';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_sync_business_profile_visibility ON public.business_profiles;
CREATE TRIGGER trg_sync_business_profile_visibility
    BEFORE INSERT OR UPDATE ON public.business_profiles
    FOR EACH ROW EXECUTE FUNCTION public.sync_business_profile_visibility();

CREATE INDEX IF NOT EXISTS idx_business_profiles_discoverable_public
    ON public.business_profiles(is_discoverable, visibility_scope, updated_at DESC)
    WHERE is_discoverable = TRUE AND visibility_scope = 'public';

CREATE INDEX IF NOT EXISTS idx_business_profiles_skills_gin
    ON public.business_profiles USING GIN(skills);

CREATE INDEX IF NOT EXISTS idx_business_profiles_industry_lower
    ON public.business_profiles(LOWER(industry))
    WHERE industry IS NOT NULL;

-- -----------------------------------------------------------------------------
-- 3. Safety Table: user_blocks (dedicated block store, bidirectional hiding)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_blocks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    blocker_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    blocked_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_user_blocks_no_self CHECK (blocker_id <> blocked_id),
    CONSTRAINT uq_user_blocks_pair UNIQUE (blocker_id, blocked_id)
);

CREATE INDEX IF NOT EXISTS idx_user_blocks_blocker ON public.user_blocks(blocker_id);
CREATE INDEX IF NOT EXISTS idx_user_blocks_blocked ON public.user_blocks(blocked_id);

ALTER TABLE public.user_blocks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_blocks FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.user_blocks FROM PUBLIC;
REVOKE ALL ON TABLE public.user_blocks FROM anon;
GRANT SELECT, INSERT, DELETE ON TABLE public.user_blocks TO authenticated;

DROP POLICY IF EXISTS "user_blocks_select_own" ON public.user_blocks;
CREATE POLICY "user_blocks_select_own"
    ON public.user_blocks FOR SELECT
    TO authenticated
    USING (blocker_id = auth.uid());

DROP POLICY IF EXISTS "user_blocks_insert_own" ON public.user_blocks;
CREATE POLICY "user_blocks_insert_own"
    ON public.user_blocks FOR INSERT
    TO authenticated
    WITH CHECK (blocker_id = auth.uid() AND blocker_id <> blocked_id);

DROP POLICY IF EXISTS "user_blocks_delete_own" ON public.user_blocks;
CREATE POLICY "user_blocks_delete_own"
    ON public.user_blocks FOR DELETE
    TO authenticated
    USING (blocker_id = auth.uid());

CREATE OR REPLACE FUNCTION public.is_blocked_between(p_user_a UUID, p_user_b UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT CASE
        WHEN p_user_a IS NULL OR p_user_b IS NULL THEN FALSE
        ELSE EXISTS (
            SELECT 1
            FROM public.user_blocks ub
            WHERE (ub.blocker_id = p_user_a AND ub.blocked_id = p_user_b)
               OR (ub.blocker_id = p_user_b AND ub.blocked_id = p_user_a)
        )
    END;
$$;

REVOKE ALL ON FUNCTION public.is_blocked_between(UUID, UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_blocked_between(UUID, UUID) TO authenticated;

-- -----------------------------------------------------------------------------
-- 4. Networking Table: connections (safe state machine + atomic concurrency protection)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.connections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requester_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    recipient_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    shared_profile_id UUID REFERENCES public.business_profiles(id) ON DELETE SET NULL,
    recipient_shared_profile_id UUID REFERENCES public.business_profiles(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'accepted', 'rejected', 'cancelled')
    ),
    note TEXT,
    pair_key TEXT GENERATED ALWAYS AS (
        LEAST(requester_id::text, recipient_id::text)
        || ':'
        || GREATEST(requester_id::text, recipient_id::text)
    ) STORED,
    responded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_connections_no_self CHECK (requester_id <> recipient_id)
);

-- Atomic protection against duplicate or opposite-direction simultaneous pending/accepted requests,
-- while permitting safe fresh re-requests once prior requests become rejected or cancelled.
CREATE UNIQUE INDEX IF NOT EXISTS idx_connections_active_pair
    ON public.connections(pair_key)
    WHERE status IN ('pending', 'accepted');

CREATE INDEX IF NOT EXISTS idx_connections_requester_status
    ON public.connections(requester_id, status, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_connections_recipient_status
    ON public.connections(recipient_id, status, updated_at DESC);

DROP TRIGGER IF EXISTS trg_connections_updated_at ON public.connections;
CREATE TRIGGER trg_connections_updated_at
    BEFORE UPDATE ON public.connections
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Strict connection state machine and field-ownership guard
CREATE OR REPLACE FUNCTION public.enforce_connection_state_transition()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_actor UUID := auth.uid();
    v_blocker_id UUID;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF v_actor IS NULL OR v_actor <> NEW.requester_id THEN
            RAISE EXCEPTION 'Connection requests require an authenticated actor matching requester_id.';
        END IF;
        IF NEW.status <> 'pending' THEN
            RAISE EXCEPTION 'New connections must start in pending status.';
        END IF;
        IF NEW.requester_id = NEW.recipient_id THEN
            RAISE EXCEPTION 'Cannot connect to yourself.';
        END IF;
        IF NEW.recipient_shared_profile_id IS NOT NULL THEN
            RAISE EXCEPTION 'recipient_shared_profile_id must be NULL when creating a connection request.';
        END IF;
        IF NEW.shared_profile_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM public.business_profiles bp
            WHERE bp.id = NEW.shared_profile_id
              AND bp.user_id = NEW.requester_id
        ) THEN
            RAISE EXCEPTION 'shared_profile_id must belong to requester_id.';
        END IF;
        IF public.is_blocked_between(NEW.requester_id, NEW.recipient_id) THEN
            RAISE EXCEPTION 'Connection blocked by safety policy.';
        END IF;
        NEW.responded_at := NULL;
        RETURN NEW;
    END IF;

    -- Prevent identity, directional, or creation-timestamp tampering
    IF NEW.id <> OLD.id OR NEW.requester_id <> OLD.requester_id OR NEW.recipient_id <> OLD.recipient_id THEN
        RAISE EXCEPTION 'Cannot alter connection participants or identity.';
    END IF;
    IF NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'Cannot alter connection creation timestamp.';
    END IF;

    -- Terminal connection records are immutable
    IF OLD.status IN ('rejected', 'cancelled') THEN
        IF NEW.status IS DISTINCT FROM OLD.status THEN
            RAISE EXCEPTION 'Closed requests cannot transition directly; submit a new connection request.';
        END IF;
        RAISE EXCEPTION 'Closed connection records cannot be modified.';
    END IF;

    -- Protected participant-owned profile sharing fields (never bypass when auth.uid() IS NULL)
    IF NEW.shared_profile_id IS DISTINCT FROM OLD.shared_profile_id THEN
        IF v_actor IS NULL OR v_actor <> OLD.requester_id THEN
            RAISE EXCEPTION 'Only the authenticated requester can modify shared_profile_id.';
        END IF;
        IF NEW.shared_profile_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM public.business_profiles bp
            WHERE bp.id = NEW.shared_profile_id
              AND bp.user_id = OLD.requester_id
        ) THEN
            RAISE EXCEPTION 'shared_profile_id must belong to requester_id.';
        END IF;
    END IF;

    IF NEW.recipient_shared_profile_id IS DISTINCT FROM OLD.recipient_shared_profile_id THEN
        IF v_actor IS NULL OR v_actor <> OLD.recipient_id THEN
            RAISE EXCEPTION 'Only the authenticated recipient can modify recipient_shared_profile_id.';
        END IF;
        IF NEW.recipient_shared_profile_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM public.business_profiles bp
            WHERE bp.id = NEW.recipient_shared_profile_id
              AND bp.user_id = OLD.recipient_id
        ) THEN
            RAISE EXCEPTION 'recipient_shared_profile_id must belong to recipient_id.';
        END IF;
    END IF;

    -- Protected request note belongs strictly to authenticated requester while pending
    IF NEW.note IS DISTINCT FROM OLD.note THEN
        IF v_actor IS NULL OR v_actor <> OLD.requester_id THEN
            RAISE EXCEPTION 'Only the authenticated requester can modify the connection note.';
        END IF;
        IF OLD.status <> 'pending' THEN
            RAISE EXCEPTION 'Connection note cannot be edited once the request leaves pending status.';
        END IF;
    END IF;

    IF NEW.status = OLD.status THEN
        NEW.responded_at := OLD.responded_at;
        RETURN NEW;
    END IF;

    -- Intentionally permitted block-induced cleanup: active connection -> cancelled ONLY when
    -- an active user_blocks row exists and no profile-sharing or note fields were altered.
    IF OLD.status IN ('pending', 'accepted') AND NEW.status = 'cancelled' THEN
        SELECT ub.blocker_id
        INTO v_blocker_id
        FROM public.user_blocks ub
        WHERE (ub.blocker_id = OLD.requester_id AND ub.blocked_id = OLD.recipient_id)
           OR (ub.blocker_id = OLD.recipient_id AND ub.blocked_id = OLD.requester_id)
        ORDER BY ub.created_at DESC
        LIMIT 1;

        IF v_blocker_id IS NOT NULL AND (v_actor IS NULL OR v_actor = v_blocker_id) THEN
            NEW.responded_at := NOW();
            RETURN NEW;
        END IF;
    END IF;

    IF OLD.status = 'pending' AND NEW.status IN ('accepted', 'rejected') THEN
        IF v_actor IS NULL OR v_actor <> OLD.recipient_id THEN
            RAISE EXCEPTION 'Only the authenticated recipient can accept or reject a pending request.';
        END IF;
        IF NEW.status = 'accepted' AND public.is_blocked_between(OLD.requester_id, OLD.recipient_id) THEN
            RAISE EXCEPTION 'Cannot accept connection while a block exists.';
        END IF;
        NEW.responded_at := NOW();
        RETURN NEW;
    END IF;

    IF OLD.status = 'pending' AND NEW.status = 'cancelled' THEN
        IF v_actor IS NULL OR v_actor <> OLD.requester_id THEN
            RAISE EXCEPTION 'Only the authenticated requester can cancel a pending request.';
        END IF;
        NEW.responded_at := NOW();
        RETURN NEW;
    END IF;

    IF OLD.status = 'accepted' AND NEW.status = 'cancelled' THEN
        IF v_actor IS NULL OR v_actor NOT IN (OLD.requester_id, OLD.recipient_id) THEN
            RAISE EXCEPTION 'Only an authenticated connection participant can remove an accepted connection.';
        END IF;
        NEW.responded_at := NOW();
        RETURN NEW;
    END IF;

    RAISE EXCEPTION 'Invalid connection transition from % to %.', OLD.status, NEW.status;
END;
$$;

DROP TRIGGER IF EXISTS trg_enforce_connection_state ON public.connections;
CREATE TRIGGER trg_enforce_connection_state
    BEFORE INSERT OR UPDATE ON public.connections
    FOR EACH ROW EXECUTE FUNCTION public.enforce_connection_state_transition();

-- Close active pending/accepted connections via cancelled transition (preserves connection history)
CREATE OR REPLACE FUNCTION public.cleanup_connections_on_block()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_pair TEXT := LEAST(NEW.blocker_id::text, NEW.blocked_id::text)
        || ':'
        || GREATEST(NEW.blocker_id::text, NEW.blocked_id::text);
BEGIN
    UPDATE public.connections
    SET status = 'cancelled',
        responded_at = NOW()
    WHERE pair_key = v_pair
      AND status IN ('pending', 'accepted');
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_cleanup_connections_on_block ON public.user_blocks;
CREATE TRIGGER trg_cleanup_connections_on_block
    AFTER INSERT ON public.user_blocks
    FOR EACH ROW EXECUTE FUNCTION public.cleanup_connections_on_block();

ALTER TABLE public.connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.connections FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.connections FROM PUBLIC;
REVOKE ALL ON TABLE public.connections FROM anon;
GRANT SELECT, INSERT, UPDATE ON TABLE public.connections TO authenticated;

DROP POLICY IF EXISTS "connections_select_participant" ON public.connections;
CREATE POLICY "connections_select_participant"
    ON public.connections FOR SELECT
    TO authenticated
    USING (
        auth.uid() IN (requester_id, recipient_id)
        AND NOT public.is_blocked_between(requester_id, recipient_id)
    );

DROP POLICY IF EXISTS "connections_insert_requester" ON public.connections;
CREATE POLICY "connections_insert_requester"
    ON public.connections FOR INSERT
    TO authenticated
    WITH CHECK (
        requester_id = auth.uid()
        AND requester_id <> recipient_id
        AND status = 'pending'
        AND recipient_shared_profile_id IS NULL
        AND NOT public.is_blocked_between(requester_id, recipient_id)
        AND (
            shared_profile_id IS NULL
            OR EXISTS (
                SELECT 1 FROM public.business_profiles bp
                WHERE bp.id = shared_profile_id AND bp.user_id = auth.uid()
            )
        )
    );

DROP POLICY IF EXISTS "connections_update_participant" ON public.connections;
CREATE POLICY "connections_update_participant"
    ON public.connections FOR UPDATE
    TO authenticated
    USING (
        auth.uid() IN (requester_id, recipient_id)
        AND NOT public.is_blocked_between(requester_id, recipient_id)
    )
    WITH CHECK (
        auth.uid() IN (requester_id, recipient_id)
        AND NOT public.is_blocked_between(requester_id, recipient_id)
        AND (
            shared_profile_id IS NULL
            OR EXISTS (
                SELECT 1 FROM public.business_profiles bp
                WHERE bp.id = shared_profile_id AND bp.user_id = requester_id
            )
        )
        AND (
            recipient_shared_profile_id IS NULL
            OR EXISTS (
                SELECT 1 FROM public.business_profiles bp
                WHERE bp.id = recipient_shared_profile_id AND bp.user_id = recipient_id
            )
        )
    );

DROP POLICY IF EXISTS "connections_delete_participant" ON public.connections;

-- -----------------------------------------------------------------------------
-- 5. Safety Reports Table: user_reports (moderation controlled strictly via Admin RBAC)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporter_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    reported_user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    reason_category TEXT NOT NULL CHECK (
        reason_category IN (
            'spam',
            'impersonation',
            'harassment',
            'inappropriate_content',
            'fake_profile',
            'other'
        )
    ),
    details TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (
        status IN ('open', 'reviewing', 'resolved', 'dismissed')
    ),
    reviewed_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    resolution_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_user_reports_no_self CHECK (reporter_id <> reported_user_id)
);

CREATE INDEX IF NOT EXISTS idx_user_reports_status_created
    ON public.user_reports(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_reports_reported_user
    ON public.user_reports(reported_user_id, created_at DESC);

DROP TRIGGER IF EXISTS trg_user_reports_updated_at ON public.user_reports;
CREATE TRIGGER trg_user_reports_updated_at
    BEFORE UPDATE ON public.user_reports
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.user_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_reports FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.user_reports FROM PUBLIC;
REVOKE ALL ON TABLE public.user_reports FROM anon;
-- Reporters can insert/view their own reports; status updates belong strictly to Admins via service_role.
GRANT SELECT, INSERT ON TABLE public.user_reports TO authenticated;

DROP POLICY IF EXISTS "user_reports_select_own" ON public.user_reports;
CREATE POLICY "user_reports_select_own"
    ON public.user_reports FOR SELECT
    TO authenticated
    USING (reporter_id = auth.uid());

DROP POLICY IF EXISTS "user_reports_insert_own" ON public.user_reports;
CREATE POLICY "user_reports_insert_own"
    ON public.user_reports FOR INSERT
    TO authenticated
    WITH CHECK (
        reporter_id = auth.uid()
        AND reporter_id <> reported_user_id
        AND status = 'open'
        AND reviewed_by IS NULL
        AND reviewed_at IS NULL
    );

-- -----------------------------------------------------------------------------
-- 6. In-App Notifications Table (no authenticated INSERT grant -> spoof-proof)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    actor_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN (
            'connection_request',
            'connection_accepted',
            'connection_rejected',
            'connection_removed',
            'profile_activity'
        )
    ),
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_read_created
    ON public.notifications(user_id, is_read, created_at DESC);

ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.notifications FROM PUBLIC;
REVOKE ALL ON TABLE public.notifications FROM anon;
GRANT SELECT, UPDATE (is_read), DELETE ON TABLE public.notifications TO authenticated;

DROP POLICY IF EXISTS "notifications_select_own" ON public.notifications;
CREATE POLICY "notifications_select_own"
    ON public.notifications FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

DROP POLICY IF EXISTS "notifications_update_read_own" ON public.notifications;
CREATE POLICY "notifications_update_read_own"
    ON public.notifications FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

DROP POLICY IF EXISTS "notifications_delete_own" ON public.notifications;
CREATE POLICY "notifications_delete_own"
    ON public.notifications FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- -----------------------------------------------------------------------------
-- 7. Immutable Connection & Safety Audit Log (SELECT own only; append via triggers/service_role)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.connection_audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    target_user_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    connection_id UUID,
    action TEXT NOT NULL CHECK (
        action IN (
            'request_sent',
            'request_accepted',
            'request_rejected',
            'request_cancelled',
            'connection_removed',
            'connection_terminated_by_block',
            'user_blocked',
            'user_unblocked',
            'user_reported'
        )
    ),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_connection_audit_actor_created
    ON public.connection_audit_logs(actor_id, created_at DESC);

ALTER TABLE public.connection_audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.connection_audit_logs FORCE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.connection_audit_logs FROM PUBLIC;
REVOKE ALL ON TABLE public.connection_audit_logs FROM anon;
GRANT SELECT ON TABLE public.connection_audit_logs TO authenticated;

DROP POLICY IF EXISTS "connection_audit_select_own" ON public.connection_audit_logs;
CREATE POLICY "connection_audit_select_own"
    ON public.connection_audit_logs FOR SELECT
    TO authenticated
    USING (actor_id = auth.uid());

-- Enforce append-only immutability on audit logs (permits only ON DELETE SET NULL user-cleanup cascades)
CREATE OR REPLACE FUNCTION public.prevent_connection_audit_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'connection_audit_logs is append-only; records cannot be deleted.';
    END IF;

    IF NEW.id = OLD.id
       AND NEW.connection_id IS NOT DISTINCT FROM OLD.connection_id
       AND NEW.action = OLD.action
       AND NEW.metadata = OLD.metadata
       AND NEW.created_at = OLD.created_at
       AND (
           (NEW.actor_id IS NULL AND OLD.actor_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM public.users u WHERE u.id = OLD.actor_id))
           OR (NEW.actor_id IS NOT DISTINCT FROM OLD.actor_id)
       )
       AND (
           (NEW.target_user_id IS NULL AND OLD.target_user_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM public.users u WHERE u.id = OLD.target_user_id))
           OR (NEW.target_user_id IS NOT DISTINCT FROM OLD.target_user_id)
       ) THEN
        RETURN NEW;
    END IF;

    RAISE EXCEPTION 'connection_audit_logs is append-only; records cannot be modified.';
END;
$$;

DROP TRIGGER IF EXISTS trg_prevent_connection_audit_mutation ON public.connection_audit_logs;
CREATE TRIGGER trg_prevent_connection_audit_mutation
    BEFORE UPDATE OR DELETE ON public.connection_audit_logs
    FOR EACH ROW EXECUTE FUNCTION public.prevent_connection_audit_mutation();

CREATE OR REPLACE FUNCTION public.audit_connection_lifecycle()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_actor UUID;
    v_target UUID;
    v_action TEXT;
    v_blocker_id UUID;
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.connection_audit_logs (actor_id, target_user_id, connection_id, action, metadata)
        VALUES (NEW.requester_id, NEW.recipient_id, NEW.id, 'request_sent', jsonb_build_object('status', NEW.status));
        RETURN NEW;
    END IF;

    IF TG_OP = 'UPDATE' AND NEW.status IS DISTINCT FROM OLD.status THEN
        IF NEW.status = 'accepted' THEN
            v_actor := OLD.recipient_id;
            v_target := OLD.requester_id;
            v_action := 'request_accepted';
        ELSIF NEW.status = 'rejected' THEN
            v_actor := OLD.recipient_id;
            v_target := OLD.requester_id;
            v_action := 'request_rejected';
        ELSIF NEW.status = 'cancelled' AND OLD.status IN ('pending', 'accepted') THEN
            SELECT ub.blocker_id
            INTO v_blocker_id
            FROM public.user_blocks ub
            WHERE (ub.blocker_id = OLD.requester_id AND ub.blocked_id = OLD.recipient_id)
               OR (ub.blocker_id = OLD.recipient_id AND ub.blocked_id = OLD.requester_id)
            ORDER BY ub.created_at DESC
            LIMIT 1;

            IF v_blocker_id IS NOT NULL THEN
                v_actor := v_blocker_id;
                v_target := CASE WHEN v_actor = OLD.requester_id THEN OLD.recipient_id ELSE OLD.requester_id END;
                v_action := 'connection_terminated_by_block';
            ELSIF OLD.status = 'pending' THEN
                v_actor := OLD.requester_id;
                v_target := OLD.recipient_id;
                v_action := 'request_cancelled';
            ELSE
                v_actor := COALESCE(auth.uid(), OLD.requester_id);
                v_target := CASE WHEN v_actor = OLD.requester_id THEN OLD.recipient_id ELSE OLD.requester_id END;
                v_action := 'connection_removed';
            END IF;
        ELSE
            RETURN NEW;
        END IF;

        INSERT INTO public.connection_audit_logs (actor_id, target_user_id, connection_id, action, metadata)
        VALUES (
            v_actor,
            v_target,
            NEW.id,
            v_action,
            jsonb_build_object(
                'from', OLD.status,
                'to', NEW.status,
                'reason', CASE WHEN v_action = 'connection_terminated_by_block' THEN 'user_blocked' ELSE 'participant_action' END
            )
        );
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_audit_connection_lifecycle ON public.connections;
CREATE TRIGGER trg_audit_connection_lifecycle
    AFTER INSERT OR UPDATE ON public.connections
    FOR EACH ROW EXECUTE FUNCTION public.audit_connection_lifecycle();

-- Audit user_blocks INSERT (block) and DELETE (unblock)
CREATE OR REPLACE FUNCTION public.audit_user_block_lifecycle()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO public.connection_audit_logs (actor_id, target_user_id, connection_id, action, metadata)
        VALUES (
            NEW.blocker_id,
            NEW.blocked_id,
            NULL,
            'user_blocked',
            jsonb_build_object(
                'block_id', NEW.id,
                'has_reason', (NEW.reason IS NOT NULL AND LENGTH(TRIM(NEW.reason)) > 0)
            )
        );
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO public.connection_audit_logs (actor_id, target_user_id, connection_id, action, metadata)
        VALUES (
            OLD.blocker_id,
            OLD.blocked_id,
            NULL,
            'user_unblocked',
            jsonb_build_object('block_id', OLD.id)
        );
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_audit_user_blocks ON public.user_blocks;
CREATE TRIGGER trg_audit_user_blocks
    AFTER INSERT OR DELETE ON public.user_blocks
    FOR EACH ROW EXECUTE FUNCTION public.audit_user_block_lifecycle();

-- -----------------------------------------------------------------------------
-- 8. Privacy-Masked RPCs (Discovery, Public Profiles & Connection-Visible Profiles)
-- -----------------------------------------------------------------------------

-- 8a. Upgrade get_public_business_profile with block enforcement + new optional professional fields
DROP FUNCTION IF EXISTS public.get_public_business_profile(TEXT);

CREATE OR REPLACE FUNCTION public.get_public_business_profile(p_slug TEXT)
RETURNS TABLE (
    id UUID,
    public_slug TEXT,
    display_name TEXT,
    headline TEXT,
    job_title TEXT,
    company_name TEXT,
    department TEXT,
    office_location TEXT,
    industry TEXT,
    skills TEXT[],
    experience_summary TEXT,
    work_email TEXT,
    work_phone TEXT,
    website_url TEXT,
    linkedin_url TEXT,
    bio TEXT,
    avatar_url TEXT,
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
        bp.headline,
        bp.job_title,
        CASE WHEN bp.show_company THEN bp.company_name ELSE NULL END AS company_name,
        CASE WHEN bp.show_company THEN bp.department ELSE NULL END AS department,
        CASE WHEN bp.show_location THEN bp.office_location ELSE NULL END AS office_location,
        CASE WHEN bp.show_company THEN bp.industry ELSE NULL END AS industry,
        CASE WHEN bp.show_skills THEN bp.skills ELSE '{}'::text[] END AS skills,
        CASE WHEN bp.show_experience THEN bp.experience_summary ELSE NULL END AS experience_summary,
        CASE WHEN bp.show_email THEN bp.work_email ELSE NULL END AS work_email,
        CASE WHEN bp.show_phone THEN bp.work_phone ELSE NULL END AS work_phone,
        CASE WHEN bp.show_website THEN bp.website_url ELSE NULL END AS website_url,
        CASE WHEN bp.show_linkedin THEN bp.linkedin_url ELSE NULL END AS linkedin_url,
        CASE WHEN bp.show_bio THEN bp.bio ELSE NULL END AS bio,
        up.avatar_url,
        bp.card_theme,
        bp.accent_color,
        bp.layout_style,
        bp.font_style,
        CASE WHEN bp.show_company THEN bp.brand_tagline ELSE NULL END AS brand_tagline,
        CASE WHEN bp.show_company THEN bp.logo_url ELSE NULL END AS logo_url,
        bp.allow_vcf_download,
        bp.updated_at
    FROM public.business_profiles bp
    JOIN public.users u ON u.id = bp.user_id
    LEFT JOIN public.user_profiles up ON up.user_id = bp.user_id
    WHERE bp.is_public = TRUE
      AND bp.visibility_scope = 'public'
      AND bp.public_slug IS NOT NULL
      AND u.account_status = 'active'
      AND LOWER(bp.public_slug) = LOWER(TRIM(p_slug))
      AND (auth.uid() IS NULL OR NOT public.is_blocked_between(auth.uid(), bp.user_id))
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION public.get_public_business_profile(TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.get_public_business_profile(TEXT) TO anon, authenticated;

-- 8b. Privacy-masked registered professional discovery RPC
-- Returns only discoverable, public active profiles; excludes blocked users and self;
-- never exposes raw account email, private phones/emails, or user_id.
DROP FUNCTION IF EXISTS public.search_discoverable_professionals(TEXT, TEXT, TEXT, TEXT, INT, INT);

CREATE OR REPLACE FUNCTION public.search_discoverable_professionals(
    p_query TEXT DEFAULT NULL,
    p_skill TEXT DEFAULT NULL,
    p_industry TEXT DEFAULT NULL,
    p_location TEXT DEFAULT NULL,
    p_limit INT DEFAULT 20,
    p_offset INT DEFAULT 0
)
RETURNS TABLE (
    profile_id UUID,
    public_slug TEXT,
    display_name TEXT,
    headline TEXT,
    job_title TEXT,
    company_name TEXT,
    industry TEXT,
    office_location TEXT,
    skills TEXT[],
    bio TEXT,
    avatar_url TEXT,
    card_theme TEXT,
    accent_color TEXT,
    total_count BIGINT
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    WITH filtered AS (
        SELECT
            bp.id AS profile_id,
            bp.public_slug,
            bp.display_name,
            bp.headline,
            bp.job_title,
            CASE WHEN bp.show_company THEN bp.company_name ELSE NULL END AS company_name,
            CASE WHEN bp.show_company THEN bp.industry ELSE NULL END AS industry,
            CASE WHEN bp.show_location THEN bp.office_location ELSE NULL END AS office_location,
            CASE WHEN bp.show_skills THEN bp.skills ELSE '{}'::text[] END AS skills,
            CASE WHEN bp.show_bio THEN bp.bio ELSE NULL END AS bio,
            up.avatar_url,
            bp.card_theme,
            bp.accent_color,
            bp.updated_at
        FROM public.business_profiles bp
        JOIN public.users u ON u.id = bp.user_id
        LEFT JOIN public.user_profiles up ON up.user_id = bp.user_id
        WHERE bp.is_discoverable = TRUE
          AND bp.visibility_scope = 'public'
          AND bp.is_public = TRUE
          AND u.account_status = 'active'
          AND auth.uid() IS NOT NULL
          AND bp.user_id <> auth.uid()
          AND NOT public.is_blocked_between(auth.uid(), bp.user_id)
          AND (
              NULLIF(TRIM(COALESCE(p_query, '')), '') IS NULL
              OR bp.display_name ILIKE '%' || TRIM(p_query) || '%'
              OR COALESCE(bp.headline, '') ILIKE '%' || TRIM(p_query) || '%'
              OR COALESCE(bp.job_title, '') ILIKE '%' || TRIM(p_query) || '%'
              OR (bp.show_company AND COALESCE(bp.company_name, '') ILIKE '%' || TRIM(p_query) || '%')
              OR (bp.show_company AND COALESCE(bp.industry, '') ILIKE '%' || TRIM(p_query) || '%')
              OR (
                  bp.show_skills
                  AND EXISTS (
                      SELECT 1 FROM unnest(bp.skills) s
                      WHERE s ILIKE '%' || TRIM(p_query) || '%'
                  )
              )
          )
          AND (
              NULLIF(TRIM(COALESCE(p_skill, '')), '') IS NULL
              OR (
                  bp.show_skills
                  AND EXISTS (
                      SELECT 1 FROM unnest(bp.skills) s
                      WHERE s ILIKE '%' || TRIM(p_skill) || '%'
                  )
              )
          )
          AND (
              NULLIF(TRIM(COALESCE(p_industry, '')), '') IS NULL
              OR (bp.show_company AND COALESCE(bp.industry, '') ILIKE '%' || TRIM(p_industry) || '%')
          )
          AND (
              NULLIF(TRIM(COALESCE(p_location, '')), '') IS NULL
              OR (bp.show_location AND COALESCE(bp.office_location, '') ILIKE '%' || TRIM(p_location) || '%')
          )
    )
    SELECT
        f.profile_id,
        f.public_slug,
        f.display_name,
        f.headline,
        f.job_title,
        f.company_name,
        f.industry,
        f.office_location,
        f.skills,
        f.bio,
        f.avatar_url,
        f.card_theme,
        f.accent_color,
        COUNT(*) OVER() AS total_count
    FROM filtered f
    ORDER BY f.updated_at DESC
    LIMIT LEAST(GREATEST(COALESCE(p_limit, 20), 1), 50)
    OFFSET GREATEST(COALESCE(p_offset, 0), 0);
$$;

REVOKE ALL ON FUNCTION public.search_discoverable_professionals(TEXT, TEXT, TEXT, TEXT, INT, INT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.search_discoverable_professionals(TEXT, TEXT, TEXT, TEXT, INT, INT) TO authenticated;

-- 8c. Privacy-masked profile viewer supporting public AND connections_only scopes cleanly
DROP FUNCTION IF EXISTS public.get_connection_visible_profile(UUID);

CREATE OR REPLACE FUNCTION public.get_connection_visible_profile(p_profile_id UUID)
RETURNS TABLE (
    id UUID,
    public_slug TEXT,
    visibility_scope TEXT,
    is_connected BOOLEAN,
    display_name TEXT,
    headline TEXT,
    job_title TEXT,
    company_name TEXT,
    department TEXT,
    office_location TEXT,
    industry TEXT,
    skills TEXT[],
    experience_summary TEXT,
    work_email TEXT,
    work_phone TEXT,
    website_url TEXT,
    linkedin_url TEXT,
    bio TEXT,
    avatar_url TEXT,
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
        bp.visibility_scope,
        EXISTS (
            SELECT 1 FROM public.connections c
            WHERE c.status = 'accepted'
              AND (
                  (c.requester_id = auth.uid() AND c.recipient_id = bp.user_id)
                  OR (c.recipient_id = auth.uid() AND c.requester_id = bp.user_id)
              )
        ) AS is_connected,
        bp.display_name,
        bp.headline,
        bp.job_title,
        CASE WHEN bp.show_company THEN bp.company_name ELSE NULL END AS company_name,
        CASE WHEN bp.show_company THEN bp.department ELSE NULL END AS department,
        CASE WHEN bp.show_location THEN bp.office_location ELSE NULL END AS office_location,
        CASE WHEN bp.show_company THEN bp.industry ELSE NULL END AS industry,
        CASE WHEN bp.show_skills THEN bp.skills ELSE '{}'::text[] END AS skills,
        CASE WHEN bp.show_experience THEN bp.experience_summary ELSE NULL END AS experience_summary,
        CASE WHEN bp.show_email THEN bp.work_email ELSE NULL END AS work_email,
        CASE WHEN bp.show_phone THEN bp.work_phone ELSE NULL END AS work_phone,
        CASE WHEN bp.show_website THEN bp.website_url ELSE NULL END AS website_url,
        CASE WHEN bp.show_linkedin THEN bp.linkedin_url ELSE NULL END AS linkedin_url,
        CASE WHEN bp.show_bio THEN bp.bio ELSE NULL END AS bio,
        up.avatar_url,
        bp.card_theme,
        bp.accent_color,
        bp.layout_style,
        bp.font_style,
        CASE WHEN bp.show_company THEN bp.brand_tagline ELSE NULL END AS brand_tagline,
        CASE WHEN bp.show_company THEN bp.logo_url ELSE NULL END AS logo_url,
        bp.allow_vcf_download,
        bp.updated_at
    FROM public.business_profiles bp
    JOIN public.users u ON u.id = bp.user_id
    LEFT JOIN public.user_profiles up ON up.user_id = bp.user_id
    WHERE bp.id = p_profile_id
      AND u.account_status = 'active'
      AND auth.uid() IS NOT NULL
      AND NOT public.is_blocked_between(auth.uid(), bp.user_id)
      AND (
          bp.user_id = auth.uid()
          OR bp.visibility_scope = 'public'
          OR (
              bp.visibility_scope = 'connections_only'
              AND EXISTS (
                  SELECT 1 FROM public.connections c
                  WHERE c.status = 'accepted'
                    AND (
                        (c.requester_id = auth.uid() AND c.recipient_id = bp.user_id)
                        OR (c.recipient_id = auth.uid() AND c.requester_id = bp.user_id)
                    )
              )
          )
      )
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION public.get_connection_visible_profile(UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.get_connection_visible_profile(UUID) TO authenticated;
