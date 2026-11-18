import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { CandidateCard } from "@/components/candidates/candidate-card";
import { CandidateMatch } from "@/lib/types";
import { api } from "@/lib/api-client";

// Mock api client
vi.mock("@/lib/api-client", () => ({
  api: {
    updateMatchStatus: vi.fn().mockResolvedValue({ status: "success" }),
    explainCandidate: vi.fn(),
  },
}));

describe("CandidateCard Component", () => {
  const mockMatch: CandidateMatch = {
    id: "match-123",
    candidate_id: "cand-456",
    candidate_name: "Elena Rostova",
    candidate_role: "Senior AI Backend Engineer",
    candidate_location: "San Francisco, CA",
    candidate_experience_years: 6,
    job_id: "job-789",
    overall_score: 91.5,
    skill_score: 95.0,
    experience_score: 100.0,
    semantic_score: 88.0,
    breakdown: {
      required_skill_score: 95.0,
      preferred_skill_score: 85.0,
      experience_score: 100.0,
      semantic_score: 88.0,
      weights: {},
      matched_required_skills: ["Python", "FastAPI", "pgvector"],
      missing_required_skills: ["Snowflake"],
    },
    explanation: "Elena Rostova brings 6 years of verified FastAPI and vector search experience.",
    evidence: [
      "Built and scaled RAG pipelines using FastAPI, PostgreSQL with pgvector.",
      "Migrated 25 million records to pgvector slashing latency by 45%."
    ],
    limitations: ["Snowflake experience is unverified in profile."],
    status: "pending",
  };

  it("renders candidate name, role, and deterministic score accurately", () => {
    render(<CandidateCard match={mockMatch} />);

    expect(screen.getByText("Elena Rostova")).toBeInTheDocument();
    expect(screen.getByText("Senior AI Backend Engineer")).toBeInTheDocument();
    expect(screen.getByText("91.5%")).toBeInTheDocument();
    expect(screen.getByText("6 years experience")).toBeInTheDocument();
  });

  it("displays verified matched skills and missing skills badges", () => {
    render(<CandidateCard match={mockMatch} />);

    expect(screen.getByText("Python")).toBeInTheDocument();
    expect(screen.getByText("FastAPI")).toBeInTheDocument();
    expect(screen.getByText("pgvector")).toBeInTheDocument();
    expect(screen.getByText("Snowflake")).toBeInTheDocument();
  });

  it("displays AI match justification and expands resume evidence accordion", () => {
    render(<CandidateCard match={mockMatch} />);

    // Explanation is visible
    expect(screen.getByText(/Elena Rostova brings 6 years of verified FastAPI/i)).toBeInTheDocument();

    // Accordion toggle button exists
    const toggleBtn = screen.getByRole("button", { name: /view resume evidence/i });
    expect(toggleBtn).toBeInTheDocument();

    // Evidence starts collapsed
    expect(screen.queryByText(/Migrated 25 million records to pgvector/i)).not.toBeInTheDocument();

    // Click to expand evidence
    fireEvent.click(toggleBtn);

    // Evidence and limitations are now visible
    expect(screen.getByText(/Migrated 25 million records to pgvector/i)).toBeInTheDocument();
    expect(screen.getByText(/Snowflake experience is unverified in profile/i)).toBeInTheDocument();
  });

  it("triggers status update callbacks when Shortlist or Reject buttons are clicked", async () => {
    const handleStatusChange = vi.fn();
    render(<CandidateCard match={mockMatch} onStatusChange={handleStatusChange} />);

    const shortlistBtn = screen.getByRole("button", { name: /shortlist/i });
    const rejectBtn = screen.getByRole("button", { name: /reject/i });

    expect(shortlistBtn).toBeInTheDocument();
    expect(rejectBtn).toBeInTheDocument();

    fireEvent.click(shortlistBtn);
    await waitFor(() => {
      expect(handleStatusChange).toHaveBeenCalledWith("match-123", "shortlisted");
    });

    fireEvent.click(rejectBtn);
    await waitFor(() => {
      expect(handleStatusChange).toHaveBeenCalledWith("match-123", "rejected");
    });
  });
});
