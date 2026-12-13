# SmartConnect AI

**Your Contacts. One Scan Away.**

SmartConnect AI is a universal AI-powered business card recognition and contact exchange platform. This repository contains the **Phase 1 Project Foundation** structured as a clean, modular monorepo separating mobile, backend API, AI engine, database migrations, and admin operations.

---

## 1. Architecture Overview

```
┌───────────────────────────┐        HTTPS /api/v1        ┌────────────────────────────┐
│  Mobile App (Expo / RN)   │ ──────────────────────────▶ │  FastAPI Backend (:8000)   │
└───────────────────────────┘                             └─────────────┬──────────────┘
                                                                        │
┌───────────────────────────┐        HTTPS /api/v1                      ├──▶ AI Engine (:8001)
│ Admin Dashboard (Next.js) │ ──────────────────────────┘               │    (OCR & AI Contracts)
└───────────────────────────┘                                           │
                                                                        ▼
                                                          ┌────────────────────────────┐
                                                          │ Supabase PostgreSQL (RLS)  │
                                                          └────────────────────────────┘
```

### Phase 1 Scope
- **Mobile (`mobile/`)**: Expo + React Native + Expo Router + TypeScript with 9 navigable screens, global navy/electric-blue/light theme, Zustand store, TanStack Query, React Hook Form + Zod, centralized API client, error boundaries, and safe area handling.
- **Backend (`backend/`)**: Modular FastAPI service with Pydantic settings, CORS, request-ID middleware, centralized error handling, Swagger docs, database configuration manager, and `/api/v1/health`, `/api/v1/status`, `/api/v1/config`.
- **AI Engine (`ai-engine/`)**: Provider-independent contracts for preprocessing, OCR, structured extraction, validation, and confidence scoring, plus a testable `/health` service without paid API keys.
- **Database (`database/`)**: Supabase PostgreSQL migrations for 7 core tables (`users`, `user_profiles`, `business_profiles`, `scanned_cards`, `extracted_contacts`, `saved_contacts`, `scan_history`) with UUID keys, timestamps, indexes, and strict Row Level Security (RLS).
- **Admin Dashboard (`admin-dashboard/`)**: Next.js + TypeScript + Tailwind CSS console with responsive sidebar/header layout and overview, login, users, analytics, and live system health pages.

---

## 2. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Mobile** | React Native, Expo (SDK 58), Expo Router, TypeScript, Zustand, TanStack Query, React Hook Form, Zod |
| **Backend API** | Python 3.14, FastAPI, Pydantic v2, `pydantic-settings`, SQLAlchemy, Uvicorn, Pytest |
| **AI Engine** | Python 3.14, FastAPI, Pydantic v2, Abstract Provider Contracts, Pytest |
| **Database** | Supabase PostgreSQL, Row Level Security (RLS) |
| **Admin Portal** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Lucide Icons |

---

## 3. Folder Structure

```
smartconnect-ai/
├── mobile/                  # Expo React Native application
│   ├── app/                 # Expo Router file-based routes
│   ├── src/
│   │   ├── components/      # Reusable UI primitives & state views
│   │   ├── screens/         # 9 Phase 1 screens
│   │   ├── navigation/      # Typed route constants
│   │   ├── services/        # Centralized fetch API client
│   │   ├── hooks/           # TanStack Query hooks
│   │   ├── store/           # Zustand preferences store
│   │   ├── types/           # TypeScript API interfaces
│   │   ├── constants/       # Theme tokens & public env config
│   │   └── utils/           # Formatting helpers
│   ├── assets/              # App icons, splash & fonts
│   ├── app.json
│   ├── package.json
│   └── tsconfig.json
├── backend/                 # FastAPI backend service
│   ├── app/
│   │   ├── api/v1/          # Versioned API router & endpoints
│   │   ├── core/            # Settings, logging & error handlers
│   │   ├── database/        # Database connection configuration
│   │   ├── models/          # Reserved for Phase 2+ ORM models
│   │   ├── schemas/         # Pydantic response models
│   │   ├── services/        # Business & system services
│   │   └── utils/           # Shared utilities
│   ├── tests/               # Pytest automated API suite
│   ├── requirements.txt
│   └── main.py
├── ai-engine/               # Provider-independent AI extraction core
│   ├── app/
│   │   ├── preprocessing/   # ImagePreprocessor contracts
│   │   ├── ocr/             # OCRProvider contracts
│   │   ├── extraction/      # TextExtractor & StructuredContactExtractor
│   │   ├── validation/      # ContactValidator & ConfidenceScorer
│   │   ├── contracts.py     # Shared pipeline Pydantic schemas
│   │   └── pipeline.py      # Orchestrator accepting swappable providers
│   ├── tests/               # Pytest contract & endpoint tests
│   ├── requirements.txt
│   └── main.py
├── admin-dashboard/         # Next.js TypeScript operations dashboard
│   ├── app/                 # App Router pages & layouts
│   ├── components/          # Sidebar, Header, Shell, Cards, Badges
│   ├── hooks/               # Client health polling hook
│   ├── lib/                 # API client & env config
│   └── package.json
├── database/                # Supabase PostgreSQL schema & migrations
│   ├── migrations/
│   ├── seeds/
│   └── schema.sql
├── docs/                    # Architecture, API, Database & Dev guides
├── .env.example
├── .gitignore
└── README.md
```

