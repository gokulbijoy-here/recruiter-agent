"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Bot, Play, Sparkles, Sliders, ArrowRight, AlertCircle, FileText, CheckCircle2 } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AgentTimeline } from "@/components/agent/agent-timeline";
import { api } from "@/lib/api-client";
import { ToolLogItem, JobCriteria } from "@/lib/types";

const SAMPLE_TEMPLATES = [
  {
    title: "Senior AI Backend Engineer",
    text: `Role: Senior AI Backend Engineer
Location: San Francisco, CA (Hybrid)
Requirements:
- 5+ years of software engineering experience in Python
- Deep expertise in FastAPI, PostgreSQL, and pgvector
- Experience building and scaling microservices with Docker
Nice to have:
- Familiarity with LangChain and vector databases
- Experience with Kubernetes orchestration`
  },
  {
    title: "Senior Frontend React Specialist",
    text: `Role: Senior Frontend Engineer
Location: Remote
Requirements:
- 4+ years building production applications with React, Next.js, and TypeScript
- Proficiency in Tailwind CSS and modern accessible UI libraries
- Experience optimizing Core Web Vitals and client-side performance
Nice to have:
- GraphQL integration experience
- Deep knowledge of Next.js 14 server components`
  },
  {
    title: "DevOps & Cloud Platform Architect",
    text: `Role: Staff Platform & DevOps Engineer
Location: Austin, TX (Remote)
Requirements:
- 7+ years architecting cloud infrastructure across AWS
- Extensive hands-on Kubernetes (EKS) and Docker management
- Infrastructure as Code with Terraform and automated CI/CD pipelines
Nice to have:
- System automation using Go and Python
- Prometheus and Grafana observability stack`
  }
];

