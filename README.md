# Recruiter Agent 🤖

> **Autonomous AI Recruitment Platform & Explainable Candidate Intelligence Engine**  
> Built with Next.js 14, FastAPI, PostgreSQL 16 + pgvector, Sentence Transformers, and Google Gemini Function Calling.

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-14.2%20App%20Router-black.svg)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-336791.svg)](https://github.com/pgvector/pgvector)
[![Gemini](https://img.shields.io/badge/Google%20Gemini-1.5%20Flash-4285F4.svg)](https://ai.google.dev/)
[![Tests](https://img.shields.io/badge/Tests-49%2F49%20Passing-brightgreen.svg)](#-automated-testing-suite)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 1. Project Introduction

**Recruiter Agent** is an enterprise-grade AI recruitment platform engineered to transform the talent discovery process. Instead of relying on naive keyword matching or black-box LLM predictions, Recruiter Agent pairs **autonomous tool-calling orchestration** with **deterministic, mathematically explainable candidate ranking** powered by PostgreSQL `pgvector` dense vector search and Retrieval-Augmented Generation (RAG).

A recruiter provides an unstructured job description. The autonomous agent parses hiring requirements, queries the candidate database using 384-dimensional vector similarity, calculates transparent match dimensions, enforces candidate shortlisting criteria, and generates auditable, evidence-backed justifications strictly grounded in resume source text.

---

## 2. Problem Statement

1. **Top-of-Funnel Resume Overload:** Modern recruitment teams spend 30–40 hours per role reviewing unqualified applicants or fighting inflexible Boolean search queries in legacy ATS platforms.
2. **Hallucination & Black-Box AI Risks:** Direct prompting ("Rate this candidate from 1 to 100") yields high variance, non-deterministic scores, hallucinated qualifications, and severe legal liabilities under Title VII and EEOC hiring regulations.
3. **Lack of Auditability:** Hiring managers reject candidate shortlists when AI cannot explain *why* a candidate was recommended with verifiable evidence from past employment or education.

---

## 3. Core Features

* **Autonomous ReAct Agent Loop:** Powered by Google Gemini 1.5 Flash using native function calling with a strict turn ceiling (`MAX_AGENT_TURNS = 6`) and immutable database audit logging.
* **Hybrid Semantic Vector Retrieval:** 384-dimensional dense embeddings (`all-MiniLM-L6-v2`) with PostgreSQL `pgvector` cosine distance operations.
* **Deterministic Mathematical Scoring:** Pure Python/NumPy calculation combining required skills (40%), preferred skills (15%), experience curves (20%), and semantic similarity (25%). The LLM is strictly prohibited from inventing scores.
* **Granular RAG Evidence Pipeline:** Splits candidate resumes into semantic document chunks (`CandidateDocumentChunk`) and retrieves exact evidence conditioned on job criteria.
* **Zero-Hallucination Explanations:** Every qualitative claim cites authentic resume excerpts. Gaps and missing requirements are isolated under a dedicated `limitations` audit trail.
* **Production-Hardened Architecture:** Non-root Docker containers, Alembic migrations, sliding-window rate limiting, and sensitive credential log sanitization.

---

## 4. Technology Stack

| Layer | Technologies | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Lucide Icons | Responsive recruiter dashboard, agent console & results UI |
| **Backend API** | FastAPI, Uvicorn, Python 3.12, Pydantic v2 | High-concurrency async REST API & validation |
| **Database & Vector Search** | PostgreSQL 16, pgvector extension, SQLAlchemy 2.0, asyncpg | Persistent relational storage & high-speed vector retrieval |
| **AI Orchestration** | Google Gemini 1.5 Flash, official `google-genai` SDK | Autonomous function calling & grounded explanation synthesis |
| **Embeddings** | Sentence-Transformers (`all-MiniLM-L6-v2`) | Local 384-dimensional dense vector embeddings |
| **Testing** | Pytest, pytest-asyncio, Vitest, React Testing Library | Full-stack automated test coverage (49 tests) |
| **DevOps & Migrations** | Docker, Docker Compose, Alembic | Hardened containerization & declarative schema migrations |

---

## 5. System Architecture

```mermaid
flowchart TD
    subgraph Client["Frontend Layer (Next.js 14 / TypeScript)"]
        UI["Recruiter Dashboard & Agent Console (Tailwind CSS)"]
        Results["Ranked Candidate Shortlist & Score Breakdown"]
        EvidenceView["Expandable Resume Evidence Accordion (RAG)"]
    end

    subgraph API["Backend API Gateway (FastAPI / Pydantic v2)"]
        Router["REST Endpoints (/api/jobs, /api/agent, /api/candidates)"]
        Security["RateLimiter Middleware & Credential Sanitizer"]
    end

    subgraph AgentCore["AI Agent & Reasoning Layer"]
        Orchestrator["Agent Orchestrator (ReAct Controller Loop, Max 6 Turns)"]
        Gemini["Google Gemini 1.5 Flash (Native Function Calling)"]
        Tools["5 Strictly-Typed Tools"]
    end

    subgraph Engines["Domain Engine Layer"]
        Embedder["SentenceTransformers (all-MiniLM-L6-v2, 384-d Normalized)"]
        MatchEngine["Deterministic Scoring Engine (40% Req / 15% Pref / 20% Exp / 25% Sem)"]
        Retrieval["RAG Retrieval Service (Sliding-window Chunking)"]
        Explainer["Grounded Explanation Engine (Anti-Hallucination Guardrails)"]
    end

    subgraph Storage["Persistence Layer (PostgreSQL 16 + pgvector)"]
        DB[("PostgreSQL 16 + pgvector HNSW")]
        Chunks[("CandidateDocumentChunks Table (vector 384)")]
        AuditLog[("AgentExecutions & ToolLogs Audit Trail")]
    end

    UI <--> Security
    Results <--> Security
    EvidenceView <--> Security
    Security <--> Router
    Router --> Orchestrator
    Orchestrator <--> Gemini
    Orchestrator --> Tools
    Tools --> Embedder
    Tools --> MatchEngine
    Tools --> Retrieval
    Tools --> Explainer
    Retrieval <--> Chunks
    Tools <--> DB
    Orchestrator --> AuditLog
```

---

## 6. AI Agent Workflow & Bounded ReAct Loop

```mermaid
sequenceDiagram
    autonumber
    actor Recruiter
    participant UI as Next.js Console
    participant API as FastAPI Gateway
    participant Orchestrator as ReAct Controller
    participant Gemini as Google Gemini API
    participant Tools as Typed Agent Tools
    participant DB as PostgreSQL + pgvector

    Recruiter->>UI: Paste Unstructured Job Description & Click "Find Candidates"
    UI->>API: POST /api/agent/run
    API->>Orchestrator: Initialize Agent Execution Record (turn_count = 0)
    
    loop ReAct Autonomous Loop (Turn <= 6)
        Orchestrator->>Gemini: generate_content(contents, tools=declared_tools)
        Gemini-->>Orchestrator: FunctionCall(tool_name, arguments)
        Orchestrator->>Tools: dispatch_tool_call(name, args, db)
        Tools->>DB: Query / Compute / Mutate
        DB-->>Tools: Return Artifact
        Tools-->>Orchestrator: tool_result dictionary
        Orchestrator->>DB: Persist ToolLog audit record (latency ms, inputs, outputs)
        Orchestrator->>Gemini: FunctionResponse(name, tool_result)
    end

    Gemini-->>Orchestrator: Final Summary Text
    Orchestrator->>DB: Update AgentExecution status = "completed"
    Orchestrator-->>API: AgentRunResponse (shortlist, scores, execution_log)
    API-->>UI: Display Ranked Results & Live Audit Timeline
```

---

## 7. Semantic Search Architecture

1. **Information-Dense String Construction:** Profiles are synthesized into structured representations combining current role, experience years, verified skills, and resume summary.
2. **Dense Vectorizer:** `SentenceTransformer('all-MiniLM-L6-v2')` encodes texts into 384-dimensional dense vectors.
3. **$L_2$ Normalization:** Embeddings are normalized such that $\|v\|_2 = 1.0$, allowing cosine distance to be computed as:
   $$\text{Cosine Distance} = 1.0 - \sum_{i=1}^{384} q_i \cdot c_i$$
4. **Relational Pre-Filtering:** SQL filters (`experience_years >= minimum_experience`) execute alongside vector operations.

---

## 8. RAG Pipeline & Evidence Grounding

```mermaid
flowchart LR
    Resume["Candidate Resume Text"] --> Chunking["Sliding-Window Chunker (40 words / 15 overlap)"]
    Chunking --> EmbedChunks["Dense Embedding (all-MiniLM-L6-v2)"]
    EmbedChunks --> PGVector[("PostgreSQL pgvector (CandidateDocumentChunk)")]
    
    Job["Target Job Description"] --> QueryEmbed["Query Vectorizer"]
    QueryEmbed --> VectorSearch["pgvector Cosine Distance Query (<=>)"]
    PGVector --> VectorSearch
    VectorSearch --> Chunks["Top-K Relevant Chunks"]
    
    Chunks --> GroundedPrompt["Grounded Context Synthesis"]
    GroundedPrompt --> Gemini["Google Gemini 1.5 Flash"]
    Gemini --> Verdict["Verified Rationales & Limitations Audit"]
```

---

## 9. Candidate Matching Algorithm

The scoring algorithm computes multi-dimensional match scores using transparent mathematical equations normalized to a $[0.0, 100.0]$ scale:

$$\text{Overall Score} = 0.40 \cdot S_{\text{req}} + 0.15 \cdot S_{\text{pref}} + 0.20 \cdot S_{\text{exp}} + 0.25 \cdot S_{\text{sem}}$$

* **Required Skills Match ($S_{\text{req}}$, 40%):** Exact match (1.0), known technical alias match (0.85, e.g. `k8s` $\leftrightarrow$ `kubernetes`, `postgres` $\leftrightarrow$ `postgresql`), and substring match (0.75).
* **Preferred Skills Match ($S_{\text{pref}}$, 15%):** Bonus overlap score. If no preferred skills are listed in the job description, defaults to 100.0% to prevent penalization.
* **Experience Relevance ($S_{\text{exp}}$, 20%):** Piecewise curve:
  * Meets requirement ($E_{\text{req}} \le E_{\text{cand}} \le E_{\text{req}} + 4$): **100.0%**
  * Under-qualified: Penalized 25 points per missing year: $\max(0.0, 100.0 - 25.0 \cdot \Delta)$.
  * Significantly over-qualified: Graceful plateau capped at 80.0% minimum.
* **Semantic Similarity ($S_{\text{sem}}$, 25%):** Normalized cosine similarity between dense embeddings.

---

## 10. Evaluation Metrics & Measured Results

All metrics were calculated by running the automated evaluation runner ([`scripts/run_evaluations.py`](file:///C:/Users/picad/.gemini/antigravity/scratch/recruiter-agent/backend/scripts/run_evaluations.py)) against the candidate database:

### A. Vector Retrieval Evaluation (pgvector / Dense 384-d Vectors)
| Metric | Measured Score | Methodology |
| :--- | :--- | :--- |
| **Recall@5** | **`83.33%`** | Proportion of ground-truth relevant candidates retrieved in top 5 across 4 technical domains |
| **Precision@5** | **`20.00%`** | Strict top-5 candidate precision on highly specialized target queries |
| **Mean Reciprocal Rank (MRR)** | **`0.3083`** | Average reciprocal rank ($1 / \text{rank}$) of the first relevant candidate |

### B. LLM Grounded Explanation Evaluation
| Metric | Measured Score | Target & Methodology |
| :--- | :--- | :--- |
| **Factual Consistency** | **`100.00%`** | Ratio of cited evidence snippets verified as exact substrings of candidate resume |
| **Evidence Coverage** | **`88.89%`** | Percentage of matched skills corroborated by explicit resume citations |
| **Semantic Relevance** | **`83.94% – 100.00%`** | Cosine similarity between generated explanation and target job description |
| **Completeness** | **`88.89%`** | Accurate recognition of missing required skills and experience deficits |
| **Hallucination Rate** | **`0.00%`** | Target: 0.0% on relevant domain candidate profiles |

---

## 11. Installation & Local Setup

### Prerequisites
* Python 3.12+
* Node.js 20+ and `npm`
* (Optional) Docker and Docker Compose for PostgreSQL 16 + pgvector

### Step-by-Step Setup:

1. **Clone Repository & Environment Configuration:**
   ```bash
   git clone https://github.com/your-username/recruiter-agent.git
   cd recruiter-agent
   cp .env.example .env
   ```

2. **Backend Setup:**
   ```bash
   cd backend
   python -m venv venv
   .\venv\Scripts\activate       # Windows (or: source venv/bin/activate on Linux/Mac)
   pip install -r requirements.txt
   ```

3. **Seed Database & Generate Embeddings:**
   ```bash
   python scripts/seed_candidates.py
   python scripts/run_evaluations.py
   ```

4. **Launch Backend API:**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   Interactive Swagger documentation: [http://localhost:8000/docs](http://localhost:8000/docs)

5. **Frontend Setup:**
   ```bash
   cd ../frontend
   npm install --legacy-peer-deps
   npm run dev
   ```
   Open your browser to: [http://localhost:3000](http://localhost:3000)

---

## 12. Environment Configuration

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/recruiter_agent` | Async SQLAlchemy database connection string |
| `DATABASE_URL_SYNC` | `postgresql://postgres:postgres@localhost:5432/recruiter_agent` | Sync SQLAlchemy connection string for Alembic |
| `GEMINI_API_KEY` | *(Required for live Gemini runs)* | Google Gemini API key from Google AI Studio |
| `GEMINI_MODEL` | `gemini-1.5-flash` | Gemini model name for function calling |
| `EMBEDDING_MODEL_NAME` | `all-MiniLM-L6-v2` | SentenceTransformers model for 384-d vectors |
| `MAX_AGENT_TURNS` | `6` | Hard turn ceiling for ReAct agent loop |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend API URL for Next.js client |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed CORS origins for FastAPI middleware |

---

## 13. REST API Reference

| Method | Endpoint | Description | Request / Response Details |
| :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | Kubernetes / Docker liveness probe | Returns `{ "status": "alive" }` |
| `GET` | `/health/ready` | Readiness check & database probe | Returns `{ "status": "ready", "database": "connected" }` |
| `GET` | `/api/stats` | Aggregated dashboard metrics | Returns total candidates, jobs, and matches |
| `GET` | `/api/candidates` | Paginated candidate profiles | Returns candidate list with experience and skills |
| `GET` | `/api/candidates/{id}` | Full profile & resume text | Returns resume text, education, and career history |
| `POST` | `/api/candidates/search` | Semantic vector search | Accepts `{ "query": "...", "min_experience": 5 }` |
| `POST` | `/api/candidates/{id}/explain`| RAG evidence-grounded explanation | Accepts `{ "job_id": "..." }`, returns citations & limitations |
| `POST` | `/api/jobs/analyze` | Parse unstructured JD with Gemini | Accepts `{ "description": "..." }` |
| `POST` | `/api/agent/run` | Run autonomous recruiter agent | Accepts `{ "job_description": "...", "max_shortlist_size": 5 }` |
| `GET` | `/api/agent/{execution_id}` | Fetch agent execution trace | Returns step-by-step tool invocation logs with latencies |
| `GET` | `/api/matches/job/{job_id}` | Fetch candidate matches for job | Returns matches with 4-part score breakdown |
| `PATCH` | `/api/matches/{id}/status` | Update candidate status | Accepts `{ "status": "shortlisted" \| "rejected" \| "saved" }` |

---

## 14. Docker Instructions

Start the containerized production stack (PostgreSQL 16 + pgvector, FastAPI, Next.js):

```bash
# Build and run containers
docker compose up -d --build

# Inspect running containers
docker compose ps

# Follow application logs
docker compose logs -f
```

* Frontend UI: [http://localhost:3000](http://localhost:3000)
* Backend API Documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
* PostgreSQL Database: `localhost:5432`

---

## 15. User Interface & Workflow Preview

* **Dashboard (`/`):** Real-time metrics overview displaying total candidate profiles, active jobs, matches computed, and shortlisted talent.
* **Agent Console (`/agent`):** Interactive job description editor with preset templates (AI, Frontend, DevOps), target shortlist capacity sliders, minimum match threshold controls, and real-time tool execution audit timeline.
* **Results & Shortlist View (`/results/[jobId]`):** Multi-dimensional score breakdown bars, verified skill badges, missing skill alerts, expandable RAG resume evidence accordions, and one-click Shortlist/Save/Reject actions.
* **Candidate Detail View (`/candidates/[id]`):** Verified resume viewer highlighting source text used for dense vector indexing.

---

## 16. Automated Testing Suite

The repository features comprehensive automated test coverage with **49 tests passing (100% pass rate)**:

```bash
# Backend Test Suite (38 tests)
cd backend
.\venv\Scripts\pytest.exe -v

# Frontend Test Suite (11 tests)
cd ../frontend
npm test
```

---

## 17. Limitations & Future Roadmap

* **Document File Ingest:** Currently accepts raw text pastes; future iterations will integrate unstructured multi-page PDF/DOCX resume parsers.
* **Live Web Sourcing:** Candidate database is pre-seeded with 20 realistic technical profiles; live sourcing via GitHub or LinkedIn APIs is planned for Phase 2.
* **Recruiter Notification Hooks:** Automated email outreach triggers and calendar interview scheduling integration.
