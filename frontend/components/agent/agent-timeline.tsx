"use client";

import React, { useState } from "react";
import { CheckCircle2, Clock, ChevronDown, ChevronRight, Terminal, Cpu } from "lucide-react";
import { ToolLogItem } from "@/lib/types";

interface AgentTimelineProps {
  logs: ToolLogItem[];
  status: "idle" | "running" | "completed" | "failed";
}

export function AgentTimeline({ logs, status }: AgentTimelineProps) {
  const [expandedIndices, setExpandedIndices] = useState<number[]>([]);

  const toggleExpand = (idx: number) => {
    setExpandedIndices(prev =>
      prev.includes(idx) ? prev.filter(i => i !== idx) : [...prev, idx]
    );
  };

  const getToolFriendlyName = (name: string) => {
    switch (name) {
      case "analyse_job_description": return "1. Analyze Job Description";
      case "search_candidates": return "2. Semantic Candidate Search";
      case "calculate_candidate_match": return "3. Deterministic Match Evaluation";
      case "shortlist_candidates": return "4. Shortlist & Filter Selection";
      case "explain_candidate_match": return "5. Grounded Evidence Explanation";
      default: return name;
    }
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-blue-600" />
          <h3 className="font-semibold text-slate-900 text-sm">Agent Execution Activity & Audit Trail</h3>
        </div>
        <div className="flex items-center gap-2">
          {status === "running" && (
            <span className="flex items-center gap-1.5 text-xs font-semibold text-blue-600 bg-blue-50 px-2.5 py-1 rounded-full border border-blue-200 animate-pulse">
              <span className="h-2 w-2 rounded-full bg-blue-600"></span>
              Agent Reasoning Active
            </span>
          )}
          {status === "completed" && (
            <span className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Workflow Completed
            </span>
          )}
        </div>
      </div>

      {logs.length === 0 ? (
        <div className="text-center py-8 text-sm text-slate-400">
          Agent has not started. Paste a job description and click "Find Candidates" to trigger autonomous workflow.
        </div>
      ) : (
        <div className="space-y-2.5">
          {logs.map((log, idx) => {
            const isExpanded = expandedIndices.includes(idx);
            return (
              <div
                key={idx}
                className="rounded-lg border border-slate-200 bg-slate-50 overflow-hidden text-xs transition-colors"
              >
                <div
                  className="flex items-center justify-between p-3 cursor-pointer hover:bg-slate-100 select-none"
                  onClick={() => toggleExpand(idx)}
                >
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-5 w-5 items-center justify-center rounded-full bg-blue-600 text-[10px] font-bold text-white">
                      {idx + 1}
                    </span>
                    <span className="font-semibold text-slate-800">
                      {getToolFriendlyName(log.tool_name)}
                    </span>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="flex items-center gap-1 text-slate-400 font-mono text-[11px]">
                      <Clock className="h-3 w-3" />
                      {log.execution_time_ms}ms
                    </span>
                    {isExpanded ? (
                      <ChevronDown className="h-4 w-4 text-slate-400" />
                    ) : (
                      <ChevronRight className="h-4 w-4 text-slate-400" />
                    )}
                  </div>
                </div>

                {isExpanded && (
                  <div className="p-3 border-t border-slate-200 bg-slate-900 text-slate-200 font-mono text-[11px] space-y-2 overflow-x-auto">
                    <div>
                      <span className="text-blue-400 font-bold block mb-1">Tool Input:</span>
                      <pre className="text-slate-300 leading-tight">
                        {JSON.stringify(log.input_parameters, null, 2)}
                      </pre>
                    </div>
                    <div className="pt-2 border-t border-slate-800">
                      <span className="text-emerald-400 font-bold block mb-1">Tool Output:</span>
                      <pre className="text-slate-300 leading-tight">
                        {JSON.stringify(log.output_result, null, 2)}
                      </pre>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
