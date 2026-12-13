# SmartConnect AI — Development Guide

## Environment Notes (Windows)
- On Windows PowerShell where script execution policy restricts `.ps1` shims, invoke `npm.cmd` and `npx.cmd` instead of `npm` / `npx`.
- Create isolated Python virtual environments per Python service (`backend/.venv` and `ai-engine/.venv`).

## Service Ports (Local)
| Service | Default Port | URL |
| :--- | :--- | :--- |
| FastAPI Backend | `8000` | `http://localhost:8000` |
| AI Engine | `8001` | `http://localhost:8001` |
| Admin Dashboard (Next.js) | `3000` | `http://localhost:3000` |
| Mobile App (Expo / Metro) | `8081` | `exp://localhost:8081` / `http://localhost:8081` |

## Testing Strategy (Phase 1)
- **Backend**: `pytest` with FastAPI `TestClient`.
- **AI Engine**: `pytest` verifying abstract contracts, mock pipeline execution, validation, confidence scoring, and health endpoint.
- **Mobile**: `npx.cmd tsc --noEmit`, Expo startup / bundle export verification.
- **Admin Dashboard**: `npx.cmd tsc --noEmit` and `npm.cmd run build`.
