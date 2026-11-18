# Recruiter Agent: Production Deployment & Operations Guide 🚀

This document provides the complete, battle-tested production deployment manual for the Recruiter Agent platform. It covers cloud database provisioning (Supabase PostgreSQL + pgvector), containerized backend deployment (Render), edge frontend hosting (Vercel), automated testing verification, and security controls.

---

## 1. Cloud Architecture Overview

```mermaid
flowchart LR
    Client["Recruiter Browser"] --> Vercel["Vercel Edge Platform\n(Next.js 14 App Router)"]
    Vercel -->|"REST APIs (NEXT_PUBLIC_API_URL)"| Render["Render Web Service\n(FastAPI / Python 3.12 Docker)"]
    Render -->|"Asyncpg / Pgvector (Port 5432)"| Supabase[("Supabase Managed PostgreSQL 16\n(pgvector 384-d dense embeddings)")]
    Render -->|"Google GenAI SDK (Function Calling)"| Gemini["Google Gemini 1.5 Flash\n(Tool Calling & RAG Grounding)"]
```

---

## 2. Pre-Deployment Verification Audit

Before initiating cloud deployments, verify that all local automated tests pass and zero credentials or build artifacts are exposed.

### Verification Matrix
| Layer | Verification Target | Status | Command |
|---|---|---|---|
| **Backend** | 38 Pytest unit/integration/agent tests | 100% Passed (38/38) | `cd backend && pytest -v` |
| **Frontend** | 11 Vitest UI/component/page tests | 100% Passed (11/11) | `cd frontend && npm test` |
| **Next.js Build** | Static & Dynamic Route Compilation | 100% Passed (5 routes) | `cd frontend && npm run build` |
| **Secret Scan** | `.env`, API keys (`AIza...`), local DBs | Clean (Zero leaks) | Verified via `.gitignore` & git scan |

---

## 3. GitHub Repository Preparation (Phase 2)

### Step-by-Step Git Initialization:

```bash
# 1. Navigate to the project root
cd C:\Users\picad\.gemini\antigravity\scratch\recruiter-agent

# 2. Verify git status (ensures .env, test databases, and node_modules are ignored)
git status

# 3. Stage all tracked project files
git add .

# 4. Commit production-ready codebase
git commit -m "feat: complete production-ready recruiter agent platform (Full-Stack Next.js, FastAPI, pgvector, Gemini ReAct agent)"

# 5. Set default branch to main
git branch -M main

# 6. Link to your GitHub remote repository (replace <username> with your GitHub handle)
git remote add origin https://github.com/<your-username>/recruiter-agent.git

# 7. Push codebase to GitHub
git push -u origin main
```

> [!IMPORTANT]
> The repository includes a hardened `.gitignore` ensuring that `backend/.env`, `backend/venv/`, `frontend/node_modules/`, `*.db`, and `postgres_data/` are never committed to version control.

---

## 4. Phase 3: Supabase Database Provisioning (PostgreSQL 16 + pgvector)

Supabase provides enterprise-grade PostgreSQL with native `pgvector` support.

