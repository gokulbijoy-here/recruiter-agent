import React from "react";
import { ScoreBreakdown } from "@/lib/types";

interface ScoreBreakdownBarProps {
  breakdown: ScoreBreakdown;
  compact?: boolean;
}

export function ScoreBreakdownBar({ breakdown, compact = false }: ScoreBreakdownBarProps) {
  const req = breakdown.required_skill_score || 0;
  const pref = breakdown.preferred_skill_score || 0;
  const exp = breakdown.experience_score || 0;
  const sem = breakdown.semantic_score || 0;

  const metrics = [
    { label: "Req. Skills (40%)", score: req, color: "bg-blue-600" },
    { label: "Pref. Skills (15%)", score: pref, color: "bg-indigo-500" },
    { label: "Experience (20%)", score: exp, color: "bg-emerald-500" },
    { label: "Semantic Sim (25%)", score: sem, color: "bg-amber-500" },
  ];

  if (compact) {
    return (
      <div className="space-y-1.5 w-full">
        <div className="flex h-2 w-full overflow-hidden rounded-full bg-slate-100 gap-0.5">
          {metrics.map((m, i) => (
            <div
              key={i}
              className={`h-full ${m.color}`}
              style={{ width: `${m.score * 0.25}%` }}
              title={`${m.label}: ${m.score.toFixed(1)}%`}
            />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 w-full bg-slate-50 p-3.5 rounded-lg border border-slate-200">
      {metrics.map((m, i) => (
        <div key={i} className="space-y-1">
          <div className="flex justify-between text-xs text-slate-600">
            <span className="font-medium">{m.label}</span>
            <span className="font-bold text-slate-800">{m.score.toFixed(0)}%</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
            <div
              className={`h-full rounded-full ${m.color}`}
              style={{ width: `${m.score}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