---

## 4. Prerequisites

- **Node.js** 20+ (verified with `v26.14.0`) and **npm** (verified with `11.21.3`)
- **Python** 3.11+ (verified with `3.14.0`) and `pip`
- **Git** 2.x+
- Optional for native mobile testing: Expo Go on physical device, Android Studio Emulator, or macOS Xcode iOS Simulator

> **Windows PowerShell Note**: If PowerShell script execution policy blocks `npm` / `npx` (`npm.ps1 cannot be loaded`), invoke `npm.cmd` and `npx.cmd` instead.

---

## 5. Installation Instructions

### A. FastAPI Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
```

### B. AI Engine
```powershell
cd ai-engine
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
```

### C. Mobile Application
```powershell
cd mobile
npm.cmd install
copy .env.example .env
```

### D. Admin Dashboard
```powershell
cd admin-dashboard
npm.cmd install
copy .env.example .env.local
```

---

## 6. Running Services Locally

### Start FastAPI Backend (`http://localhost:8000`)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe main:app --reload --host 0.0.0.0 --port 8000
```
- Health check: `http://localhost:8000/api/v1/health`
- Swagger docs: `http://localhost:8000/docs`

### Start AI Engine (`http://localhost:8001`)
```powershell
cd ai-engine
.\.venv\Scripts\uvicorn.exe main:app --reload --host 0.0.0.0 --port 8001
```
- Health check: `http://localhost:8001/health`

### Start Admin Dashboard (`http://localhost:3000`)
```powershell
cd admin-dashboard
npm.cmd run dev
```

### Start Mobile App (Expo / Metro on `:8081`)
```powershell
cd mobile
npx.cmd expo start
```
For web preview in a browser:
```powershell
cd mobile
npx.cmd expo start --web
```

---

## 7. Verification & Test Commands

```powershell
# Backend tests
cd backend; .\.venv\Scripts\python.exe -m pytest -v

# AI Engine tests
cd ai-engine; .\.venv\Scripts\python.exe -m pytest -v

# Mobile TypeScript check
cd mobile; npm.cmd run typecheck

# Admin Dashboard TypeScript & Production Build
cd admin-dashboard; npm.cmd run typecheck; npm.cmd run build
```

---

## 8. Supabase Setup

1. Create a project at [https://supabase.com](https://supabase.com).
2. Open the **SQL Editor** in your Supabase dashboard (or use Supabase CLI `supabase link` + `supabase db push`).
3. Execute `database/migrations/001_initial_schema.sql` followed by `database/migrations/002_rls_policies.sql`.
4. Update `.env` files with your project URL, anon key, and server-side database URL.

---

## 9. Environment Configuration & Secret Hygiene

| Variable | Scope | Safe for Mobile/Browser? | Purpose |
| :--- | :--- | :--- | :--- |
| `EXPO_PUBLIC_API_URL` / `NEXT_PUBLIC_API_URL` | Public | Yes | Base URL for FastAPI `/api/v1` |
| `EXPO_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_URL` | Public | Yes | Supabase project URL |
| `EXPO_PUBLIC_SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Public | Yes (RLS-protected) | Supabase anonymous client key |
| `SUPABASE_SERVICE_ROLE_KEY` | **Server-Only** | **NEVER** | Admin/backend privileged Supabase access |
| `DATABASE_URL` | **Server-Only** | **NEVER** | Direct PostgreSQL connection string |
| `AI_PROVIDER_API_KEY` | **Server-Only** | **NEVER** | External OCR/LLM provider secret |

---

## 10. Troubleshooting

- **PowerShell blocks `npm` or `npx`**: Use `npm.cmd` and `npx.cmd` in Windows PowerShell.
- **Android Emulator cannot reach `localhost:8000`**: Mobile defaults to `http://10.0.2.2:8000/api/v1` on Android; override via `EXPO_PUBLIC_API_URL` if testing on a physical device on your LAN.
- **Backend `/api/v1/health` shows `database.status = "not_configured"`**: This is expected until a real `DATABASE_URL` is configured in `backend/.env`.
