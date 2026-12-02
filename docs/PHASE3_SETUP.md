# Cuepoint — Phase 3 & 3.1 Setup Guide (Windows PowerShell)

This guide cleanly separates the four runtime configuration modes so you can run Cuepoint locally at zero cost or promote it to Supabase PostgreSQL + optional AI providers without ambiguity.

---

## Mode 1 — Local SQLite Development (Zero Paid Credentials)

No external database, Redis server, or paid LLM API key is required.

```powershell
# 1. Backend API (http://localhost:8000)
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 2. Frontend Web App (http://localhost:3000)
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\web
npm install
npm run dev
```

Verify active runtime providers via `GET http://localhost:8000/api/v1/system/health`:
- `database.provider`: `"sqlite"` (`LOCAL_FALLBACK`)
- `llm.provider`: `"deterministic"` (`DETERMINISTIC_LOCAL`)
- `embeddings.provider`: `"local_tfidf"` (`128` dims)
- `rate_limiter.backend`: `"memory"` (`redis_required: false`)

---

## Mode 2 — Remote Supabase / PostgreSQL + pgvector

1. Provision a PostgreSQL 15+ or Supabase database with the `pgcrypto` and `vector` extensions available.
2. Apply migrations `0001` through `0006` in strict filename order:

```powershell
$env:DATABASE_URL = "postgresql://postgres:YOUR_PASSWORD@db.YOUR_PROJECT.supabase.co:5432/postgres"
$migDir = "C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\supabase\migrations"
foreach ($mig in Get-ChildItem "$migDir\000*.sql" | Sort-Object Name) {
  Write-Host "Applying $($mig.Name)..."
  & "C:\Program Files\PostgreSQL\17\bin\psql.exe" $env:DATABASE_URL -v ON_ERROR_STOP=1 -f $mig.FullName
}
```

3. Configure `apps/api/.env`:
```env
DB_PROVIDER=postgres
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@db.YOUR_PROJECT.supabase.co:5432/postgres
RATE_LIMIT_BACKEND=postgres
API_AUTH_TOKEN=your-strong-server-token
```

> **Safety invariant:** When `DB_PROVIDER=postgres` is configured without a valid `DATABASE_URL`, Cuepoint refuses silent fallback to SQLite and returns explicit HTTP `503 Service Unavailable`.

---

## Mode 3 — Optional AI / LLM Providers

Cuepoint defaults to `AI_PROVIDER=deterministic` (grounded, zero-cost, fully auditable). You can enable any optional provider without changing business logic:

| Provider | Environment Variables (`apps/api/.env`) | Notes |
|---|---|---|
| **Deterministic Local** (Default) | `AI_PROVIDER=deterministic` | Zero external calls; rule + hybrid TF-IDF engine |
| **Ollama (Self-Hosted)** | `AI_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://localhost:11434`, `AI_CHAT_MODEL=llama3.1` | Calls `/api/chat` with `format: "json"`, retries & timeouts |
| **OpenAI** | `AI_PROVIDER=openai`, `OPENAI_API_KEY=...`, `AI_CHAT_MODEL=gpt-4o-mini` | Optional `AI_EMBEDDING_PROVIDER=openai` (`1536` dims) |
| **Anthropic** | `AI_PROVIDER=anthropic`, `ANTHROPIC_API_KEY=...`, `AI_CHAT_MODEL=claude-3-5-haiku-latest` | Strict JSON extraction, bounded retries & secret redaction |

---

## Mode 4 — Optional Permitted Data Connectors

All connectors default honestly to `NOT_CONFIGURED` until credentials are added in `apps/api/.env`:
- **RSS / Atom:** Ready immediately (SSRF-hardened against private/loopback networks).
- **Reddit:** Set `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, and `REDDIT_USER_AGENT`.
- **YouTube Data API v3:** Set `YOUTUBE_API_KEY` and optional `YOUTUBE_DAILY_QUOTA_LIMIT`.
- **Google Trends:** Set `GOOGLE_TRENDS_PROVIDER_API_KEY` (unconfigured connectors never fabricate data).
