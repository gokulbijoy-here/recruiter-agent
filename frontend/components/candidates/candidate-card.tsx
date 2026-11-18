"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Check, X, Bookmark, ExternalLink, Sparkles, Building2, MapPin, Briefcase, ChevronDown, ChevronUp, AlertCircle, Quote } from "lucide-react";
import { CandidateMatch } from "@/lib/types";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScoreBreakdownBar } from "@/components/candidates/score-breakdown-bar";
import { api } from "@/lib/api-client";

interface CandidateCardProps {
  match: CandidateMatch;
  onStatusChange?: (matchId: string, newStatus: "shortlisted" | "saved" | "rejected") => void;
}

export function CandidateCard({ match, onStatusChange }: CandidateCardProps) {
  const [currentStatus, setCurrentStatus] = useState(match.status);
  const [isUpdating, setIsUpdating] = useState(false);
  const [showEvidence, setShowEvidence] = useState(false);
  const [ragData, setRagData] = useState<{
    explanation?: string;
    evidence?: string[];
    limitations?: string[];
  }>({
    explanation: match.explanation,
    evidence: match.evidence,
    limitations: match.limitations
  });
  const [isLoadingRag, setIsLoadingRag] = useState(false);

  const handleFetchRagExplanation = async () => {
    if (!match.candidate_id || !match.job_id) return;
    setIsLoadingRag(true);
    try {
      const res = await api.explainCandidate(match.candidate_id, match.job_id);
      setRagData({
        explanation: res.explanation,
        evidence: res.evidence,
        limitations: res.limitations
      });
      setShowEvidence(true);
    } catch (err) {
      console.error("Failed to load RAG explanation:", err);
    } finally {
      setIsLoadingRag(false);
    }
  };

  const handleStatusUpdate = async (newStatus: "shortlisted" | "saved" | "rejected") => {
    setIsUpdating(true);
    try {
      await api.updateMatchStatus(match.id, newStatus);
      setCurrentStatus(newStatus);
      if (onStatusChange) {
        onStatusChange(match.id, newStatus);
      }
    } catch (err) {
      console.error("Failed to update status", err);
    } finally {
      setIsUpdating(false);
    }
  };

  const getScoreColor = (score: number) => {
    if (score >= 80) return "text-emerald-700 bg-emerald-50 border-emerald-300";
    if (score >= 65) return "text-blue-700 bg-blue-50 border-blue-300";
    return "text-amber-700 bg-amber-50 border-amber-300";
  };

  const getStatusBadgeVariant = (status: string) => {
    switch (status) {
      case "shortlisted": return "success";
      case "rejected": return "danger";
      case "saved": return "warning";
      default: return "secondary";
    }
  };

  const breakdown = match.breakdown || {
    required_skill_score: match.skill_score,
    preferred_skill_score: 80,
    experience_score: match.experience_score,
    semantic_score: match.semantic_score,
    weights: {}
  };

  return (
    <Card className="hover:border-slate-300 transition-all duration-200">
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 pb-4 border-b border-slate-100">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <h4 className="text-lg font-bold text-slate-900 tracking-tight">
              {match.candidate_name}
            </h4>
            <Badge variant={getStatusBadgeVariant(currentStatus)}>
              {currentStatus.toUpperCase()}
            </Badge>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 pt-0.5">
            <span className="flex items-center gap-1 font-medium text-slate-700">
              <Briefcase className="h-3.5 w-3.5 text-slate-400" />
              {match.candidate_role}
            </span>
            <span className="flex items-center gap-1">
              <Building2 className="h-3.5 w-3.5 text-slate-400" />
              {match.candidate_experience_years} years experience
            </span>
            <span className="flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5 text-slate-400" />
              {match.candidate_location}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className={`flex flex-col items-end px-3.5 py-1.5 rounded-xl border font-bold ${getScoreColor(match.overall_score)}`}>
            <span className="text-xs uppercase tracking-wider font-semibold opacity-80">Match Score</span>
            <span className="text-2xl leading-none">{match.overall_score.toFixed(1)}%</span>
          </div>
        </div>
      </div>

      <div className="py-4 space-y-3.5">
        <ScoreBreakdownBar breakdown={breakdown} />

        {/* Skills Tag Cloud */}
        <div className="space-y-2">
          {breakdown.matched_required_skills && breakdown.matched_required_skills.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs font-semibold text-slate-500 mr-1">Matched:</span>
              {breakdown.matched_required_skills.map((s, idx) => (
                <span key={idx} className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs bg-emerald-50 text-emerald-700 border border-emerald-200">
                  <Check className="h-3 w-3 text-emerald-600" />
                  {s}
                </span>
              ))}
            </div>
          )}

          {breakdown.missing_required_skills && breakdown.missing_required_skills.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs font-semibold text-slate-500 mr-1">Missing:</span>
              {breakdown.missing_required_skills.map((s, idx) => (
                <span key={idx} className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs bg-rose-50 text-rose-700 border border-rose-200">
                  <X className="h-3 w-3 text-rose-500" />
                  {s}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* AI Grounded Justification */}
        {(ragData.explanation || match.explanation) && (
          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs text-slate-700 leading-relaxed space-y-2">
            <div className="flex items-center justify-between pb-1 border-b border-slate-200/60">
              <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                <Sparkles className="h-3.5 w-3.5 text-blue-600" />
                AI Grounded Match Justification
              </div>
              <button
                type="button"
                onClick={() => setShowEvidence(!showEvidence)}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-600 hover:text-blue-800 transition-colors"
              >
                <span>{showEvidence ? "Hide Evidence" : "View Resume Evidence"}</span>
                {showEvidence ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
              </button>
            </div>
            <p>{ragData.explanation || match.explanation}</p>

            {/* Expandable Evidence Snippets */}
            {showEvidence && (
              <div className="pt-2 space-y-2.5 border-t border-slate-200/60 animate-in fade-in duration-200">
                <div className="font-semibold text-slate-800 text-[11px] flex items-center gap-1">
                  <Quote className="h-3 w-3 text-slate-400" />
                  Supporting Resume Evidence (pgvector Chunks):
                </div>
                {ragData.evidence && ragData.evidence.length > 0 ? (
                  <div className="space-y-1.5 pl-2 border-l-2 border-blue-400">
                    {ragData.evidence.map((ev, i) => (
                      <p key={i} className="text-[11px] text-slate-600 italic bg-white/70 p-1.5 rounded border border-slate-200/80">
                        "{ev}"
                      </p>
                    ))}
                  </div>
                ) : (
                  <div className="text-[11px] text-slate-500 italic flex items-center justify-between">
                    <span>Evidence citations not yet fetched.</span>
                    <button
                      type="button"
                      disabled={isLoadingRag}
                      onClick={handleFetchRagExplanation}
                      className="text-blue-600 hover:underline font-semibold"
                    >
                      {isLoadingRag ? "Retrieving chunks..." : "Retrieve Evidence via RAG"}
                    </button>
                  </div>
                )}

                {/* Unknown Qualifications / Potential Limitations */}
                {ragData.limitations && ragData.limitations.length > 0 && (
                  <div className="pt-1.5">
                    <div className="font-semibold text-amber-800 text-[11px] flex items-center gap-1 pb-1">
                      <AlertCircle className="h-3 w-3 text-amber-600" />
                      Unknown Qualifications & Potential Limitations:
                    </div>
                    <ul className="list-disc list-inside space-y-0.5 text-[11px] text-slate-600 pl-1">
                      {ragData.limitations.map((lim, i) => (
                        <li key={i}>{lim}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Decision Actions Bar */}
      <div className="flex items-center justify-between pt-3 border-t border-slate-100">
        <Link
          href={`/candidates/${match.candidate_id}`}
          className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800 transition-colors"
        >
          View Full Profile & Resume
          <ExternalLink className="h-3 w-3 ml-0.5" />
        </Link>

        <div className="flex items-center gap-2">
          <Button
            variant={currentStatus === "saved" ? "secondary" : "outline"}
            size="sm"
            disabled={isUpdating}
            onClick={() => handleStatusUpdate("saved")}
          >
            <Bookmark className="h-3.5 w-3.5 mr-1" />
            Save
          </Button>

          <Button
            variant={currentStatus === "rejected" ? "danger" : "outline"}
            size="sm"
            disabled={isUpdating}
            onClick={() => handleStatusUpdate("rejected")}
          >
            <X className="h-3.5 w-3.5 mr-1" />
            Reject
          </Button>

          <Button
            variant={currentStatus === "shortlisted" ? "primary" : "outline"}
            size="sm"
            disabled={isUpdating}
            onClick={() => handleStatusUpdate("shortlisted")}
          >
            <Check className="h-3.5 w-3.5 mr-1" />
            Shortlist
          </Button>
        </div>
      </div>
    </Card>
  );
}
