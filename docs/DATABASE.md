# SmartConnect AI — Database Schema & Supabase Guide

## Overview
SmartConnect AI uses **Supabase PostgreSQL** with strict **Row Level Security (RLS)**.

## Migrations (Apply in Order)

1. `database/migrations/001_initial_schema.sql` — Core 7 tables (`users`, `user_profiles`, `business_profiles`, `scanned_cards`, `extracted_contacts`, `saved_contacts`, `scan_history`), UUID keys, constraints, `set_updated_at()` trigger, and `on_auth_user_created` sync trigger on `auth.users`.
2. `database/migrations/002_rls_policies.sql` — Enables & forces RLS on all 7 tables, revokes `anon` table access, prevents `authenticated` role escalation on `public.users`, and enforces parent-ownership foreign-key checks.
3. `database/migrations/003_phase2_profiles_privacy.sql` — Adds onboarding progress & privacy consent columns on `user_profiles` and card themes, accent colors, layout styles, public slug, and granular `show_*` / `allow_vcf_download` controls on `business_profiles`.
4. `database/migrations/004_phase2_public_rpc_and_storage.sql` — Creates the `SECURITY DEFINER` function `public.get_public_business_profile(p_slug)` (masking any field with `show_* = FALSE` and excluding `user_id`) plus the `avatars` Storage bucket and user-scoped `storage.objects` policies.

## Privacy & Security Principles
1. **No Public Access to Private Contacts**: RLS is enabled & forced on all 7 tables; `anon` has no direct table access.
2. **Privacy-Masked Public Cards**: Public card lookups go through `public.get_public_business_profile(p_slug)` only when `is_public = TRUE`, hiding disabled fields and never exposing `user_id`.
3. **Explicit Consent for Device Contacts**: `device_contacts_consent` defaults to `FALSE` with a check constraint requiring `device_contacts_consent_at` when enabled.
4. **Key Separation**:
   - **Mobile & Admin Clients** use only `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
   - **Backend Server Only** holds `SUPABASE_SERVICE_ROLE_KEY` and `DATABASE_URL`.
