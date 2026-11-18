export interface CandidateSummary {
  id: string;
  name: string;
  email: string;
  location: string;
  experience_years: number;
  current_role: string;
  skills: string[];
  semantic_distance?: number | null;
}

export interface CandidateDetail extends CandidateSummary {
  education: string;
  resume_text: string;
  created_at?: string;
}

export interface JobCriteria {
  id?: string;
  title: string;
  description: string;
  required_skills: string[];
  preferred_skills: string[];
  minimum_experience: number;
  location: string;
  education_requirements?: string;
}

export interface ScoreBreakdown {
  required_skill_score: number;
  preferred_skill_score: number;
  experience_score: number;
  semantic_score: number;
  weights: Record<string, number>;
  matched_required_skills?: string[];
  missing_required_skills?: string[];
  matched_preferred_skills?: string[];
  missing_preferred_skills?: string[];
}

export interface CandidateMatch {
  id: string;
  candidate_id: string;
  candidate_name: string;
  candidate_role: string;
  candidate_location: string;
  candidate_experience_years: number;
  job_id: string;
  overall_score: number;
  skill_score: number;
  experience_score: number;
  semantic_score: number;
  breakdown: ScoreBreakdown;
  explanation: string;
  evidence?: string[];
  limitations?: string[];
  status: "pending" | "shortlisted" | "rejected" | "saved";
  created_at?: string;
}

export interface ToolLogItem {
  tool_name: string;
  input_parameters: Record<string, any>;
  output_result: Record<string, any>;
  execution_time_ms: number;
  created_at?: string;
}

export interface AgentRunResponse {
  execution_id: string;
  job_id: string;
  status: "running" | "completed" | "failed" | "timeout_aborted";
  turn_count: number;
  total_tokens: number;
  shortlisted_count: number;
  matches: Array<{
    candidate_id: string;
    candidate_name: string;
    overall_score: number;
    status: string;
  }>;
  execution_log?: string;
  created_at: string;
}

export interface AgentExecutionStatus {
  id: string;
  job_id: string;
  status: "running" | "completed" | "failed" | "timeout_aborted";
  turn_count: number;
  total_tokens: number;
  tool_calls: Array<Record<string, any>>;
  logs: ToolLogItem[];
  execution_log?: string;
  created_at: string;
}

export interface SystemStats {
  total_candidates: number;
  total_jobs: number;
  total_matches_computed: number;
  total_shortlisted: number;
}
