"""
Job Description Analyzer Service
Extracts structured technical requirements, skills, experience, and responsibilities
from unstructured job descriptions using Google Gemini API (google-genai SDK)
with a deterministic heuristic ontology parser fallback for offline testing.
"""

import json
import re
import logging
from typing import List, Optional, Dict, Any

from app.core.config import settings
from app.schemas.job import JobAnalyzeResponse

logger = logging.getLogger("recruiter_agent.job_analyzer")

# Tech ontology mapping for deterministic fallback
TECH_ONTOLOGY = {
    "languages": [
        "python", "typescript", "javascript", "go", "golang", "java", "c++", "c#",
        "rust", "ruby", "php", "sql", "bash", "html", "css"
    ],
    "frameworks": [
        "fastapi", "django", "flask", "react", "next.js", "nextjs", "vue", "angular",
        "node.js", "nodejs", "express", "tailwind css", "tailwind", "graphql", "rest", "spring boot"
    ],
    "databases": [
        "postgresql", "postgres", "pgvector", "mysql", "mongodb", "redis", "elasticsearch",
        "cassandra", "dynamodb", "sqlite", "snowflake"
    ],
    "devops_cloud": [
        "docker", "kubernetes", "k8s", "aws", "gcp", "azure", "terraform", "ci/cd",
        "github actions", "linux", "prometheus", "grafana"
    ],
    "ai_ml": [
        "pytorch", "tensorflow", "huggingface", "transformers", "langchain",
        "openai api", "scikit-learn", "nlp", "rag", "vector search", "deep learning"
    ]
}

CANONICAL_NAMES = {
    "python": "Python", "typescript": "TypeScript", "javascript": "JavaScript",
    "go": "Go", "golang": "Go", "java": "Java", "fastapi": "FastAPI",
    "django": "Django", "flask": "Flask", "react": "React", "next.js": "Next.js",
    "nextjs": "Next.js", "tailwind css": "Tailwind CSS", "tailwind": "Tailwind CSS",
    "postgresql": "PostgreSQL", "postgres": "PostgreSQL", "pgvector": "pgvector",
    "docker": "Docker", "kubernetes": "Kubernetes", "k8s": "Kubernetes",
    "aws": "AWS", "terraform": "Terraform", "redis": "Redis", "pytorch": "PyTorch",
    "langchain": "LangChain", "spring boot": "Spring Boot"
}


