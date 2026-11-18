import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import AgentPage from "@/app/agent/page";
import { api } from "@/lib/api-client";

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    back: vi.fn(),
  }),
}));

// Mock api client
vi.mock("@/lib/api-client", () => ({
  api: {
    analyzeJob: vi.fn(),
    runAgent: vi.fn(),
    getAgentStatus: vi.fn(),
  },
}));

describe("Recruiter Agent Console Page", () => {
  it("renders agent console with title and template buttons", () => {
    render(<AgentPage />);

    expect(screen.getByText("Recruiter Agent Console")).toBeInTheDocument();
    expect(screen.getByText("AI")).toBeInTheDocument();
    expect(screen.getByText("Frontend")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /find candidates/i })).toBeInTheDocument();
  });

  it("switches template text when a template button is clicked", () => {
    render(<AgentPage />);

    const frontendPill = screen.getByRole("button", { name: "Frontend" });
    fireEvent.click(frontendPill);

    const textarea = screen.getByRole("textbox") as HTMLTextAreaElement;
    expect(textarea.value).toContain("Senior Frontend Engineer");
  });

  it("handles successful agent execution and displays progress", async () => {
    const mockRunResponse = {
      execution_id: "exec-101",
      job_id: "job-202",
      status: "completed" as const,
      turn_count: 5,
      total_tokens: 1200,
      shortlisted_count: 3,
      matches: [
        { candidate_id: "c1", candidate_name: "Elena Rostova", overall_score: 91.5, status: "shortlisted" },
      ],
      execution_log: "Completed in 5 turns.",
    };

    const mockStatusResponse = {
      id: "exec-101",
      job_id: "job-202",
      status: "completed" as const,
      turn_count: 5,
      total_tokens: 1200,
      tool_calls: [],
      logs: [
        {
          id: "log-1",
          tool_name: "analyze_job_description",
          input_parameters: {},
          output_result: { job_title: "Senior AI Backend Engineer" },
          execution_time_ms: 120.0,
          created_at: new Date().toISOString(),
        },
      ],
      execution_log: "Done",
      created_at: new Date().toISOString(),
    };

    vi.mocked(api.runAgent).mockResolvedValueOnce(mockRunResponse);
    vi.mocked(api.getAgentStatus).mockResolvedValueOnce(mockStatusResponse);

    render(<AgentPage />);

    const runBtn = screen.getByRole("button", { name: /find candidates/i });
    fireEvent.click(runBtn);

    await waitFor(() => {
      expect(api.runAgent).toHaveBeenCalled();
      expect(api.getAgentStatus).toHaveBeenCalledWith("exec-101");
    });
  });

  it("displays error message when agent run API fails", async () => {
    vi.mocked(api.runAgent).mockRejectedValueOnce(new Error("Network connection refused"));

    render(<AgentPage />);

    const runBtn = screen.getByRole("button", { name: /find candidates/i });
    fireEvent.click(runBtn);

    await waitFor(() => {
      expect(screen.getByText(/Network connection refused/i)).toBeInTheDocument();
    });
  });
});
