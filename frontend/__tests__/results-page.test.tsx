import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import CandidateResultsPage from "@/app/results/[jobId]/page";
import { api } from "@/lib/api-client";
import { CandidateMatch, JobCriteria } from "@/lib/types";

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useParams: () => ({
    jobId: "test-job-uuid-1",
  }),
  useRouter: () => ({
    push: vi.fn(),
    back: vi.fn(),
  }),
}));

// Mock api client
vi.mock("@/lib/api-client", () => ({
  api: {
    getJob: vi.fn(),
    getMatchesForJob: vi.fn(),
    updateMatchStatus: vi.fn(),
  },
}));

describe("Candidate Results Page", () => {
  const mockJob: JobCriteria = {
    id: "test-job-uuid-1",
    title: "Senior AI Backend Engineer",
    description: "Seeking a Python FastAPI backend developer with PostgreSQL and pgvector experience.",
    required_skills: ["Python", "FastAPI", "PostgreSQL"],
    preferred_skills: ["pgvector", "Docker"],
    minimum_experience: 5,
    location: "San Francisco, CA",
  };

  const mockMatches: CandidateMatch[] = [
    {
      id: "match-1",
      candidate_id: "cand-1",
      candidate_name: "Elena Rostova",
      candidate_role: "Senior AI Backend Engineer",
      candidate_location: "San Francisco, CA",
      candidate_experience_years: 6,
      job_id: "test-job-uuid-1",
      overall_score: 92.5,
      skill_score: 95.0,
      experience_score: 100.0,
      semantic_score: 88.0,
      breakdown: {
        required_skill_score: 95.0,
        preferred_skill_score: 85.0,
        experience_score: 100.0,
        semantic_score: 88.0,
        weights: {},
        matched_required_skills: ["Python", "FastAPI", "PostgreSQL"],
        missing_required_skills: [],
      },
      explanation: "Elena matches all required skills with 6 years experience.",
      status: "shortlisted",
    },
    {
      id: "match-2",
      candidate_id: "cand-2",
      candidate_name: "Carlos Mendez",
      candidate_role: "Junior Developer",
      candidate_location: "Remote",
      candidate_experience_years: 2,
      job_id: "test-job-uuid-1",
      overall_score: 55.0,
      skill_score: 50.0,
      experience_score: 40.0,
      semantic_score: 60.0,
      breakdown: {
        required_skill_score: 50.0,
        preferred_skill_score: 30.0,
        experience_score: 40.0,
        semantic_score: 60.0,
        weights: {},
        matched_required_skills: ["Python"],
        missing_required_skills: ["FastAPI", "PostgreSQL"],
      },
      explanation: "Carlos lacks required experience and database skills.",
      status: "rejected",
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders job title, requirements, and candidate cards on load", async () => {
    vi.mocked(api.getJob).mockResolvedValueOnce(mockJob);
    vi.mocked(api.getMatchesForJob).mockResolvedValueOnce(mockMatches);

    render(<CandidateResultsPage />);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Senior AI Backend Engineer" })).toBeInTheDocument();
      expect(screen.getByText(/Min Experience:/i)).toBeInTheDocument();
      expect(screen.getByText("Elena Rostova")).toBeInTheDocument();
      expect(screen.getByText("Carlos Mendez")).toBeInTheDocument();
    });
  });

  it("filters candidate results when clicking status filter tabs", async () => {
    vi.mocked(api.getJob).mockResolvedValueOnce(mockJob);
    vi.mocked(api.getMatchesForJob).mockResolvedValueOnce(mockMatches);

    render(<CandidateResultsPage />);

    await waitFor(() => {
      expect(screen.getByText("Elena Rostova")).toBeInTheDocument();
      expect(screen.getByText("Carlos Mendez")).toBeInTheDocument();
    });

    // Click "Shortlisted" tab
    const shortlistedTab = screen.getByRole("button", { name: /shortlisted \(1\)/i });
    fireEvent.click(shortlistedTab);

    expect(screen.getByText("Elena Rostova")).toBeInTheDocument();
    expect(screen.queryByText("Carlos Mendez")).not.toBeInTheDocument();

    // Click "Rejected" tab
    const rejectedTab = screen.getByRole("button", { name: /rejected \(1\)/i });
    fireEvent.click(rejectedTab);

    expect(screen.queryByText("Elena Rostova")).not.toBeInTheDocument();
    expect(screen.getByText("Carlos Mendez")).toBeInTheDocument();
  });

  it("shows empty state message when a filtered category has zero candidates", async () => {
    vi.mocked(api.getJob).mockResolvedValueOnce(mockJob);
    vi.mocked(api.getMatchesForJob).mockResolvedValueOnce(mockMatches);

    render(<CandidateResultsPage />);

    await waitFor(() => {
      expect(screen.getByText("Elena Rostova")).toBeInTheDocument();
    });

    // Click "Saved" tab (has 0 candidates)
    const savedTab = screen.getByRole("button", { name: /saved \(0\)/i });
    fireEvent.click(savedTab);

    expect(screen.getByText(/no candidates found in this view/i)).toBeInTheDocument();
  });
});