function RecruiterAgentConsole() {
  const router = useRouter();
  const [jobDescription, setJobDescription] = useState(SAMPLE_TEMPLATES[0].text);
  const [maxShortlist, setMaxShortlist] = useState(5);
  const [minThreshold, setMinThreshold] = useState(65.0);
  const [isRunning, setIsRunning] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analyzedJob, setAnalyzedJob] = useState<JobCriteria | null>(null);
  const [agentStatus, setAgentStatus] = useState<"idle" | "running" | "completed" | "failed">("idle");
  const [logs, setLogs] = useState<ToolLogItem[]>([]);
  const [completedJobId, setCompletedJobId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleAnalyzeJob = async () => {
    if (!jobDescription.trim() || jobDescription.length < 20) {
      setErrorMsg("Please provide a job description of at least 20 characters.");
      return;
    }
    setErrorMsg(null);
    setIsAnalyzing(true);
    try {
      const res = await api.analyzeJob(jobDescription);
      setAnalyzedJob(res);
    } catch (err: any) {
      console.error("Job analysis error:", err);
      setErrorMsg(err.message || "Failed to analyze job description.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleRunAgent = async () => {
    if (!jobDescription.trim() || jobDescription.length < 20) {
      setErrorMsg("Please provide a job description of at least 20 characters.");
      return;
    }

    setErrorMsg(null);
    setIsRunning(true);
    setAgentStatus("running");
    setLogs([]);
    setCompletedJobId(null);

    try {
      // Step A: Trigger Agent Run
      const runRes = await api.runAgent({
        job_description: jobDescription,
        max_shortlist_size: maxShortlist,
        min_score_threshold: minThreshold
      });

      // Step B: Fetch full execution status and step-by-step tool traces
      const statusRes = await api.getAgentStatus(runRes.execution_id);
      setLogs(statusRes.logs || []);
      setAgentStatus("completed");
      setCompletedJobId(runRes.job_id);
    } catch (err: any) {
      console.error("Agent execution error:", err);
      setAgentStatus("failed");
      setErrorMsg(err.message || "Failed to execute agent workflow.");
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="space-y-8 max-w-6xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Recruiter Agent Console
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          Paste a job description to trigger autonomous criteria parsing with Gemini, semantic vector retrieval,
          deterministic scoring, and grounded shortlist generation.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Job Description Input & Controls */}
        <div className="lg:col-span-7 space-y-6">
          <Card>
            <CardHeader className="pb-3 border-b border-slate-100">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base flex items-center gap-2">
                  <FileText className="h-4 w-4 text-blue-600" />
                  Job Description
                </CardTitle>
                <div className="flex items-center gap-1.5 text-xs text-slate-500">
                  <span>Templates:</span>
                  {SAMPLE_TEMPLATES.map((tmpl, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => {
                        setJobDescription(tmpl.text);
                        setAnalyzedJob(null);
                      }}
                      className="px-2 py-0.5 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium transition-colors"
                    >
                      {tmpl.title.split(" ")[1]}
                    </button>
                  ))}
                </div>
              </div>
            </CardHeader>

            <CardContent className="space-y-4 pt-4">
              <textarea
                value={jobDescription}
                onChange={(e) => {
                  setJobDescription(e.target.value);
                  if (analyzedJob) setAnalyzedJob(null);
                }}
                rows={10}
                placeholder="Paste the full job specification here..."
                className="w-full rounded-lg border border-slate-200 p-3.5 text-sm font-mono text-slate-800 placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 transition-colors resize-y leading-relaxed"
              />

              {/* Execution Controls */}
              <div className="grid grid-cols-2 gap-4 bg-slate-50 p-3.5 rounded-lg border border-slate-200">
                <div className="space-y-1">
                  <label className="text-xs font-semibold text-slate-700 flex items-center gap-1">
                    <Sliders className="h-3 w-3 text-slate-400" />
                    Max Shortlist Size
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={15}
                    value={maxShortlist}
                    onChange={(e) => setMaxShortlist(parseInt(e.target.value) || 5)}
                    className="w-full rounded border border-slate-300 px-2.5 py-1 text-sm bg-white"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-semibold text-slate-700 flex items-center gap-1">
                    <Sliders className="h-3 w-3 text-slate-400" />
                    Min Score Threshold (%)
                  </label>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    step={5}
                    value={minThreshold}
                    onChange={(e) => setMinThreshold(parseFloat(e.target.value) || 65.0)}
                    className="w-full rounded border border-slate-300 px-2.5 py-1 text-sm bg-white"
                  />
                </div>
              </div>

              {errorMsg && (
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{errorMsg}</span>
                </div>
              )}

              {/* Action Buttons: Analyze Job & Find Candidates */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Button
                  variant="outline"
                  size="lg"
                  className="w-full font-semibold border-blue-200 text-blue-700 hover:bg-blue-50"
                  disabled={isAnalyzing || isRunning}
                  onClick={handleAnalyzeJob}
                >
                  {isAnalyzing ? (
                    <span className="flex items-center gap-2">
                      <span className="h-4 w-4 rounded-full border-2 border-blue-600 border-t-transparent animate-spin" />
                      Analyzing with Gemini...
                    </span>
                  ) : (
                    <span className="flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-blue-600" />
                      Analyze Job
                    </span>
                  )}
                </Button>

                <Button
                  size="lg"
                  className="w-full font-bold shadow-md bg-blue-600 hover:bg-blue-700 text-white"
                  disabled={isRunning}
                  onClick={handleRunAgent}
                >
                  {isRunning ? (
                    <span className="flex items-center gap-2">
                      <span className="h-4 w-4 rounded-full border-2 border-white border-t-transparent animate-spin" />
                      Executing Tool Loop...
                    </span>
                  ) : (
                    <span className="flex items-center gap-2">
                      <Play className="h-4 w-4 fill-white" />
                      Find Candidates
                    </span>
                  )}
                </Button>
              </div>

              {/* Analyzed Criteria Preview Card */}
              {analyzedJob && (
                <div className="p-4 rounded-xl border border-blue-200 bg-blue-50/70 space-y-3 animate-in fade-in duration-200">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-blue-900 uppercase tracking-wider flex items-center gap-1.5">
                      <CheckCircle2 className="h-4 w-4 text-blue-600" />
                      Extracted Criteria (Gemini)
                    </span>
                    <Badge variant="outline" className="text-blue-800 bg-white text-xs font-semibold">
                      {analyzedJob.title}
                    </Badge>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs text-slate-700">
                    <div>
                      <span className="font-semibold text-slate-900">Experience:</span>{" "}
                      {analyzedJob.minimum_experience}+ years
                    </div>
                    <div>
                      <span className="font-semibold text-slate-900">Location:</span>{" "}
                      {analyzedJob.location || "Remote"}
                    </div>
                  </div>

                  {analyzedJob.required_skills && analyzedJob.required_skills.length > 0 && (
                    <div className="space-y-1">
                      <span className="text-xs font-semibold text-slate-900">Required Skills:</span>
                      <div className="flex flex-wrap gap-1">
                        {analyzedJob.required_skills.map((skill, idx) => (
                          <Badge key={idx} variant="default" className="text-xs bg-blue-600 text-white">
                            {skill}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}

                  {analyzedJob.preferred_skills && analyzedJob.preferred_skills.length > 0 && (
                    <div className="space-y-1">
                      <span className="text-xs font-semibold text-slate-900">Preferred Skills:</span>
                      <div className="flex flex-wrap gap-1">
                        {analyzedJob.preferred_skills.map((skill, idx) => (
                          <Badge key={idx} variant="secondary" className="text-xs bg-indigo-100 text-indigo-800 border-indigo-200">
                            {skill}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right Column: Live Agent Timeline & Results Link */}
        <div className="lg:col-span-5 space-y-4">
          <AgentTimeline logs={logs} status={agentStatus} />

          {/* Completion Callout */}
          {completedJobId && (
            <div className="p-5 rounded-xl border border-emerald-200 bg-emerald-50/80 shadow-sm space-y-3 animate-in fade-in slide-in-from-bottom-2 duration-300">
              <div className="flex items-center gap-2 text-emerald-800 font-bold text-sm">
                <Sparkles className="h-4 w-4 text-emerald-600" />
                Recruitment Workflow Complete!
              </div>
              <p className="text-xs text-emerald-700 leading-relaxed">
                The agent has evaluated candidate resumes against your hiring requirements, computed deterministic
                sub-scores, and generated evidence justifications.
              </p>
              <Button
                variant="primary"
                size="sm"
                className="w-full bg-emerald-600 hover:bg-emerald-700 font-semibold text-white"
                onClick={() => router.push(`/results/${completedJobId}`)}
              >
                View Candidate Results & Shortlist
                <ArrowRight className="h-3.5 w-3.5 ml-1.5" />
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function AgentPage() {
  return <RecruiterAgentConsole />;
}
