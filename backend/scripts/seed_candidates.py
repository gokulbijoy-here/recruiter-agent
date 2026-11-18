"""
Seed script populating 20 rich, diverse, realistic candidate profiles.
Can be executed synchronously via:
    python scripts/seed_candidates.py
"""
import sys
import os
import math
import hashlib
from datetime import datetime, timezone

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import sync_engine, Base, SyncSessionLocal
from app.models.candidate import Candidate
from app.services.embedding_service import embedding_service
from app.config import settings

# Sample 20 Realistic Candidate Profiles across multiple tech disciplines
SEED_CANDIDATES = [
    {
        "name": "Elena Rostova",
        "email": "elena.rostova@techmail.com",
        "location": "San Francisco, CA (Hybrid)",
        "experience_years": 6,
        "education": "B.S. in Computer Science, UC Berkeley",
        "current_role": "Senior AI Backend Engineer",
        "skills": ["Python", "FastAPI", "PostgreSQL", "pgvector", "Docker", "LangChain", "Redis"],
        "resume_text": (
            "Senior Backend Engineer with 6 years of experience specializing in high-throughput Python microservices "
            "and vector search systems. Built and scaled RAG pipelines using FastAPI, PostgreSQL with pgvector, and LangChain. "
            "Led database optimization project that migrated 25 million records from Elasticsearch to PostgreSQL pgvector, "
            "slashing search latency by 45% and annual infrastructure costs by $120k. Expert in async Python, connection pooling, "
            "and Docker containerization. Mentored 4 junior engineers and championed automated CI/CD unit testing."
        )
    },
    {
        "name": "Marcus Vance",
        "email": "marcus.vance@cloudops.net",
        "location": "Austin, TX (Remote)",
        "experience_years": 8,
        "education": "B.S. in Information Systems, UT Austin",
        "current_role": "Staff Platform & DevOps Engineer",
        "skills": ["Kubernetes", "AWS", "Terraform", "Docker", "CI/CD", "Go", "Python", "Prometheus"],
        "resume_text": (
            "Staff DevOps and Infrastructure Engineer with 8 years architecting resilient cloud infrastructure across AWS. "
            "Designed and maintained multi-region Kubernetes clusters (EKS) serving 10M daily active users with 99.99% uptime. "
            "Authored Terraform modules automating zero-trust IAM and VPC provisioning. Built automated GitHub Actions CI/CD "
            "pipelines that reduced deployment cycle times from 4 hours to 12 minutes. Proficient in Go and Python systems automation."
        )
    },
    {
        "name": "Sophia Chen",
        "email": "sophia.chen@frontendcraft.io",
        "location": "New York, NY (Hybrid)",
        "experience_years": 5,
        "education": "B.A. in Computer Science & Interaction Design, NYU",
        "current_role": "Senior Frontend Engineer",
        "skills": ["React", "Next.js", "TypeScript", "Tailwind CSS", "shadcn/ui", "GraphQL", "Jest"],
        "resume_text": (
            "Senior Frontend Engineer with 5 years focused on modern web applications using React, Next.js 14, and TypeScript. "
            "Architected the design system at an enterprise SaaS company utilizing Tailwind CSS and Radix/shadcn primitives. "
            "Optimized Core Web Vitals resulting in a 35% reduction in Largest Contentful Paint (LCP). Deep expertise in server "
            "components, optimistic UI updates, responsive layouts, and cross-browser accessibility (WCAG 2.1 AA)."
        )
    },
    {
        "name": "Devon Patel",
        "email": "devon.patel@fullstackai.org",
        "location": "Seattle, WA (Remote)",
        "experience_years": 4,
        "education": "B.S. in Software Engineering, University of Washington",
        "current_role": "Full-Stack AI Engineer",
        "skills": ["Python", "FastAPI", "React", "TypeScript", "PostgreSQL", "OpenAI API", "Tailwind CSS"],
        "resume_text": (
            "Full-Stack AI Engineer with 4 years building end-to-end LLM applications. Developed customer-facing AI workflow "
            "builders using Next.js on the frontend and FastAPI on the backend. Integrated OpenAI tool-calling functions "
            "for automated document analysis and CRM updates. Implemented relational data models in PostgreSQL using SQLAlchemy "
            "and Alembic. Passionate about sleek UX and robust API error boundaries."
        )
    },
    {
        "name": "Dr. Aris Thorne",
        "email": "aris.thorne@deeplearninglab.com",
        "location": "Boston, MA (Hybrid)",
        "experience_years": 7,
        "education": "Ph.D. in Computer Science (NLP), MIT",
        "current_role": "Lead Research Scientist / ML Engineer",
        "skills": ["Python", "PyTorch", "HuggingFace", "Transformers", "pgvector", "Sentence-Transformers", "MLOps"],
        "resume_text": (
            "Machine Learning Scientist with 7 years of industrial research experience in applied NLP and information retrieval. "
            "Fine-tuned transformer models for domain-specific dense passage retrieval and cross-encoder re-ranking. "
            "Benchmarked and deployed embedding pipelines using sentence-transformers (all-MiniLM-L6-v2) and pgvector for semantic search. "
            "Published 4 papers at ACL and EMNLP. Expert in PyTorch distributed training and embedding quantization."
        )
    },
    {
        "name": "Chloe Dupont",
        "email": "chloe.dupont@datawave.eu",
        "location": "Chicago, IL (Remote)",
        "experience_years": 3,
        "education": "B.S. in Computer Science, University of Illinois",
        "current_role": "Backend Developer",
        "skills": ["Python", "Django", "PostgreSQL", "REST APIs", "Git", "Docker"],
        "resume_text": (
            "Backend Developer with 3 years constructing scalable web APIs using Python and Django. Managed relational "
            "databases with PostgreSQL, writing complex queries and optimizing indexing strategies. Containerized local "
            "environments using Docker and Docker Compose. Collaborated closely with product managers and QA engineers."
        )
    },
    {
        "name": "Liam Gallagher",
        "email": "liam.gallagher@sysarch.io",
        "location": "Remote",
        "experience_years": 10,
        "education": "B.S. in Electrical & Computer Engineering, Georgia Tech",
        "current_role": "Principal Distributed Systems Architect",
        "skills": ["Go", "Python", "PostgreSQL", "Kubernetes", "Kafka", "Redis", "Distributed Systems"],
        "resume_text": (
            "Principal Architect with a decade of leadership in distributed event-driven systems and real-time streaming architectures. "
            "Designed distributed message queues with Apache Kafka handling 50k events/sec. Designed multi-tenant database "
            "isolation strategies across PostgreSQL clusters. Guided engineering teams through zero-downtime migrations."
        )
    },
    {
        "name": "Maya Lin",
        "email": "maya.lin@uicrafters.com",
        "location": "San Francisco, CA (In-Office)",
        "experience_years": 2,
        "education": "B.S. in Informatics, UC Irvine",
        "current_role": "Junior Frontend Developer",
        "skills": ["JavaScript", "TypeScript", "React", "HTML/CSS", "Tailwind CSS", "Figma"],
        "resume_text": (
            "Junior Frontend Developer with 2 years of professional experience building web dashboards in React and TypeScript. "
            "Converted high-fidelity Figma designs into pixel-perfect, accessible UI components with Tailwind CSS. "
            "Assisted in integrating RESTful APIs and state management using TanStack Query. Strong eye for typography and visual balance."
        )
    },
    {
        "name": "Carlos Mendez",
        "email": "carlos.mendez@cloudnative.dev",
        "location": "Denver, CO (Hybrid)",
        "experience_years": 5,
        "education": "B.S. in Computer Engineering, Colorado School of Mines",
        "current_role": "DevOps & Cloud Engineer",
        "skills": ["AWS", "Docker", "Kubernetes", "Terraform", "Python", "Bash", "GitHub Actions"],
        "resume_text": (
            "DevOps Engineer with 5 years optimizing cloud infrastructure and build pipelines. Automated multi-account AWS "
            "deployments using Terraform. Managed container deployments with Docker and Kubernetes Helm charts. Built automated "
            "security scanning tools in Python to audit container vulnerabilities."
        )
    },
    {
        "name": "Amina Al-Mansoor",
        "email": "amina.mansoor@aiintegrations.org",
        "location": "San Jose, CA (Hybrid)",
        "experience_years": 5,
        "education": "M.S. in Artificial Intelligence, Stanford University",
        "current_role": "Senior Applied AI Engineer",
        "skills": ["Python", "FastAPI", "OpenAI API", "pgvector", "LangChain", "PostgreSQL", "Pydantic"],
        "resume_text": (
            "Applied AI Engineer with 5 years experience creating production LLM agent architectures and semantic search systems. "
            "Built autonomous tool-calling workflows using FastAPI, Pydantic validation, and OpenAI function calling. "
            "Implemented hybrid search systems pairing pgvector embeddings with lexical BM25 filtering, improving precision by 28%. "
            "Passionate about guardrails, prompt evaluation, and AI safety."
        )
    },
    {
        "name": "Tariq Washington",
        "email": "tariq.w@secdev.io",
        "location": "Washington, DC (Remote)",
        "experience_years": 7,
        "education": "B.S. in Cybersecurity, University of Maryland",
        "current_role": "Senior Security & Systems Engineer",
        "skills": ["Python", "Linux", "Docker", "AWS", "OAuth2", "Cryptography", "PostgreSQL"],
        "resume_text": (
            "Senior Security Engineer with 7 years hardening enterprise web applications and cloud infrastructure. "
            "Implemented role-based access control (RBAC), OAuth2/OIDC token verification, and automated vulnerability scanning. "
            "Conducted penetration testing on Python and Node.js microservices. Deep familiarity with HIPAA and SOC2 compliance."
        )
    },
    {
        "name": "Hanna Lindqvist",
        "email": "hanna.lindqvist@nordictech.se",
        "location": "Remote",
        "experience_years": 6,
        "education": "M.S. in Computer Science, KTH Royal Institute of Technology",
        "current_role": "Senior Full-Stack Engineer",
        "skills": ["TypeScript", "Next.js", "React", "Node.js", "PostgreSQL", "Prisma", "Docker"],
        "resume_text": (
            "Senior Full-Stack Engineer with 6 years building high-impact B2B SaaS platforms. Fluent across the TypeScript stack "
            "from React and Next.js frontends to Node.js backend services. Designed relational schemas in PostgreSQL and "
            "implemented robust end-to-end testing with Playwright and Vitest. Led internationalization (i18n) across 8 locales."
        )
    },
    {
        "name": "Vikram Malhotra",
        "email": "vikram.m@bigdataops.com",
        "location": "Atlanta, GA (Hybrid)",
        "experience_years": 9,
        "education": "M.S. in Computer Science, Georgia Tech",
        "current_role": "Staff Data Engineer",
        "skills": ["Python", "PostgreSQL", "Apache Spark", "Airflow", "Kafka", "SQL", "Snowflake"],
        "resume_text": (
            "Staff Data Engineer with 9 years developing enterprise data platforms and real-time ETL pipelines. "
            "Engineered streaming data ingestion pipelines in Kafka and Spark processing over 10TB of event data daily. "
            "Tuned complex PostgreSQL analytical queries and materialized views. Built Airflow DAGs for automated ML data feature pipelines."
        )
    },
    {
        "name": "Rachel Goldberg",
        "email": "rachel.goldberg@uxfront.com",
        "location": "Los Angeles, CA (Remote)",
        "experience_years": 4,
        "education": "B.A. in Media Arts & Computer Science, UCLA",
        "current_role": "Frontend React Developer",
        "skills": ["React", "TypeScript", "Next.js", "Tailwind CSS", "Redux", "Storybook"],
        "resume_text": (
            "Frontend Engineer with 4 years specializing in interactive web tools and client-side performance optimization. "
            "Developed reusable UI component libraries documented in Storybook. Integrated complex state management using "
            "Redux Toolkit and Zustand. Experienced with Tailwind CSS, micro-interactions, and mobile-first responsive design."
        )
    },
    {
        "name": "Samuel O'Connor",
        "email": "sam.oconnor@backendscale.ie",
        "location": "Remote",
        "experience_years": 5,
        "education": "B.S. in Computer Science, Trinity College Dublin",
        "current_role": "Python Backend Engineer",
        "skills": ["Python", "FastAPI", "SQLAlchemy", "PostgreSQL", "Docker", "Pytest", "Git"],
        "resume_text": (
            "Backend Engineer with 5 years building resilient microservices using Python, FastAPI, and SQLAlchemy. "
            "Architected database schemas, migrations, and relationship models in PostgreSQL. Implemented rigorous test suites "
            "using Pytest achieving 92% code coverage. Containerized applications with Docker for seamless CI deployments."
        )
    },
    {
        "name": "Nadia Morozova",
        "email": "nadia.m@mlsystems.ai",
        "location": "Seattle, WA (Hybrid)",
        "experience_years": 4,
        "education": "M.S. in Data Science, University of Washington",
        "current_role": "Machine Learning Engineer",
        "skills": ["Python", "PyTorch", "scikit-learn", "FastAPI", "pgvector", "SQL", "Docker"],
        "resume_text": (
            "Machine Learning Engineer with 4 years deploying machine learning models into production environments. "
            "Trained recommendation systems and tabular models using scikit-learn and PyTorch. Exposed inference APIs "
            "via FastAPI with sub-30ms latency. Leveraged pgvector for fast similarity lookups of candidate embeddings."
        )
    },
    {
        "name": "Kenji Takahashi",
        "email": "kenji.takahashi@webcraft.jp",
        "location": "Remote",
        "experience_years": 7,
        "education": "B.S. in Information Science, University of Tokyo",
        "current_role": "Senior Full-Stack Developer",
        "skills": ["TypeScript", "React", "Next.js", "Node.js", "GraphQL", "PostgreSQL", "Tailwind CSS"],
        "resume_text": (
            "Senior Full-Stack Developer with 7 years delivering web platforms from inception to scale. Expert in TypeScript, "
            "Next.js App Router, and server actions. Designed normalized PostgreSQL databases and GraphQL APIs. "
            "Advocate for test-driven development (TDD), clean architecture, and rapid prototyping."
        )
    },
    {
        "name": "Zoe Kravitz-Smith",
        "email": "zoe.ks@clouddevs.org",
        "location": "Portland, OR (Remote)",
        "experience_years": 3,
        "education": "B.S. in Computer Science, Oregon State University",
        "current_role": "Junior Platform / DevOps Engineer",
        "skills": ["Docker", "Kubernetes", "AWS", "Bash", "Python", "CI/CD"],
        "resume_text": (
            "DevOps Engineer with 3 years supporting containerized workloads and CI/CD automation. Automated deployments "
            "with GitHub Actions and ArgoCD. Configured AWS EC2, S3, and RDS resources. Wrote Python and Bash scripts "
            "for daily log rotation and cluster health monitoring."
        )
    },
    {
        "name": "Arthur Pendelton",
        "email": "arthur.p@aiarchitects.com",
        "location": "San Francisco, CA (Hybrid)",
        "experience_years": 11,
        "education": "M.S. in Computer Science, Carnegie Mellon University",
        "current_role": "Staff AI Systems Architect",
        "skills": ["Python", "FastAPI", "pgvector", "PostgreSQL", "Docker", "Kubernetes", "System Architecture", "OpenAI API"],
        "resume_text": (
            "Staff AI Architect with 11 years leading engineering teams building distributed AI platforms. "
            "Architected production AI agent systems coordinating multi-step LLM workflows and vector search with pgvector. "
            "Spearheaded database scalability initiatives handling tens of millions of candidate profiles with sub-second queries. "
            "Strong mentor and technical strategist."
        )
    },
    {
        "name": "Fatima Zahra",
        "email": "fatima.zahra@backendcore.net",
        "location": "Remote",
        "experience_years": 4,
        "education": "B.S. in Software Engineering, Al Akhawayn University",
        "current_role": "Backend API Engineer",
        "skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "Git", "REST APIs"],
        "resume_text": (
            "Backend Engineer with 4 years building secure RESTful APIs with Python and FastAPI. Designed relational "
            "database schemas in PostgreSQL, implemented caching layers with Redis, and containerized services using Docker. "
            "Passionate about clean code, API documentation (Swagger/OpenAPI), and defensive input validation."
        )
    }
]

