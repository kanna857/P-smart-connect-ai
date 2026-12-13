# SmartConnect AI — API Reference (Phase 1 & Phase 2)

Base URL (Local): `http://localhost:8000`  
API Version Prefix: `/api/v1`  
Interactive Swagger UI: `http://localhost:8000/docs`  
ReDoc: `http://localhost:8000/redoc`

## Standard Error Format
All unhandled or validation errors are normalized via centralized exception handlers:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable description",
    "details": []
  },
  "request_id": "uuid-or-trace-id"
}
```

## System Endpoints (Phase 1)

- `GET /api/v1/health` — Live application health, uptime, and dependency status.
- `GET /api/v1/status` — Runtime readiness and capability flags.
- `GET /api/v1/config` — Strictly non-secret public configuration metadata.

## Authentication Endpoints (Phase 2 — Supabase Auth)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register user via Supabase Auth (`sign_up`) |
| `POST` | `/api/v1/auth/login` | Public | Password login via Supabase Auth (`sign_in_with_password`) |
| `POST` | `/api/v1/auth/refresh` | Public | Refresh session tokens via `refresh_session` |
| `POST` | `/api/v1/auth/logout` | Bearer | Sign out current Supabase session |
| `GET` | `/api/v1/auth/me` | Bearer | Verify token via Supabase Auth and return user summary |
| `POST` | `/api/v1/auth/resend-verification` | Public | Resend signup verification email |
| `POST` | `/api/v1/auth/forgot-password` | Public | Trigger Supabase password recovery email |
| `POST` | `/api/v1/auth/reset-password` | Bearer | Update password for authenticated recovery session |

> When `SUPABASE_URL` / `SUPABASE_ANON_KEY` are not configured, auth and database endpoints return `503 Service Unavailable` (`SUPABASE_NOT_CONFIGURED`) instead of fake responses.

## Personal Profiles, Onboarding & Privacy (Phase 2 — RLS-Scoped)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/profiles/me` | Bearer | Fetch authenticated user's personal profile |
| `PATCH` | `/api/v1/profiles/me` | Bearer | Update personal details (`full_name`, `phone`, `bio`, `locale`, `timezone`) |
| `PATCH` | `/api/v1/profiles/me/onboarding` | Bearer | Persist onboarding progress and completion timestamp |
| `PATCH` | `/api/v1/profiles/me/privacy` | Bearer | Update `device_contacts_consent`, `marketing_opt_in`, `analytics_consent`, `profile_visibility_default` |
| `POST` | `/api/v1/profiles/me/avatar` | Bearer | Upload JPEG/PNG/WEBP avatar (max 5 MB) to user-scoped `avatars` Storage folder |

## Card Scans (Phase 3.1 — Camera & Gallery Capture Only, No OCR Yet)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/scans/upload` | Bearer | Upload original front (and optional back) JPEG/PNG card images (max 10 MB each) to private `{user_id}/{scan_id}/` storage and create `scanned_cards` (`pending`) + `scan_history` (`uploaded`) records |
| `GET` | `/api/v1/scans` | Bearer | List authenticated user's captured card scans |
| `GET` | `/api/v1/scans/{scan_id}` | Bearer | Fetch single owned card scan record |

## Role-Protected Administration (Phase 2 — `role = 'admin'`)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/admin/overview` | Bearer (Admin) | Return aggregate user and business-profile counts |
| `GET` | `/api/v1/admin/users` | Bearer (Admin) | List user accounts and profile onboarding/card counts |
| `PATCH` | `/api/v1/admin/users/{user_id}` | Bearer (Admin) | Update user `role` or `account_status` (blocks self-demotion/suspension) |

## Digital Business Profiles & VCF Export (Phase 2 — RLS-Scoped)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/business-profiles` | Bearer | List user's business profiles |
| `POST` | `/api/v1/business-profiles` | Bearer | Create digital business profile with customization & privacy flags |
| `GET` | `/api/v1/business-profiles/{profile_id}` | Bearer | Fetch single owned business profile |
| `PATCH` | `/api/v1/business-profiles/{profile_id}` | Bearer | Update business profile, theme, slug, or visibility toggles |
| `DELETE` | `/api/v1/business-profiles/{profile_id}` | Bearer | Delete owned business profile |
| `GET` | `/api/v1/business-profiles/{profile_id}/vcf` | Bearer | Download owned business card as RFC `text/vcard` (`.vcf`) |

## Public Business Profiles (Phase 2 — Privacy Masked)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/public/profiles/{slug}` | Public | Fetch published card via `get_public_business_profile` RPC (hidden fields masked to `null`, `user_id` excluded) |
| `GET` | `/api/v1/public/profiles/{slug}/vcf` | Public | Download privacy-filtered `.vcf` (`403` if `allow_vcf_download` is `false`) |


## Phase 3.1 & 3.2 — Card Scanning, OCR & AI Extraction Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/scans/upload` | Bearer | Upload JPEG/PNG front (+ optional back) business card images with SHA-256 deduplication |
| `GET` | `/api/v1/scans` | Bearer | List user's scanned cards (RLS-owned) |
| `GET` | `/api/v1/scans/{scan_id}` | Bearer | Get single owned scan metadata & status |
| `POST` | `/api/v1/scans/{scan_id}/process` | Bearer | Start OCR + structured extraction (accepts optional client OCR lines; caches completed results unless `force_reprocess=true`) |
| `POST` | `/api/v1/scans/{scan_id}/retry` | Bearer | Retry failed or completed scan processing and increment `retry_count` |
| `GET` | `/api/v1/scans/{scan_id}/ocr` | Bearer | Retrieve raw OCR blocks, lines, warnings, and processing status |
| `GET` | `/api/v1/scans/{scan_id}/extraction` | Bearer | Retrieve persisted structured contact extraction, validation issues, conflicts, and confidence scores |
| `PATCH` | `/api/v1/scans/{scan_id}/extraction` | Bearer | Update/edit extracted contact fields prior to saving |
| `GET` | `/api/v1/scans/{scan_id}/image/{side}` | Bearer | Generate short-lived signed URL for viewing original `front` or `back` scan image |


## Phase 3.3 — Saved Contacts Vault, Duplicate Detection & VCF Export Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/contacts/check-duplicates` | Bearer | Check normalized emails, phones, and name+company against owned saved contacts |
| `POST` | `/api/v1/contacts` | Bearer | Verify confirmations and save contact (`duplicate_action`: `check`, `create_new`, `update_existing`, `merge_existing`) |
| `GET` | `/api/v1/contacts` | Bearer | List user-owned contacts (`search`, `tag`, `recent_only`) |
| `GET` | `/api/v1/contacts/{contact_id}` | Bearer | Get saved contact detail including linked front/back card scan flags |
| `PATCH` | `/api/v1/contacts/{contact_id}` | Bearer | Edit saved contact, notes, tags, native link ID, or VCF privacy settings |
| `DELETE` | `/api/v1/contacts/{contact_id}` | Bearer | Delete owned saved contact |
| `GET` | `/api/v1/contacts/{contact_id}/vcf` | Bearer | Download privacy-filtered UTF-8 `.vcf` vCard (`share_*` query overrides supported) |
