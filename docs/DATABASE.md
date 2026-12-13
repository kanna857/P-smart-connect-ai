# SmartConnect AI — Database Schema & Supabase Guide

## Overview
SmartConnect AI uses **Supabase PostgreSQL** with strict **Row Level Security (RLS)**.

## Core Tables (`database/schema.sql` & `database/migrations/001_initial_schema.sql`)

| Table | Purpose | Owner Scoping |
| :--- | :--- | :--- |
| `users` | Application user account record linked to `auth.users` | `id = auth.uid()` |
| `user_profiles` | Personal display info, preferences, and consent flags | `user_id = auth.uid()` |
| `business_profiles` | User's own shareable digital business card profiles | `user_id = auth.uid()` |
| `scanned_cards` | Uploaded/captured card image metadata & processing state | `user_id = auth.uid()` |
| `extracted_contacts` | Structured fields & confidence scores parsed from a scan | `user_id = auth.uid()` |
| `saved_contacts` | User-curated contacts saved after explicit user review | `user_id = auth.uid()` |
| `scan_history` | Audit log of scan lifecycle events and status changes | `user_id = auth.uid()` |

## Privacy & Security Principles
1. **No Public Access to Private Contacts**: RLS is enabled on all 7 tables; `anon` has no read/write access to user contact tables.
2. **Explicit Consent for Device Contacts**: SmartConnect AI never reads or stores device phonebook contacts without explicit user consent (tracked via consent metadata on `user_profiles` in future phases).
3. **Key Separation**:
   - **Mobile & Admin Clients** use only `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
   - **Backend Server Only** holds `SUPABASE_SERVICE_ROLE_KEY` and `DATABASE_URL`.

## Connecting Supabase Later
1. Create a project in [Supabase](https://supabase.com).
2. Run `database/migrations/001_initial_schema.sql` and `database/migrations/002_rls_policies.sql` in the Supabase SQL Editor (or via `supabase db push` after linking with `supabase link`).
3. Populate `.env` files with your project's URL, anon key, and server-only database connection string.