def seed_database(force_reembed: bool = False):
    print(f"[{datetime.now(timezone.utc).isoformat()}] Initializing Database Schema...")
    Base.metadata.create_all(bind=sync_engine)

    session = SyncSessionLocal()
    try:
        existing_count = session.query(Candidate).count()
        if existing_count >= len(SEED_CANDIDATES) and not force_reembed:
            print(f"Database already populated with {existing_count} candidates. Skipping seed (use --reindex to update vectors).")
            return

        if force_reembed and existing_count > 0:
            print(f"Re-indexing embeddings for {existing_count} existing candidates using EmbeddingService...")
            candidates = session.query(Candidate).all()
            for cand in candidates:
                search_text = (
                    f"Title: {cand.current_role}. Skills: {', '.join(cand.skills)}. "
                    f"Experience: {cand.experience_years} years. Resume: {cand.resume_text}"
                )
                cand.embedding = embedding_service.embed_text(search_text)
            session.commit()
            print("Successfully updated all candidate embeddings.")
            return

        print(f"Seeding {len(SEED_CANDIDATES)} candidates into database...")
        for cand_data in SEED_CANDIDATES:
            # Check if candidate email already exists
            existing = session.query(Candidate).filter(Candidate.email == cand_data["email"]).first()
            if existing:
                continue

            # Generate semantic 384-d normalized vector representation
            search_text = (
                f"Title: {cand_data['current_role']}. Skills: {', '.join(cand_data['skills'])}. "
                f"Experience: {cand_data['experience_years']} years. Resume: {cand_data['resume_text']}"
            )
            embedding = embedding_service.embed_text(search_text)

            candidate = Candidate(
                name=cand_data["name"],
                email=cand_data["email"],
                location=cand_data["location"],
                experience_years=cand_data["experience_years"],
                education=cand_data["education"],
                current_role=cand_data["current_role"],
                resume_text=cand_data["resume_text"],
                skills=cand_data["skills"],
                embedding=embedding
            )
            session.add(candidate)

        session.commit()
        total = session.query(Candidate).count()
        print(f"Successfully seeded database! Total candidates: {total}")
    except Exception as e:
        session.rollback()
        print(f"Error seeding database: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    force = "--reindex" in sys.argv or "--force" in sys.argv
    seed_database(force_reembed=force)