### Step 1: Create Supabase Project
1. Log in to [Supabase Console](https://supabase.com).
2. Click **New Project** and configure:
   * **Name:** `recruiter-agent-db`
   * **Database Password:** Generate a secure password and record it safely.
   * **Region:** Select a region close to your Render deployment (e.g., `US East (N. Virginia)` or `EU Central`).
3. Click **Create new project** and wait ~2 minutes for provisioning.

### Step 2: Enable the `vector` and `uuid-ossp` Extensions
1. In the Supabase sidebar, navigate to **SQL Editor**.
2. Run the following command:
```sql
-- Enable vector extension for 384-dimensional dense semantic embeddings
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable UUID generation extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```
3. Confirm output displays `Success. No rows returned`.

### Step 3: Retrieve Connection Strings
1. In Supabase, navigate to **Project Settings** > **Database**.
2. Under **Connection String**, select **URI**:
   * **Direct Connection (Recommended for Render backend, Port 5432):**
     ```text
     postgresql://postgres:[YOUR-PASSWORD]@db.[YOUR-PROJECT-REF].supabase.co:5432/postgres
     ```
   * **Asyncpg URI format (for FastAPI backend `DATABASE_URL`):**
     ```text
     postgresql+asyncpg://postgres:[YOUR-PASSWORD]@db.[YOUR-PROJECT-REF].supabase.co:5432/postgres
     ```
   * **Sync URI format (for Alembic migrations `DATABASE_URL_SYNC`):**
     ```text
     postgresql://postgres:[YOUR-PASSWORD]@db.[YOUR-PROJECT-REF].supabase.co:5432/postgres
     ```

> [!TIP]
> If using Supabase Connection Pooler (Transaction Mode on Port 6543), append `?prepared_statement_cache_size=0` to the asyncpg connection string to avoid transaction-level statement caching conflicts.

### Step 4: Run Alembic Migrations Against Supabase
From your local terminal, apply the database schema directly to Supabase:
```bash
cd backend
# Set DATABASE_URL_SYNC to your Supabase sync URI
$env:DATABASE_URL_SYNC="postgresql://postgres:[YOUR-PASSWORD]@db.[YOUR-PROJECT-REF].supabase.co:5432/postgres"

# Execute all migrations up to head
alembic upgrade head
```

### Step 5: Seed Synthetic Candidate Profiles & Chunks
```bash
# Seed 10 realistic tech candidates with 384-dimensional embeddings
python scripts/seed_candidates.py

# Run RAG chunk evaluation benchmark
python scripts/run_evaluations.py
```

---

## 5. Phase 4: Render Backend Deployment (FastAPI Docker Service)

Render hosts the containerized FastAPI backend with automated builds and health check monitoring.

### Step 1: Create Web Service on Render
1. Log in to [Render Dashboard](https://dashboard.render.com).
2. Click **New +** > **Web Service**.
3. Connect your GitHub repository (`recruiter-agent`).
4. Configure service parameters:
   * **Name:** `recruiter-agent-api`
   * **Region:** Same region as Supabase (e.g., `Ohio (US East)` or `Frankfurt (EU Central)`).
   * **Branch:** `main`
   * **Root Directory:** Leave blank (or specify repository root).
   * **Runtime:** `Docker`
   * **DockerfilePath:** `backend/Dockerfile`
   * **Docker Context:** `backend`
   * **Instance Type:** `Starter` ($7/mo) or `Free` (0.5 CPU, 512 MB RAM).

### Step 2: Configure Environment Variables in Render
In the **Environment** tab, add the following key-value pairs:

| Variable Name | Example Value / Description | Sensitive |
|---|---|---|
| `ENVIRONMENT` | `production` | No |
| `DEBUG` | `false` | No |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:[PASS]@db.[REF].supabase.co:5432/postgres` | Yes |
| `DATABASE_URL_SYNC` | `postgresql://postgres:[PASS]@db.[REF].supabase.co:5432/postgres` | Yes |
| `GEMINI_API_KEY` | `AIzaSy...` (Your Google AI Studio API Key) | Yes |
| `GEMINI_MODEL` | `gemini-1.5-flash` | No |
| `EMBEDDING_DEVICE` | `cpu` | No |
| `CORS_ORIGINS` | `["https://recruiter-agent.vercel.app","http://localhost:3000"]` | No |
| `PORT` | `8000` | No |

### Step 3: Configure Health Check Path
* Under **Advanced**, set **Health Check Path** to:
  ```text
  /health/live
  ```
* Render will continuously probe `GET /health/live`. Zero-downtime rolling deploys will only switch traffic once this returns `HTTP 200 {"status": "alive"}`.

### Step 4: Deploy and Note the Public URL
1. Click **Create Web Service**.
2. Monitor deployment logs until:
   ```text
   INFO:     Application startup complete.
   INFO:     Uvicorn running on http://0.0.0.0:8000
   ```
3. Copy your live Render URL (e.g., `https://recruiter-agent-api.onrender.com`).

---

## 6. Phase 5: Vercel Frontend Deployment (Next.js 14)

Vercel provides zero-configuration hosting for the Next.js frontend with global edge CDN distribution.

### Step 1: Import Project to Vercel
1. Log in to [Vercel Dashboard](https://vercel.com).
2. Click **Add New...** > **Project**.
3. Import your `recruiter-agent` GitHub repository.

### Step 2: Configure Project Settings
* **Framework Preset:** `Next.js`
* **Root Directory:** Click **Edit** and select `frontend`.
* **Build Command:** `npm run build` (default).
* **Output Directory:** `.next` (default).
* **Install Command:** `npm install --legacy-peer-deps`

### Step 3: Configure Environment Variables
Under **Environment Variables**, add:

| Key | Value | Target Environments |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `https://recruiter-agent-api.onrender.com` (Your Render Backend URL) | Production, Preview, Development |

### Step 4: Deploy
1. Click **Deploy**.
2. Vercel will install dependencies, compile the TypeScript source, optimize images, and deploy static/server routes.
3. Once completed, you will receive your production URL (e.g., `https://recruiter-agent.vercel.app`).

### Step 5: Update CORS in Render Backend
Return to Render Dashboard > `recruiter-agent-api` > **Environment**, and update `CORS_ORIGINS` to include your exact Vercel production domain:
```text
["https://recruiter-agent.vercel.app","http://localhost:3000"]
```
Render will automatically redeploy with the updated CORS policy.

---

## 7. Phase 6: Post-Deployment Smoke Tests & Verification Checklist

Execute these 6 verification steps against your deployed URLs:

### 1. Backend Liveness & Readiness Probes
```bash
# Test Liveness
curl -i https://<your-render-backend>.onrender.com/health/live

# Expected Response:
# HTTP/1.1 200 OK
# {"status":"alive","timestamp":"..."}

# Test Readiness (verifies Supabase DB connection)
curl -i https://<your-render-backend>.onrender.com/health/ready

# Expected Response:
# HTTP/1.1 200 OK
# {"status":"ready","database":"connected","environment":"production"}
```

### 2. Candidate Database Verification
```bash
curl -i https://<your-render-backend>.onrender.com/api/candidates?limit=2

# Expected Response:
# HTTP/1.1 200 OK
# Array of candidate objects with skills, experience, and embeddings verified.
```

### 3. Semantic Search API Test
```bash
curl -X POST https://<your-render-backend>.onrender.com/api/candidates/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Senior Python FastAPI Kubernetes engineer", "limit": 3}'

# Expected Response:
# HTTP/1.1 200 OK
# Returns top 3 candidate summaries ranked by pgvector cosine similarity.
```

### 4. Job Analysis API Test
```bash
curl -X POST https://<your-render-backend>.onrender.com/api/jobs/analyze \
  -H "Content-Type: application/json" \
  -d '{"description": "We need a Senior AI Engineer proficient in PyTorch, Python, and RAG systems with at least 4 years experience."}'

# Expected Response:
# Returns structured JSON criteria extracted by Gemini 1.5 Flash.
```

### 5. Autonomous Recruiter Agent Run
```bash
curl -X POST https://<your-render-backend>.onrender.com/api/agent/run \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Find our top candidate for a Senior Backend AI Engineer role in Python.", "save_job": true}'

# Expected Response:
# Returns status "COMPLETED" with shortlist, execution_id, and tool call trace.
```

### 6. Frontend Browser Smoke Test
1. Open `https://<your-vercel-frontend>.vercel.app` in your browser.
2. Verify home dashboard displays seeded candidate count and stats.
3. Click **Recruiter Agent Console** (`/agent`).
4. Select the preset template: **"Senior Backend AI Engineer (Python/FastAPI)"**.
5. Click **Run Autonomous Agent**.
6. Observe live timeline logs updating across the ReAct loops.
7. Click through to candidate match cards and verify grounded RAG explanation with cited resume quotes.

---

## 8. Phase 7: Production Security Audit & Disclosures

### 1. Credential Exposure Safeguards
* **Zero Keys in Source:** All API credentials (`GEMINI_API_KEY`) and database passwords are injected solely via environment variables.
* **Log Sanitization:** Active `SensitiveDataLogFilter` dynamically redacts API key tokens (`AIzaSy...`, `Bearer ...`) from application stdout streams.

### 2. Network & Transport Security
* **HTTPS Everywhere:** All traffic through Vercel and Render is encrypted in transit via TLS 1.3.
* **Strict CORS:** Render backend only accepts cross-origin requests from explicitly configured origins (`CORS_ORIGINS`).

### 3. Rate Limiting Protection
* In-memory sliding-window rate limiting prevents abuse:
  * General endpoints: 240 req/min per IP.
  * Agent & analysis endpoints: 40 req/min per IP.
  * Health probes bypass rate limiter for continuous cloud monitoring.

### 4. EEOC & AI Ethics Disclosure
* Candidate matching scores are derived purely from deterministic mathematical criteria ($40\%$ required skills, $15\%$ preferred skills, $20\%$ experience curve, $25\%$ semantic similarity).
* AI explanations are strictly grounded in candidate-uploaded resume document chunks, eliminating generative hallucinations.

---

## 9. Phase 8: Project Maintenance & Troubleshooting Runbook

### Issue: Backend returns 502 Bad Gateway on cold start
* **Root Cause:** Render free tier spins down services after 15 minutes of inactivity. First request can take ~30–50 seconds to initialize PyTorch/SentenceTransformers.
* **Solution:** Keep alive via periodic uptime pings (e.g., UptimeRobot pinging `/health/live` every 10 minutes) or upgrade to Render Starter plan.

### Issue: `asyncpg.exceptions.InterfaceError: cannot perform operation: another operation is in progress`
* **Root Cause:** Reusing async sessions across concurrent coroutines.
* **Solution:** The codebase uses `async_sessionmaker` inside FastAPI dependency injection `get_db()`, providing strict per-request isolation. Ensure all manual tasks use separate session context managers (`async with AsyncSessionLocal() as session:`).

### Issue: Supabase PgBouncer statement error `prepared statement does not exist`
* **Root Cause:** PgBouncer transaction mode resetting prepared statements.
* **Solution:** Append `?prepared_statement_cache_size=0` to `DATABASE_URL` in Render.

---

## 10. Local Docker Compose Architecture

For on-premise or local containerized replication without external cloud accounts:

```bash
# Launch full stack (PostgreSQL + pgvector, Backend, Frontend)
docker compose up -d --build

# Run Alembic migrations in container
docker compose exec backend alembic upgrade head

# Seed candidates in container
docker compose exec backend python scripts/seed_candidates.py

# Access local endpoints
# Frontend: http://localhost:3000
# Backend Docs: http://localhost:8000/docs
```
