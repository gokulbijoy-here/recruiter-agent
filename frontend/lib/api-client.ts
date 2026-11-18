import {
  CandidateSummary,
  CandidateDetail,
  JobCriteria,
  CandidateMatch,
  AgentRunResponse,
  AgentExecutionStatus,
  SystemStats
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers || {})
    },
    ...options
  });

  if (!res.ok) {
    const errorBody = await res.text();
    throw new Error(`API Error [${res.status}]: ${errorBody || res.statusText}`);
  }
  return res.json();
}

export const api = {
  // Stats & Health
  getHealth: () => fetchJson<{ status: string; environment: string }>("/health"),
  getStats: () => fetchJson<SystemStats>("/api/stats"),

  // Candidates
  listCandidates: (skip = 0, limit = 20) =>
    fetchJson<CandidateSummary[]>(`/api/candidates?skip=${skip}&limit=${limit}`),
  getCandidate: (id: string) => fetchJson<CandidateDetail>(`/api/candidates/${id}`),
  searchCandidates: (filter: { query: string; minimum_experience?: number; limit?: number }) =>
    fetchJson<CandidateSummary[]>("/api/candidates/search", {
      method: "POST",
      body: JSON.stringify(filter)
    }),

  // Jobs
  analyzeJob: (description: string) =>
    fetchJson<JobCriteria>("/api/jobs/analyze", {
      method: "POST",
      body: JSON.stringify({ description })
    }),
  listJobs: () => fetchJson<JobCriteria[]>("/api/jobs"),
  getJob: (id: string) => fetchJson<JobCriteria>(`/api/jobs/${id}`),

  // Matches
  getMatchesForJob: (jobId: string) =>
    fetchJson<CandidateMatch[]>(`/api/matches/job/${jobId}`),
  updateMatchStatus: (matchId: string, status: "pending" | "shortlisted" | "rejected" | "saved") =>
    fetchJson<CandidateMatch>(`/api/matches/${matchId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status })
    }),

  // Agent
  runAgent: (payload: { job_description: string; job_title?: string; max_shortlist_size?: number; min_score_threshold?: number }) =>
    fetchJson<AgentRunResponse>("/api/agent/run", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  getAgentStatus: (executionId: string) =>
    fetchJson<AgentExecutionStatus>(`/api/agent/${executionId}`),

  // RAG Explanations
  explainCandidate: (candidateId: string, jobId: string) =>
    fetchJson<{
      candidate_id: string;
      job_id: string;
      explanation: string;
      matched_skills: string[];
      missing_skills: string[];
      evidence: string[];
      limitations: string[];
    }>(`/api/candidates/${candidateId}/explain`, {
      method: "POST",
      body: JSON.stringify({ job_id: jobId })
    })
};
