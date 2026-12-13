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
