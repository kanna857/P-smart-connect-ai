# SmartConnect AI — API Reference (Phase 1)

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

## Endpoints

### 1. `GET /api/v1/health`
Returns actual live application health and runtime metadata (never fabricated).

**Response (`200 OK`)**
```json
{
  "status": "healthy",
  "service": "smartconnect-backend",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-12-13T08:50:00Z",
  "uptime_seconds": 12.34,
  "checks": {
    "api": "ok",
    "database": {
      "configured": false,
      "status": "not_configured"
    },
    "ai_engine": {
      "configured": true,
      "url": "http://localhost:8001"
    }
  }
}
```

### 2. `GET /api/v1/status`
Returns service readiness, Python/FastAPI runtime status, and Phase 1 capability flags.

### 3. `GET /api/v1/config`
Returns **public, non-secret** client-safe configuration metadata (app name, environment, API version, feature flags). Secret keys (`DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `AI_PROVIDER_API_KEY`) are strictly excluded.

---

## AI Engine Service Endpoints (`http://localhost:8001`)

### `GET /health`
Returns AI engine health, registered provider names, and pipeline readiness.
