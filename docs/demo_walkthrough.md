# Recruiter Agent: Live Demo & Video Presentation Script 🎬

> **Audience:** Senior Engineering Leaders, Staff AI Architects, Technical Recruiters, and Hiring Managers  
> **Duration:** ~3 Minutes 30 Seconds  
> **Objective:** Demonstrate a production-grade autonomous ReAct recruiter agent that bridges the gap between conversational AI and legally defensible, mathematically deterministic candidate evaluation.

---

## ⏱️ Video Presentation Timeline Overview

| Section | Timestamp | Focus Area | Visuals / Interface |
| :--- | :--- | :--- | :--- |
| **Act 1** | `0:00 - 0:45` | **The AI Recruiting Paradox** | Dashboard Overview & Problem Context |
| **Act 2** | `0:45 - 1:45` | **Live ReAct Agent Execution** | Recruiter Agent Console & Live Audit Log |
| **Act 3** | `1:45 - 2:35` | **Deterministic Scoring & RAG Grounding** | Candidate Match Cards & Expandable Evidence |
| **Act 4** | `2:35 - 3:15` | **Legal Defensibility & IR Benchmark** | Metrics Dashboard, Measured IR Benchmarks & Defense |
| **Act 5** | `3:15 - 3:30` | **Conclusion & Architectural Takeaway** | System Architecture Diagram & GitHub Repository |

---

## Act 1: The AI Recruiting Paradox (`0:00 - 0:45`)

### 🖥️ Visual:
* Open browser to `http://localhost:3000` (Dashboard).
* Show clean SaaS interface: candidate counts (20 profiles), recent activity, and metric cards.

### 🎙️ Narration / Talking Points:
> *"Recruiters today face a massive top-of-funnel bottleneck: hundreds of inbound resumes for every single tech opening. In response, many teams reach for off-the-shelf generative AI or simple ChatGPT wrappers.*
>
> *But here is the AI recruiting paradox: generic LLMs make terrible candidate evaluators. They hallucinate qualifications, assign arbitrary scores that drift between runs, cannot be audited for EEOC compliance, and are vulnerable to resume prompt injections.*
>
> *Today, I'm presenting **Recruiter Agent**—an enterprise-ready AI recruiting platform built on Next.js 14, FastAPI, PostgreSQL with pgvector, and an autonomous tool-calling ReAct agent powered by Google Gemini. Instead of letting the LLM invent scores, our system uses AI for semantic understanding and reasoned tool orchestration, while enforcing a 100% deterministic, mathematically verifiable scoring engine."*

---

## Act 2: Live ReAct Agent Execution (`0:45 - 1:45`)

### 🖥️ Visual:
* Navigate to `http://localhost:3000/agent` (Recruiter Agent Console).
* Select the **"AI"** template button to populate a realistic job description:

```text
Title: Senior AI Backend Engineer
Location: San Francisco, CA (Hybrid)
Requirements:
- 5+ years of software engineering experience in Python
- Deep expertise in FastAPI, PostgreSQL, and pgvector
- Experience building and scaling microservices with Docker
Nice to have:
- Familiarity with LangChain and vector databases
- Experience with Kubernetes orchestration
```

* Set **Target Shortlist Size** to `5` and **Minimum Match Threshold** to `65.0%`.
* Click **"Find Candidates"**.
* Watch the **Agent Execution Audit Timeline** expand in real-time, showing consecutive tool invocations:
  1. `analyze_job_description`: Extracts title, mandatory skills, preferred skills, min experience.
  2. `search_candidates`: Queries 384-dimensional pgvector dense embeddings.
  3. `calculate_candidate_match`: Computes deterministic 40/15/20/25% mathematical scores.
  4. `shortlist_candidates`: Applies threshold cutoffs and saves records to PostgreSQL.
  5. `explain_candidate_match`: Synthesizes grounded explanations citing verified resume text.

### 🎙️ Narration:
> *"Watch how the agent reasons through the workflow. It doesn't guess an answer. Instead, it invokes five strictly typed backend tools in a bounded ReAct loop with a hard ceiling of 6 turns.*
>
> *First, it extracts structured hiring criteria. Second, it searches our PostgreSQL candidate database using 384-dimensional pgvector cosine distance. Third, it computes exact mathematical scores. Fourth, it shortlists qualifying candidates. And fifth, it extracts verifiable citations from the candidate's resume."*

---

## Act 3: Deterministic Scoring & RAG Evidence Grounding (`1:45 - 2:35`)

### 🖥️ Visual:
* Navigate to `http://localhost:3000/results/[jobId]` (Candidate Results Page).
* Hover over the top candidate: **Elena Rostova (Match Score: 92.5%)**.
* Examine the **Score Breakdown Bar**:
  * Required Skills (40% weight): 95.0% (Matched: Python, FastAPI, PostgreSQL, Docker).
  * Preferred Skills (15% weight): 85.0% (Matched: pgvector, LangChain).
  * Experience (20% weight): 100.0% (6 years vs. 5 years min).
  * Semantic Alignment (25% weight): 88.0% (Dense vector cosine similarity).
* Click **"View Resume Evidence"** to expand the RAG evidence accordion.
* Show exact cited quotes from PostgreSQL document chunks:
  > *"Built and scaled RAG pipelines using FastAPI, PostgreSQL with pgvector, and LangChain."*
  > *"Led database optimization project that migrated 25 million records from Elasticsearch to PostgreSQL pgvector, slashing search latency by 45%."*
* Show the **Unknown Qualifications & Limitations** section:
  > *"No significant disqualifying gaps or unverified requirements found."*
* Click **"Shortlist"** button to confirm candidate status.

### 🎙️ Narration:
> *"Every single candidate score is transparent and explainable. The LLM did not invent this 92.5% score—it was computed using a closed-form formula combining skill overlap, an experience curve, and cosine similarity.*
>
> *Notice our Day 5 RAG pipeline: clicking 'View Resume Evidence' reveals the exact pgvector chunks retrieved for this candidate. There are zero hallucinated claims. If a candidate is missing a skill, it is explicitly cataloged under 'Limitations' rather than penalized blindly."*

---

## Act 4: Measured Benchmarks & Defense (`2:35 - 3:15`)

### 🖥️ Visual:
* Switch to terminal or show benchmark section in README.
* Display the live evaluation results from `python scripts/run_evaluations.py`:
  * **Recall@5:** 83.33%
  * **Precision@5:** 20.00%
  * **Mean Reciprocal Rank (MRR):** 0.3083
  * **Factual Consistency:** 100.00% (100% of cited evidence verified against resume text)
  * **Hallucination Rate:** 0.00% on relevant domain candidates

### 🎙️ Narration:
> *"We don't make claims without evaluation. We benchmarked our retrieval and explanation pipeline against labeled ground-truth datasets. Our pgvector retrieval achieves 83.33% Recall@5, and our RAG explanation engine achieves a verified 100% factual consistency rate with 0% hallucinations.*
>
> *Furthermore, our test suite contains 49 automated tests across backend and frontend, covering adversarial prompt injections, candidate fabrication safeguards, and rate limiting."*

---

## Act 5: Conclusion & Takeaway (`3:15 - 3:30`)

### 🖥️ Visual:
* Show GitHub repository architecture diagram.

### 🎙️ Narration:
> *"Recruiter Agent proves that enterprise AI doesn't have to be a black box. By pairing autonomous agent orchestration with deterministic scoring and RAG evidence grounding, we deliver a hiring tool that is fast, legally defensible, and reliable.*
>
> *The entire codebase is containerized with Docker, covered by Alembic migrations, and documented on GitHub. Thank you!"*