class JobAnalyzer:
    """
    Analyzes job descriptions into structured criteria using Google Gemini API
    with strict non-hallucination guardrails and heuristic fallback.
    """

    @classmethod
    async def analyze(cls, description: str) -> JobAnalyzeResponse:
        """
        Parses raw job description text into validated JobAnalyzeResponse schema.
        """
        if not description or len(description.strip()) < 20:
            raise ValueError("Job description text too short (minimum 20 characters required).")

        # 1. Attempt extraction via Google Gemini API if key is configured
        if settings.GEMINI_API_KEY and not settings.GEMINI_API_KEY.startswith("mock"):
            try:
                return await cls._analyze_with_gemini(description)
            except Exception as e:
                logger.warning(f"Gemini API analysis failed ({e}). Falling back to heuristic parser.")

        # 2. Attempt OpenAI fallback if configured
        if settings.OPENAI_API_KEY and not settings.OPENAI_API_KEY.startswith("mock"):
            try:
                return await cls._analyze_with_openai(description)
            except Exception as e:
                logger.warning(f"OpenAI fallback analysis failed ({e}).")

        # 3. Deterministic heuristic extraction
        return cls._analyze_with_heuristics(description)

    @classmethod
    async def _analyze_with_gemini(cls, description: str) -> JobAnalyzeResponse:
        """Invokes Google Gemini API via official google-genai SDK."""
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        prompt = (
            "You are an expert technical recruiting specialist and job description parser.\n"
            "Analyze the provided job description and extract structured requirements into JSON.\n\n"
            "CRITICAL RULES:\n"
            "1. Do NOT invent, assume, or hallucinate requirements that are absent from the text.\n"
            "2. If a field (e.g. maximum_experience, education_requirements, summary) is not explicitly stated in the job description, represent it as null.\n"
            "3. Separate mandatory requirements ('Must have', 'Required', 'Qualifications') into required_skills.\n"
            "4. Separate optional criteria ('Nice to have', 'Bonus', 'Preferred', 'Pluses') into preferred_skills.\n"
            "5. If experience is stated as '5+ years' or 'at least 5 years', minimum_experience is 5.\n"
            "6. Return STRICT valid JSON conforming to this schema:\n"
            "{\n"
            '  "title": "Normalized Job Title",\n'
            '  "summary": "Brief 1-2 sentence overview of the role, or null",\n'
            '  "required_skills": ["Skill1", "Skill2"],\n'
            '  "preferred_skills": ["Skill3", "Skill4"],\n'
            '  "minimum_experience": 5,\n'
            '  "maximum_experience": null,\n'
            '  "education_requirements": "Bachelor\'s degree in CS or null",\n'
            '  "location": "City, State or Remote",\n'
            '  "employment_type": "Full-time",\n'
            '  "responsibilities": ["Responsibility 1", "Responsibility 2"]\n'
            "}\n\n"
            f"JOB DESCRIPTION:\n{description}"
        )

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=settings.GEMINI_TEMPERATURE
            )
        )

        raw_json = response.text
        data = json.loads(raw_json)
        return JobAnalyzeResponse(**data)

    @classmethod
    async def _analyze_with_openai(cls, description: str) -> JobAnalyzeResponse:
        """OpenAI JSON mode fallback."""
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        system_prompt = (
            "You are an expert technical recruiting specialist. Extract structured hiring criteria into JSON. "
            "Do NOT invent requirements not present in the text. Return null for unspecified fields."
        )

        response = await client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Extract structured criteria:\n{description}"}
            ],
            response_format={"type": "json_object"},
            temperature=settings.LLM_TEMPERATURE
        )

        data = json.loads(response.choices[0].message.content)
        return JobAnalyzeResponse(**data)

    @classmethod
    def _analyze_with_heuristics(cls, text: str) -> JobAnalyzeResponse:
        """Deterministic ontology-based heuristic parser for offline and local test execution."""
        lower_text = text.lower()

        # 1. Job Title Extraction
        title = "Software Engineer"
        title_patterns = [
            (r"(senior|lead|staff|principal|junior)?\s*(ai|machine learning|ml)\s*(systems\s*)?(engineer|architect|scientist)", "AI / ML Engineer"),
            (r"(senior|lead|staff|principal|junior)?\s*(backend|back-end|api)\s*(software\s*)?(engineer|developer)", "Backend Engineer"),
            (r"(senior|lead|staff|principal|junior)?\s*(frontend|front-end|ui|web)\s*(software\s*)?(engineer|developer)", "Frontend Engineer"),
            (r"(senior|lead|staff|principal|junior)?\s*(full-stack|fullstack)\s*(software\s*)?(engineer|developer)", "Full-Stack Engineer"),
            (r"(senior|lead|staff|principal|junior)?\s*(devops|platform|cloud|infrastructure|sre)\s*(engineer|architect)", "DevOps Platform Engineer"),
            (r"(senior|lead|staff|principal|junior)?\s*(data)\s*(software\s*)?(engineer|architect|analyst)", "Data Engineer")
        ]
        seniority = ""
        if "staff" in lower_text or "principal" in lower_text:
            seniority = "Staff "
        elif "senior" in lower_text or "lead" in lower_text:
            seniority = "Senior "
        elif "junior" in lower_text:
            seniority = "Junior "

        for pattern, role_name in title_patterns:
            if re.search(pattern, lower_text):
                title = f"{seniority}{role_name}".strip()
                break

        # 2. Experience Detection
        min_exp = 0
        exp_match = re.search(r"(\d{1,2})\+?\s*(?:to\s*\d{1,2})?\s*years?(?:\s*of)?(?:\s+[\w\-]+){0,4}\s+experience", lower_text)
        if exp_match:
            try:
                min_exp = int(exp_match.group(1))
            except Exception:
                pass

        # 3. Location Detection
        location = "Remote"
        city = None
        if "san francisco" in lower_text or "sf" in lower_text:
            city = "San Francisco, CA"
        elif "new york" in lower_text or "nyc" in lower_text:
            city = "New York, NY"
        elif "austin" in lower_text:
            city = "Austin, TX"
        elif "seattle" in lower_text:
            city = "Seattle, WA"

        if city and "hybrid" in lower_text:
            location = f"{city} (Hybrid)"
        elif city:
            location = city
        elif "hybrid" in lower_text:
            location = "Hybrid / Remote"

        # 4. Education Detection
        education = None
        if "bachelor" in lower_text or "b.s." in lower_text or "bs degree" in lower_text:
            education = "Bachelor's degree in Computer Science or equivalent"
        elif "master" in lower_text or "m.s." in lower_text:
            education = "Master's degree in Computer Science or related field"
        elif "ph.d" in lower_text or "phd" in lower_text:
            education = "Ph.D. in Computer Science, AI, or related quantitative discipline"

        # 5. Skill Extraction & Separation (Required vs Preferred)
        pref_section_match = re.search(r"(preferred|nice to have|pluses|bonus|plus points?|optional)(.*?)(responsibilities|about|what we offer|$)", lower_text, re.DOTALL)
        pref_text = pref_section_match.group(2) if pref_section_match else ""

        found_skills = set()
        for category, skill_list in TECH_ONTOLOGY.items():
            for skill in skill_list:
                pattern = r"\b" + re.escape(skill) + r"\b"
                if re.search(pattern, lower_text):
                    canonical = CANONICAL_NAMES.get(skill, skill.title())
                    found_skills.add(canonical)

        required_skills = []
        preferred_skills = []

        for skill in sorted(found_skills):
            if pref_text and re.search(r"\b" + re.escape(skill.lower()) + r"\b", pref_text):
                preferred_skills.append(skill)
            else:
                required_skills.append(skill)

        # Ensure at least some required skills
        if not required_skills and preferred_skills:
            required_skills = preferred_skills
            preferred_skills = []

        return JobAnalyzeResponse(
            title=title,
            summary=f"Role focused on {title} with requirements in {', '.join(required_skills[:3])}." if required_skills else None,
            required_skills=required_skills,
            preferred_skills=preferred_skills,
            minimum_experience=min_exp,
            maximum_experience=None,
            education_requirements=education,
            location=location,
            employment_type="Full-time",
            responsibilities=[]
        )

    # Backward-compatible method alias
    parse_job_description = analyze


job_analyzer = JobAnalyzer()
