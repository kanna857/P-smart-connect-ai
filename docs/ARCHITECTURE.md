# SmartConnect AI — Architecture Overview (Phase 1)

## Vision
**SmartConnect AI** (*Your Contacts. One Scan Away.*) is a universal AI-powered business card recognition and contact exchange platform.

## Monorepo Architecture

```
smartconnect-ai/
├── mobile/           # Expo / React Native (iOS & Android) client app
├── backend/          # FastAPI core REST API & orchestration service
├── ai-engine/        # Provider-independent OCR & AI extraction engine
├── admin-dashboard/  # Next.js + TypeScript administration portal
├── database/         # Supabase PostgreSQL migrations, schema & seeds
└── docs/             # Architecture, API, database, and dev guides
```

## Service Boundaries & Responsibilities

### 1. Mobile App (`mobile/`)
- **Framework**: React Native + Expo + Expo Router + TypeScript.
- **State**: Zustand (UI/session preferences) & TanStack Query (server state).
- **Forms & Validation**: React Hook Form + Zod.
- **Security rule**: Uses only public environment variables (`EXPO_PUBLIC_*`). Never embeds Supabase `service_role` keys or AI provider secrets.

### 2. FastAPI Backend (`backend/`)
- **Framework**: FastAPI + Pydantic v2 + `pydantic-settings`.
- **Responsibilities**: Versioned API (`/api/v1/*`), centralized error handling, structured logging, CORS, health/config introspection, and future orchestration between Supabase and the AI Engine.
- **Security rule**: Never returns secret credentials via public endpoints.

### 3. AI Engine (`ai-engine/`)
- **Design**: Provider-independent pipeline composed of abstract contracts:
  1. `preprocessing` (`ImagePreprocessor`) — image normalization & quality checks.
  2. `ocr` (`OCRProvider`) — raw text & bounding box extraction.
  3. `extraction` (`ContactExtractor`) — structured contact entity extraction.
  4. `validation` (`ContactValidator` & `ConfidenceScorer`) — schema validation & confidence scoring.
- **Phase 1 state**: Interfaces, contracts, mock/stub providers, and a testable FastAPI/service health interface without paid external API dependencies.

### 4. Supabase PostgreSQL (`database/`)
- **Tables**: `users`, `user_profiles`, `business_profiles`, `scanned_cards`, `extracted_contacts`, `saved_contacts`, `scan_history`.
- **Security**: UUID primary keys, relational constraints, audit timestamps, and Row Level Security (RLS) ensuring users can only access their own records.

### 5. Admin Dashboard (`admin-dashboard/`)
- **Framework**: Next.js (App Router) + TypeScript + Tailwind CSS.
- **Responsibilities**: Operational overview, user management, scan analytics, and system health monitoring (Phase 1 placeholders with consistent design system).

## Data Flow (Target Architecture)
```
Mobile App ──(HTTPS /api/v1)──▶ FastAPI Backend ──▶ AI Engine (OCR + LLM Contracts)
                                      │
                                      ▼
                             Supabase PostgreSQL (RLS)
                                      ▲
Admin Dashboard ──(HTTPS /api/v1)─────┘
```
