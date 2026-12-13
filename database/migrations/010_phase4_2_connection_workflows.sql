-- =============================================================================
-- SmartConnect AI - Migration 010: Phase 4.2 Connection Requests & Shared Profiles
-- Security Rules:
--   - Does NOT weaken RLS or alter Migrations 001-009.
--   - Every RPC runs as SECURITY DEFINER with SET search_path = public and strictly
--     enforces auth.uid(), participant roles, block checks, and field masking.
--   - Uses FOR UPDATE row locking to eliminate accept/reject/cancel/duplicate
--     race conditions while letting Migration 009 triggers enforce & audit every write.
--   - Never exposes private account info, private emails/phones, or non-eligible
--     ('private') business cards.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Helper: Map raw connection row to participant-facing relationship status
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.derive_relationship_status(
    p_status TEXT,
    p_requester_id UUID,
    p_viewer_id UUID
)
RETURNS TEXT
LANGUAGE sql
IMMUTABLE
SET search_path = public
AS $$
    SELECT CASE
        WHEN p_status IS NULL THEN 'not_connected'
        WHEN p_status = 'accepted' THEN 'connected'
        WHEN p_status = 'rejected' THEN 'request_rejected'
        WHEN p_status = 'cancelled' THEN 'request_cancelled'
        WHEN p_status = 'pending' AND p_requester_id = p_viewer_id THEN 'request_sent'
        WHEN p_status = 'pending' THEN 'request_received'
        ELSE 'not_connected'
    END;
$$;

