"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Briefcase, MapPin, CheckCircle, ShieldCheck, Filter, Users } from "lucide-react";
import { CandidateCard } from "@/components/candidates/candidate-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api-client";
import { CandidateMatch, JobCriteria } from "@/lib/types";

export default function CandidateResultsPage() {
  const params = useParams();
  const jobId = params?.jobId as string;

  const [job, setJob] = useState<JobCriteria | null>(null);
  const [matches, setMatches] = useState<CandidateMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedTab, setSelectedTab] = useState<"all" | "shortlisted" | "saved" | "rejected">("all");

  useEffect(() => {
    async function loadResults() {
      if (!jobId) return;
      try {
        const [jobData, matchData] = await Promise.all([
          api.getJob(jobId).catch(() => null),
          api.getMatchesForJob(jobId).catch(() => [])
        ]);
        setJob(jobData);
        setMatches(matchData);
      } catch (err) {
        console.error("Failed to load candidate results:", err);
      } finally {
        setLoading(false);
      }
    }
    loadResults();
  }, [jobId]);

  const handleStatusChange = (matchId: string, newStatus: "shortlisted" | "saved" | "rejected") => {
    setMatches(prev =>
      prev.map(m => (m.id === matchId ? { ...m, status: newStatus } : m))
    );
  };

  const filteredMatches = matches.filter(m => {
    if (selectedTab === "all") return true;
    return m.status === selectedTab;
  });

  const shortlistedCount = matches.filter(m => m.status === "shortlisted").length;
  const savedCount = matches.filter(m => m.status === "saved").length;
  const rejectedCount = matches.filter(m => m.status === "rejected").length;

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Navigation & Header */}
      <div className="space-y-4">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Recruitment Dashboard
        </Link>

        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 p-6 rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <Badge variant="default" className="text-xs">Active Evaluation</Badge>
              {job?.location && (
                <span className="flex items-center gap-1 text-xs text-slate-500">
                  <MapPin className="h-3 w-3 text-slate-400" />
                  {job.location}
                </span>
              )}
            </div>
            <h1 className="text-2xl font-black text-slate-900 tracking-tight sm:text-3xl">
              {job?.title || "Candidate Evaluation Results"}
            </h1>
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600 pt-1">
              <span className="font-semibold text-slate-700">Min Experience: {job?.minimum_experience || 0}+ yrs</span>
              <span>•</span>
              <span className="font-semibold text-slate-700">Required Skills:</span>
              {job?.required_skills?.map((s, i) => (
                <Badge key={i} variant="secondary" className="text-[11px] py-0 px-2">
                  {s}
                </Badge>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Link href="/agent">
              <Button variant="outline" size="sm">
                Run Another Evaluation
              </Button>
            </Link>
          </div>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center justify-between border-b border-slate-200 pb-2">
        <div className="flex items-center gap-1">
          <button
            onClick={() => setSelectedTab("all")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              selectedTab === "all" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            All Candidates ({matches.length})
          </button>
          <button
            onClick={() => setSelectedTab("shortlisted")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              selectedTab === "shortlisted" ? "bg-emerald-600 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            Shortlisted ({shortlistedCount})
          </button>
          <button
            onClick={() => setSelectedTab("saved")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              selectedTab === "saved" ? "bg-amber-600 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            Saved ({savedCount})
          </button>
          <button
            onClick={() => setSelectedTab("rejected")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              selectedTab === "rejected" ? "bg-rose-600 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            Rejected ({rejectedCount})
          </button>
        </div>

        <div className="text-xs text-slate-400 font-medium hidden sm:block">
          Sorted by Deterministic Match Score (Descending)
        </div>
      </div>

      {/* Candidate Cards Grid */}
      {loading ? (
        <div className="py-20 text-center space-y-3">
          <div className="h-8 w-8 rounded-full border-2 border-blue-600 border-t-transparent animate-spin mx-auto" />
          <p className="text-xs text-slate-500 font-medium">Loading candidate evaluations...</p>
        </div>
      ) : filteredMatches.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 p-12 text-center space-y-2 bg-slate-50/50">
          <Users className="h-8 w-8 text-slate-400 mx-auto" />
          <p className="text-sm font-semibold text-slate-700">No candidates found in this view.</p>
          <p className="text-xs text-slate-400">
            {selectedTab === "shortlisted"
              ? "No candidates met the threshold cutoff. Adjust the threshold in the Agent Console."
              : "No candidate records match the active filter tab."}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredMatches.map(match => (
            <CandidateCard
              key={match.id}
              match={match}
              onStatusChange={handleStatusChange}
            />
          ))}
        </div>
      )}
    </div>
  );
}
