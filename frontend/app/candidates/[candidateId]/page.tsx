"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Mail, MapPin, Briefcase, GraduationCap, Calendar, CheckCircle2, FileText, ShieldCheck } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api-client";
import { CandidateDetail } from "@/lib/types";

export default function CandidateDetailPage() {
  const params = useParams();
  const router = useRouter();
  const candidateId = params?.candidateId as string;

  const [candidate, setCandidate] = useState<CandidateDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadCandidate() {
      if (!candidateId) return;
      try {
        const data = await api.getCandidate(candidateId);
        setCandidate(data);
      } catch (err) {
        console.error("Failed to load candidate profile:", err);
      } finally {
        setLoading(false);
      }
    }
    loadCandidate();
  }, [candidateId]);

  if (loading) {
    return (
      <div className="py-24 text-center space-y-3">
        <div className="h-8 w-8 rounded-full border-2 border-blue-600 border-t-transparent animate-spin mx-auto" />
        <p className="text-xs text-slate-500 font-medium">Loading candidate profile...</p>
      </div>
    );
  }

  if (!candidate) {
    return (
      <div className="max-w-xl mx-auto py-16 text-center space-y-4">
        <h2 className="text-lg font-bold text-slate-800">Candidate Not Found</h2>
        <p className="text-xs text-slate-500">The requested candidate ID does not exist in the database.</p>
        <Button onClick={() => router.back()} size="sm">
          Go Back
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Navigation */}
      <button
        type="button"
        onClick={() => router.back()}
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to Previous View
      </button>

      {/* Candidate Header Profile Card */}
      <Card className="border-slate-200 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-6 pb-6 border-b border-slate-100">
          <div className="space-y-2">
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-black text-slate-900 tracking-tight sm:text-3xl">
                {candidate.name}
              </h1>
              <Badge variant="success" className="text-xs">
                Verified Candidate Profile
              </Badge>
            </div>
            <p className="text-sm font-semibold text-blue-600 flex items-center gap-1.5">
              <Briefcase className="h-4 w-4" />
              {candidate.current_role}
            </p>

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 pt-1">
              <span className="flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-slate-400" />
                {candidate.location}
              </span>
              <span className="flex items-center gap-1">
                <Mail className="h-3.5 w-3.5 text-slate-400" />
                {candidate.email}
              </span>
              <span className="flex items-center gap-1">
                <Calendar className="h-3.5 w-3.5 text-slate-400" />
                {candidate.experience_years} years total experience
              </span>
              <span className="flex items-center gap-1">
                <GraduationCap className="h-3.5 w-3.5 text-slate-400" />
                {candidate.education}
              </span>
            </div>
          </div>
        </div>

        {/* Skills Tag Section */}
        <div className="py-4 space-y-2 border-b border-slate-100">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Verified Technical Skills
          </h4>
          <div className="flex flex-wrap gap-1.5">
            {candidate.skills?.map((skill, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium bg-slate-100 text-slate-800 border border-slate-200"
              >
                <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                {skill}
              </span>
            ))}
          </div>
        </div>

        {/* AI Grounding Notice */}
        <div className="mt-4 p-3.5 rounded-lg bg-blue-50/70 border border-blue-200 text-xs text-blue-900 flex items-center gap-2.5">
          <ShieldCheck className="h-5 w-5 text-blue-600 shrink-0" />
          <span>
            <strong>Zero-Hallucination Grounding Guarantee:</strong> Match scores and qualitative justifications
            for this candidate are generated strictly from the verified resume text below.
          </span>
        </div>
      </Card>

      {/* Verified Resume Viewer */}
      <Card>
        <CardHeader className="pb-3 border-b border-slate-100 flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-base flex items-center gap-2">
              <FileText className="h-4 w-4 text-blue-600" />
              Verified Resume Information
            </CardTitle>
            <CardDescription>Source resume text used for dense vector indexing and match citation</CardDescription>
          </div>
        </CardHeader>
        <CardContent className="pt-4">
          <div className="rounded-lg bg-slate-50 p-6 border border-slate-200 font-sans text-sm text-slate-800 leading-relaxed space-y-4">
            <p className="whitespace-pre-line">{candidate.resume_text}</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
