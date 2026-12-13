# SmartConnect AI — Database Schema & Supabase Guide

## Overview
SmartConnect AI uses **Supabase PostgreSQL** with strict **Row Level Security (RLS)**.

## Migrations (Apply in Order)

1. `database/migrations/001_initial_schema.sql` — Core 7 tables (`users`, `user_profiles`, `business_profiles`, `scanned_cards`, `extracted_contacts`, `saved_contacts`, `scan_history`), UUID keys, constraints, `set_updated_at()` trigger, and `on_auth_user_created` sync trigger on `auth.users`.
2. `database/migrations/002_rls_policies.sql` — Enables & forces RLS on all 7 tables, revokes `anon` table access, prevents `authenticated` role escalation on `public.users`, and enforces parent-ownership foreign-key checks.
3. `database/migrations/003_phase2_profiles_privacy.sql` — Adds onboarding progress & privacy consent columns on `user_profiles` and card themes, accent colors, layout styles, public slug, and granular `show_*` / `allow_vcf_download` controls on `business_profiles`.
4. `database/migrations/004_phase2_public_rpc_and_storage.sql` — Creates the `SECURITY DEFINER` function `public.get_public_business_profile(p_slug)` (masking any field with `show_* = FALSE` and excluding `user_id`) plus the `avatars` Storage bucket and user-scoped `storage.objects` policies.
5. `database/migrations/005_phase3_1_card_scans_storage.sql` — Extends `scanned_cards` with optional back-side image metadata (`back_storage_path`, `back_mime_type`, `back_file_size_bytes`, `capture_source`, image dimensions) and configures the private `scanned-cards` Storage bucket (`public = FALSE`, max 10 MB JPEG/PNG, user-folder RLS).
6. `database/migrations/006_phase3_2_ocr_extraction.sql` — Extends `scanned_cards` with SHA-256 deduplication hashes, `retry_count`, and `last_processed_at`, and extends `extracted_contacts` with LinkedIn, social links, tagline, additional info, OCR blocks/warnings, validation issues, front/back conflicts, and confidence level metadata.
7. `database/migrations/007_phase3_3_saved_contacts.sql` — Extends `saved_contacts` with `scanned_card_id` scan link, multi-value `emails`/`phones`/`websites`, normalized duplicate lookup GIN indexes, `native_contact_id`, explicit VCF privacy flags (`share_*_in_vcf`), unique extraction link index, and tightened RLS checks for `scanned_card_id` ownership.

## Privacy & Security Principles
1. **No Public Access to Private Contacts**: RLS is enabled & forced on all 7 tables; `anon` has no direct table access.
2. **Privacy-Masked Public Cards**: Public card lookups go through `public.get_public_business_profile(p_slug)` only when `is_public = TRUE`, hiding disabled fields and never exposing `user_id`.
3. **Explicit Consent for Device Contacts**: `device_contacts_consent` defaults to `FALSE` with a check constraint requiring `device_contacts_consent_at` when enabled.
4. **Key Separation**:
   - **Mobile & Admin Clients** use only `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
   - **Backend Server Only** holds `SUPABASE_SERVICE_ROLE_KEY` and `DATABASE_URL`.