REVOKE ALL ON FUNCTION public.derive_relationship_status(TEXT, UUID, UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.derive_relationship_status(TEXT, UUID, UUID) TO authenticated;

-- -----------------------------------------------------------------------------
-- 1. Relationship status lookup for a Discover profile (without leaking user_id)
-- -----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS public.get_profile_connection_status(UUID);

CREATE OR REPLACE FUNCTION public.get_profile_connection_status(p_profile_id UUID)
RETURNS TABLE (
    profile_id UUID,
    connection_id UUID,
    relationship_status TEXT,
    raw_status TEXT,
    direction TEXT,
    can_connect BOOLEAN
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_viewer UUID := auth.uid();
    v_target_user UUID;
    v_eligible BOOLEAN := FALSE;
    v_conn RECORD;
BEGIN
    IF v_viewer IS NULL THEN
        RAISE EXCEPTION 'Authentication required.';
    END IF;

    SELECT
        bp.user_id,
        (
            u.account_status = 'active'
            AND bp.user_id <> v_viewer
            AND bp.is_discoverable = TRUE
            AND bp.visibility_scope = 'public'
            AND bp.is_public = TRUE
            AND NOT public.is_blocked_between(v_viewer, bp.user_id)
        )
    INTO v_target_user, v_eligible
    FROM public.business_profiles bp
    JOIN public.users u ON u.id = bp.user_id
    WHERE bp.id = p_profile_id;

    IF v_target_user IS NULL OR NOT COALESCE(v_eligible, FALSE) THEN
        RETURN QUERY
        SELECT p_profile_id, NULL::UUID, 'not_connected'::TEXT, NULL::TEXT, NULL::TEXT, FALSE;
        RETURN;
    END IF;

    SELECT
        c.id,
        c.requester_id,
        c.recipient_id,
        c.status
    INTO v_conn
    FROM public.connections c
    WHERE (c.requester_id = v_viewer AND c.recipient_id = v_target_user)
       OR (c.requester_id = v_target_user AND c.recipient_id = v_viewer)
    ORDER BY
        CASE WHEN c.status IN ('pending', 'accepted') THEN 0 ELSE 1 END,
        c.updated_at DESC
    LIMIT 1;

    IF NOT FOUND THEN
        RETURN QUERY
        SELECT p_profile_id, NULL::UUID, 'not_connected'::TEXT, NULL::TEXT, NULL::TEXT, COALESCE(v_eligible, FALSE);
        RETURN;
    END IF;

    RETURN QUERY
    SELECT
        p_profile_id,
        v_conn.id,
        public.derive_relationship_status(v_conn.status, v_conn.requester_id, v_viewer),
        v_conn.status,
        CASE WHEN v_conn.requester_id = v_viewer THEN 'outgoing'::TEXT ELSE 'incoming'::TEXT END,
        (COALESCE(v_eligible, FALSE) AND v_conn.status IN ('rejected', 'cancelled'));
END;
$$;

REVOKE ALL ON FUNCTION public.get_profile_connection_status(UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.get_profile_connection_status(UUID) TO authenticated;

-- -----------------------------------------------------------------------------
-- 2. Privacy-masked Connection Listing (incoming / outgoing / accepted / all)
-- -----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS public.list_my_connections(TEXT, TEXT, INT, INT);

CREATE OR REPLACE FUNCTION public.list_my_connections(
    p_box TEXT DEFAULT 'accepted',
    p_query TEXT DEFAULT NULL,
    p_limit INT DEFAULT 20,
    p_offset INT DEFAULT 0
)
RETURNS TABLE (
    id UUID,
    status TEXT,
    relationship_status TEXT,
    direction TEXT,
    note TEXT,
    my_shared_profile_id UUID,
    peer_shared_profile_id UUID,
    peer_discover_profile_id UUID,
    peer_display_name TEXT,
    peer_headline TEXT,
    peer_job_title TEXT,
    peer_company_name TEXT,
    peer_industry TEXT,
    peer_avatar_url TEXT,
    responded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    total_count BIGINT
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    WITH base AS (
        SELECT
            c.id,
            c.status,
            public.derive_relationship_status(c.status, c.requester_id, auth.uid()) AS relationship_status,
            CASE WHEN c.requester_id = auth.uid() THEN 'outgoing' ELSE 'incoming' END AS direction,
            c.note,
            CASE
                WHEN c.requester_id = auth.uid() THEN c.shared_profile_id
                ELSE c.recipient_shared_profile_id
            END AS my_shared_profile_id,
            CASE
                WHEN c.requester_id = auth.uid() THEN c.recipient_shared_profile_id
                ELSE c.shared_profile_id
            END AS raw_peer_shared_profile_id,
            CASE
                WHEN c.requester_id = auth.uid() THEN c.recipient_id
                ELSE c.requester_id
            END AS peer_user_id,
            c.responded_at,
            c.created_at,
            c.updated_at
        FROM public.connections c
        WHERE auth.uid() IS NOT NULL
          AND auth.uid() IN (c.requester_id, c.recipient_id)
          AND NOT public.is_blocked_between(c.requester_id, c.recipient_id)
          AND (
              (COALESCE(p_box, 'accepted') = 'incoming' AND c.recipient_id = auth.uid() AND c.status = 'pending')
              OR (COALESCE(p_box, 'accepted') = 'outgoing' AND c.requester_id = auth.uid() AND c.status IN ('pending', 'rejected', 'cancelled'))
              OR (COALESCE(p_box, 'accepted') = 'accepted' AND c.status = 'accepted')
              OR (COALESCE(p_box, 'accepted') = 'all')
          )
    ),
    hydrated AS (
        SELECT
            b.id,
            b.status,
            b.relationship_status,
            b.direction,
            b.note,
            b.my_shared_profile_id,
            CASE
                WHEN shared_bp.id IS NOT NULL
                     AND (
                         shared_bp.visibility_scope = 'public'
                         OR (shared_bp.visibility_scope = 'connections_only' AND b.status = 'accepted')
                     )
                THEN shared_bp.id
                ELSE NULL
            END AS peer_shared_profile_id,
            discover_bp.id AS peer_discover_profile_id,
            COALESCE(
                NULLIF(shared_bp.display_name, ''),
                NULLIF(discover_bp.display_name, ''),
                NULLIF(up.full_name, ''),
                'SmartConnect Member'
            ) AS peer_display_name,
            COALESCE(shared_bp.headline, discover_bp.headline, up.headline) AS peer_headline,
            COALESCE(shared_bp.job_title, discover_bp.job_title) AS peer_job_title,
            CASE
                WHEN shared_bp.id IS NOT NULL AND shared_bp.show_company THEN shared_bp.company_name
                WHEN discover_bp.id IS NOT NULL AND discover_bp.show_company THEN discover_bp.company_name
                ELSE NULL
            END AS peer_company_name,
            CASE
                WHEN shared_bp.id IS NOT NULL AND shared_bp.show_company THEN shared_bp.industry
                WHEN discover_bp.id IS NOT NULL AND discover_bp.show_company THEN discover_bp.industry
                ELSE up.industry
            END AS peer_industry,
            up.avatar_url AS peer_avatar_url,
            b.responded_at,
            b.created_at,
            b.updated_at
        FROM base b
        JOIN public.users peer_u ON peer_u.id = b.peer_user_id AND peer_u.account_status = 'active'
        LEFT JOIN public.user_profiles up ON up.user_id = b.peer_user_id
        LEFT JOIN public.business_profiles shared_bp ON shared_bp.id = b.raw_peer_shared_profile_id
            AND shared_bp.user_id = b.peer_user_id
            AND (
                shared_bp.visibility_scope = 'public'
                OR (shared_bp.visibility_scope = 'connections_only' AND b.status = 'accepted')
            )
        LEFT JOIN LATERAL (
            SELECT bp.*
            FROM public.business_profiles bp
            WHERE bp.user_id = b.peer_user_id
              AND bp.is_discoverable = TRUE
              AND bp.visibility_scope = 'public'
              AND bp.is_public = TRUE
            ORDER BY bp.is_default DESC, bp.updated_at DESC
            LIMIT 1
        ) discover_bp ON TRUE
    ),
    filtered AS (
        SELECT *
        FROM hydrated h
        WHERE NULLIF(TRIM(COALESCE(p_query, '')), '') IS NULL
           OR h.peer_display_name ILIKE '%' || TRIM(p_query) || '%'
           OR COALESCE(h.peer_headline, '') ILIKE '%' || TRIM(p_query) || '%'
           OR COALESCE(h.peer_job_title, '') ILIKE '%' || TRIM(p_query) || '%'
           OR COALESCE(h.peer_company_name, '') ILIKE '%' || TRIM(p_query) || '%'
           OR COALESCE(h.peer_industry, '') ILIKE '%' || TRIM(p_query) || '%'
    )
    SELECT
        f.id,
        f.status,
        f.relationship_status,
        f.direction,
        f.note,
        f.my_shared_profile_id,
        f.peer_shared_profile_id,
        f.peer_discover_profile_id,
        f.peer_display_name,
        f.peer_headline,
        f.peer_job_title,
        f.peer_company_name,
        f.peer_industry,
        f.peer_avatar_url,
        f.responded_at,
        f.created_at,
        f.updated_at,
        COUNT(*) OVER() AS total_count
    FROM filtered f
    ORDER BY f.updated_at DESC
    LIMIT LEAST(GREATEST(COALESCE(p_limit, 20), 1), 50)
    OFFSET GREATEST(COALESCE(p_offset, 0), 0);
$$;

REVOKE ALL ON FUNCTION public.list_my_connections(TEXT, TEXT, INT, INT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.list_my_connections(TEXT, TEXT, INT, INT) TO authenticated;

-- -----------------------------------------------------------------------------
-- 3. Single Connection Detail RPC (strict participant + block verification)
-- -----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS public.get_connection_detail(UUID);

CREATE OR REPLACE FUNCTION public.get_connection_detail(p_connection_id UUID)
RETURNS TABLE (
    id UUID,
    status TEXT,
    relationship_status TEXT,
    direction TEXT,
    note TEXT,
    my_shared_profile_id UUID,
    peer_shared_profile_id UUID,
    peer_discover_profile_id UUID,
    peer_display_name TEXT,
    peer_headline TEXT,
    peer_job_title TEXT,
    peer_company_name TEXT,
    peer_industry TEXT,
    peer_avatar_url TEXT,
    responded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    WITH target AS (
        SELECT
            c.id,
            c.status,
            public.derive_relationship_status(c.status, c.requester_id, auth.uid()) AS relationship_status,
            CASE WHEN c.requester_id = auth.uid() THEN 'outgoing' ELSE 'incoming' END AS direction,
            c.note,
            CASE
                WHEN c.requester_id = auth.uid() THEN c.shared_profile_id
                ELSE c.recipient_shared_profile_id
            END AS my_shared_profile_id,
            CASE
                WHEN c.requester_id = auth.uid() THEN c.recipient_shared_profile_id
                ELSE c.shared_profile_id
            END AS raw_peer_shared_profile_id,
            CASE
                WHEN c.requester_id = auth.uid() THEN c.recipient_id
                ELSE c.requester_id
            END AS peer_user_id,
            c.responded_at,
            c.created_at,
            c.updated_at
        FROM public.connections c
        WHERE c.id = p_connection_id
          AND auth.uid() IS NOT NULL
          AND auth.uid() IN (c.requester_id, c.recipient_id)
          AND NOT public.is_blocked_between(c.requester_id, c.recipient_id)
        LIMIT 1
    )
    SELECT
        t.id,
        t.status,
        t.relationship_status,
        t.direction,
        t.note,
        t.my_shared_profile_id,
        CASE
            WHEN shared_bp.id IS NOT NULL
                 AND (
                     shared_bp.visibility_scope = 'public'
                     OR (shared_bp.visibility_scope = 'connections_only' AND t.status = 'accepted')
                 )
            THEN shared_bp.id
            ELSE NULL
        END AS peer_shared_profile_id,
        discover_bp.id AS peer_discover_profile_id,
        COALESCE(
            NULLIF(shared_bp.display_name, ''),
            NULLIF(discover_bp.display_name, ''),
            NULLIF(up.full_name, ''),
            'SmartConnect Member'
        ) AS peer_display_name,
        COALESCE(shared_bp.headline, discover_bp.headline, up.headline) AS peer_headline,
        COALESCE(shared_bp.job_title, discover_bp.job_title) AS peer_job_title,
        CASE
            WHEN shared_bp.id IS NOT NULL AND shared_bp.show_company THEN shared_bp.company_name
            WHEN discover_bp.id IS NOT NULL AND discover_bp.show_company THEN discover_bp.company_name
            ELSE NULL
        END AS peer_company_name,
        CASE
            WHEN shared_bp.id IS NOT NULL AND shared_bp.show_company THEN shared_bp.industry
            WHEN discover_bp.id IS NOT NULL AND discover_bp.show_company THEN discover_bp.industry
            ELSE up.industry
        END AS peer_industry,
        up.avatar_url AS peer_avatar_url,
        t.responded_at,
        t.created_at,
        t.updated_at
    FROM target t
    JOIN public.users peer_u ON peer_u.id = t.peer_user_id AND peer_u.account_status = 'active'
    LEFT JOIN public.user_profiles up ON up.user_id = t.peer_user_id
    LEFT JOIN public.business_profiles shared_bp ON shared_bp.id = t.raw_peer_shared_profile_id
        AND shared_bp.user_id = t.peer_user_id
        AND (
            shared_bp.visibility_scope = 'public'
            OR (shared_bp.visibility_scope = 'connections_only' AND t.status = 'accepted')
        )
    LEFT JOIN LATERAL (
        SELECT bp.*
        FROM public.business_profiles bp
        WHERE bp.user_id = t.peer_user_id
          AND bp.is_discoverable = TRUE
          AND bp.visibility_scope = 'public'
          AND bp.is_public = TRUE
        ORDER BY bp.is_default DESC, bp.updated_at DESC
        LIMIT 1
    ) discover_bp ON TRUE;
$$;

REVOKE ALL ON FUNCTION public.get_connection_detail(UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.get_connection_detail(UUID) TO authenticated;

-- -----------------------------------------------------------------------------
-- 4. Atomic Connection Request Creation via Eligible Discoverable Profile
-- -----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS public.send_connection_request(UUID, UUID, TEXT);

CREATE OR REPLACE FUNCTION public.send_connection_request(
    p_recipient_profile_id UUID,
    p_shared_profile_id UUID DEFAULT NULL,
    p_note TEXT DEFAULT NULL
)
RETURNS TABLE (
    id UUID,
    status TEXT,
    relationship_status TEXT,
    direction TEXT,
    note TEXT,
    my_shared_profile_id UUID,
    peer_shared_profile_id UUID,
    peer_discover_profile_id UUID,
    peer_display_name TEXT,
    peer_headline TEXT,
    peer_job_title TEXT,
    peer_company_name TEXT,
    peer_industry TEXT,
    peer_avatar_url TEXT,
    responded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_actor UUID := auth.uid();
    v_recipient_id UUID;
    v_recipient_active BOOLEAN := FALSE;
    v_recipient_eligible BOOLEAN := FALSE;
    v_shared_owner UUID;
    v_shared_scope TEXT;
    v_pair TEXT;
    v_existing RECORD;
    v_new_id UUID;
BEGIN
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'Authentication required.';
    END IF;

    SELECT
        bp.user_id,
        (u.account_status = 'active'),
        (bp.is_discoverable = TRUE AND bp.visibility_scope = 'public' AND bp.is_public = TRUE)
    INTO v_recipient_id, v_recipient_active, v_recipient_eligible
    FROM public.business_profiles bp
    JOIN public.users u ON u.id = bp.user_id
    WHERE bp.id = p_recipient_profile_id;

    IF v_recipient_id IS NULL THEN
        RAISE EXCEPTION 'TARGET_NOT_FOUND: Selected professional profile does not exist.';
    END IF;
    IF v_recipient_id = v_actor THEN
        RAISE EXCEPTION 'SELF_CONNECTION_FORBIDDEN: Cannot connect to yourself.';
    END IF;
    IF NOT v_recipient_active OR NOT v_recipient_eligible THEN
        RAISE EXCEPTION 'TARGET_NOT_ELIGIBLE: This professional profile is not accepting connection requests.';
    END IF;
    IF public.is_blocked_between(v_actor, v_recipient_id) THEN
        RAISE EXCEPTION 'CONNECTION_BLOCKED: Connection blocked by safety policy.';
    END IF;

    IF p_shared_profile_id IS NOT NULL THEN
        SELECT bp.user_id, bp.visibility_scope
        INTO v_shared_owner, v_shared_scope
        FROM public.business_profiles bp
        WHERE bp.id = p_shared_profile_id;

        IF v_shared_owner IS NULL OR v_shared_owner <> v_actor THEN
            RAISE EXCEPTION 'PROFILE_OWNERSHIP_REQUIRED: Shared business profile must belong to the authenticated requester.';
        END IF;
        IF v_shared_scope NOT IN ('public', 'connections_only') THEN
            RAISE EXCEPTION 'PROFILE_NOT_SHAREABLE: Set your card visibility to Connections Only or Public before sharing it.';
        END IF;
    END IF;

    v_pair := LEAST(v_actor::text, v_recipient_id::text) || ':' || GREATEST(v_actor::text, v_recipient_id::text);

    -- Serialize concurrent same-pair / opposite-direction requests even when no row exists yet
    PERFORM pg_advisory_xact_lock(hashtextextended('connections_pair:' || v_pair, 0));

    -- Inspect any active pending/accepted pair under row lock
    SELECT c.id, c.requester_id, c.status
    INTO v_existing
    FROM public.connections c
    WHERE c.pair_key = v_pair
      AND c.status IN ('pending', 'accepted')
    FOR UPDATE;

    IF FOUND THEN
        IF v_existing.status = 'accepted' THEN
            RAISE EXCEPTION 'ALREADY_CONNECTED: You are already connected with this professional.';
        ELSIF v_existing.requester_id = v_actor THEN
            RAISE EXCEPTION 'REQUEST_ALREADY_SENT: A pending connection request has already been sent.';
        ELSE
            RAISE EXCEPTION 'INCOMING_REQUEST_EXISTS: This professional already sent you a pending connection request.';
        END IF;
    END IF;

    INSERT INTO public.connections (
        requester_id,
        recipient_id,
        shared_profile_id,
        recipient_shared_profile_id,
        status,
        note
    )
    VALUES (
        v_actor,
        v_recipient_id,
        p_shared_profile_id,
        NULL,
        'pending',
        NULLIF(TRIM(COALESCE(p_note, '')), '')
    )
    RETURNING connections.id INTO v_new_id;

    RETURN QUERY SELECT * FROM public.get_connection_detail(v_new_id);
END;
$$;

REVOKE ALL ON FUNCTION public.send_connection_request(UUID, UUID, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.send_connection_request(UUID, UUID, TEXT) TO authenticated;

-- -----------------------------------------------------------------------------
-- 5. Atomic Lifecycle Transitions (accept / reject / cancel) with FOR UPDATE lock
-- -----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS public.transition_connection_status(UUID, TEXT, UUID);

CREATE OR REPLACE FUNCTION public.transition_connection_status(
    p_connection_id UUID,
    p_action TEXT,
    p_shared_profile_id UUID DEFAULT NULL
)
RETURNS TABLE (
    id UUID,
    status TEXT,
    relationship_status TEXT,
    direction TEXT,
    note TEXT,
    my_shared_profile_id UUID,
    peer_shared_profile_id UUID,
    peer_discover_profile_id UUID,
    peer_display_name TEXT,
    peer_headline TEXT,
    peer_job_title TEXT,
    peer_company_name TEXT,
    peer_industry TEXT,
    peer_avatar_url TEXT,
    responded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_actor UUID := auth.uid();
    v_conn RECORD;
    v_shared_owner UUID;
    v_shared_scope TEXT;
    v_action TEXT := LOWER(TRIM(COALESCE(p_action, '')));
BEGIN
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'Authentication required.';
    END IF;
    IF v_action NOT IN ('accept', 'reject', 'cancel') THEN
        RAISE EXCEPTION 'INVALID_ACTION: Action must be accept, reject, or cancel.';
    END IF;

    SELECT *
    INTO v_conn
    FROM public.connections c
    WHERE c.id = p_connection_id
    FOR UPDATE;

    IF NOT FOUND OR v_actor NOT IN (v_conn.requester_id, v_conn.recipient_id) THEN
        RAISE EXCEPTION 'CONNECTION_NOT_FOUND: Connection not found.';
    END IF;

    IF public.is_blocked_between(v_conn.requester_id, v_conn.recipient_id) THEN
        RAISE EXCEPTION 'CONNECTION_BLOCKED: Action blocked by safety policy.';
    END IF;

    IF v_conn.status IN ('rejected', 'cancelled') THEN
        RAISE EXCEPTION 'CONNECTION_CLOSED: Closed connections cannot be modified.';
    END IF;

    IF v_action IN ('accept', 'reject') THEN
        IF v_actor <> v_conn.recipient_id THEN
            RAISE EXCEPTION 'RECIPIENT_ONLY: Only the recipient can accept or reject an incoming request.';
        END IF;
        IF v_conn.status <> 'pending' THEN
            RAISE EXCEPTION 'INVALID_TRANSITION: Only pending requests can be accepted or rejected.';
        END IF;

        IF v_action = 'accept' THEN
            IF p_shared_profile_id IS NOT NULL THEN
                SELECT bp.user_id, bp.visibility_scope
                INTO v_shared_owner, v_shared_scope
                FROM public.business_profiles bp
                WHERE bp.id = p_shared_profile_id;

                IF v_shared_owner IS NULL OR v_shared_owner <> v_actor THEN
                    RAISE EXCEPTION 'PROFILE_OWNERSHIP_REQUIRED: Shared business profile must belong to the authenticated recipient.';
                END IF;
                IF v_shared_scope NOT IN ('public', 'connections_only') THEN
                    RAISE EXCEPTION 'PROFILE_NOT_SHAREABLE: Set your card visibility to Connections Only or Public before sharing it.';
                END IF;
            END IF;

            UPDATE public.connections
            SET status = 'accepted',
                recipient_shared_profile_id = COALESCE(p_shared_profile_id, recipient_shared_profile_id)
            WHERE connections.id = p_connection_id
              AND connections.status = 'pending';
        ELSE
            UPDATE public.connections
            SET status = 'rejected'
            WHERE connections.id = p_connection_id
              AND connections.status = 'pending';
        END IF;
    ELSE
        IF v_conn.status = 'pending' AND v_actor <> v_conn.requester_id THEN
            RAISE EXCEPTION 'REQUESTER_ONLY: Only the requester can cancel a pending request.';
        END IF;

        UPDATE public.connections
        SET status = 'cancelled'
        WHERE connections.id = p_connection_id
          AND connections.status IN ('pending', 'accepted');
    END IF;

    RETURN QUERY SELECT * FROM public.get_connection_detail(p_connection_id);
END;
$$;

REVOKE ALL ON FUNCTION public.transition_connection_status(UUID, TEXT, UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.transition_connection_status(UUID, TEXT, UUID) TO authenticated;

-- -----------------------------------------------------------------------------
-- 6. Participant-Owned Mutual Shared Profile Update (with FOR UPDATE lock)
-- -----------------------------------------------------------------------------
DROP FUNCTION IF EXISTS public.update_connection_shared_profile(UUID, UUID);

CREATE OR REPLACE FUNCTION public.update_connection_shared_profile(
    p_connection_id UUID,
    p_shared_profile_id UUID DEFAULT NULL
)
RETURNS TABLE (
    id UUID,
    status TEXT,
    relationship_status TEXT,
    direction TEXT,
    note TEXT,
    my_shared_profile_id UUID,
    peer_shared_profile_id UUID,
    peer_discover_profile_id UUID,
    peer_display_name TEXT,
    peer_headline TEXT,
    peer_job_title TEXT,
    peer_company_name TEXT,
    peer_industry TEXT,
    peer_avatar_url TEXT,
    responded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_actor UUID := auth.uid();
    v_conn RECORD;
    v_shared_owner UUID;
    v_shared_scope TEXT;
BEGIN
    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'Authentication required.';
    END IF;

    SELECT *
    INTO v_conn
    FROM public.connections c
    WHERE c.id = p_connection_id
    FOR UPDATE;

    IF NOT FOUND OR v_actor NOT IN (v_conn.requester_id, v_conn.recipient_id) THEN
        RAISE EXCEPTION 'CONNECTION_NOT_FOUND: Connection not found.';
    END IF;

    IF public.is_blocked_between(v_conn.requester_id, v_conn.recipient_id) THEN
        RAISE EXCEPTION 'CONNECTION_BLOCKED: Action blocked by safety policy.';
    END IF;

    IF v_conn.status IN ('rejected', 'cancelled') THEN
        RAISE EXCEPTION 'CONNECTION_CLOSED: Closed connections cannot update shared profiles.';
    END IF;

    IF p_shared_profile_id IS NOT NULL THEN
        SELECT bp.user_id, bp.visibility_scope
        INTO v_shared_owner, v_shared_scope
        FROM public.business_profiles bp
        WHERE bp.id = p_shared_profile_id;

        IF v_shared_owner IS NULL OR v_shared_owner <> v_actor THEN
            RAISE EXCEPTION 'PROFILE_OWNERSHIP_REQUIRED: Shared business profile must belong to the authenticated participant.';
        END IF;
        IF v_shared_scope NOT IN ('public', 'connections_only') THEN
            RAISE EXCEPTION 'PROFILE_NOT_SHAREABLE: Set your card visibility to Connections Only or Public before sharing it.';
        END IF;
    END IF;

    IF v_actor = v_conn.requester_id THEN
        UPDATE public.connections
        SET shared_profile_id = p_shared_profile_id
        WHERE connections.id = p_connection_id;
    ELSE
        IF v_conn.status <> 'accepted' THEN
            RAISE EXCEPTION 'ACCEPT_FIRST: Accept the connection request before updating your shared profile.';
        END IF;
        UPDATE public.connections
        SET recipient_shared_profile_id = p_shared_profile_id
        WHERE connections.id = p_connection_id;
    END IF;

    RETURN QUERY SELECT * FROM public.get_connection_detail(p_connection_id);
END;
$$;

REVOKE ALL ON FUNCTION public.update_connection_shared_profile(UUID, UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.update_connection_shared_profile(UUID, UUID) TO authenticated;

-- -----------------------------------------------------------------------------
-- 7. Tighten table privileges against Supabase default authenticated grants
-- -----------------------------------------------------------------------------
REVOKE ALL ON TABLE public.connections FROM authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.connections TO authenticated;

REVOKE ALL ON TABLE public.user_blocks FROM authenticated;
GRANT SELECT, INSERT, DELETE ON TABLE public.user_blocks TO authenticated;

REVOKE ALL ON TABLE public.user_reports FROM authenticated;
GRANT SELECT, INSERT ON TABLE public.user_reports TO authenticated;

REVOKE ALL ON TABLE public.notifications FROM authenticated;
GRANT SELECT, UPDATE (is_read), DELETE ON TABLE public.notifications TO authenticated;

REVOKE ALL ON TABLE public.connection_audit_logs FROM authenticated;
GRANT SELECT ON TABLE public.connection_audit_logs TO authenticated;

-- -----------------------------------------------------------------------------
-- 8. Fix cross-participant RLS evaluation on connections_update_participant
--    When Participant B updates a row where Participant A already set
--    shared_profile_id, inline EXISTS(SELECT FROM business_profiles) fails
--    under Participant B's business_profiles RLS. SECURITY DEFINER boolean
--    ownership check resolves owner cleanly without weakening business_profiles RLS.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.is_business_profile_owner(
    p_profile_id UUID,
    p_owner_id UUID
)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT p_profile_id IS NULL
        OR EXISTS (
            SELECT 1
            FROM public.business_profiles bp
            WHERE bp.id = p_profile_id
              AND bp.user_id = p_owner_id
        );
$$;

REVOKE ALL ON FUNCTION public.is_business_profile_owner(UUID, UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_business_profile_owner(UUID, UUID) TO authenticated;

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
        AND public.is_business_profile_owner(shared_profile_id, requester_id)
        AND public.is_business_profile_owner(recipient_shared_profile_id, recipient_id)
    );
