import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Recruiter Agent | Autonomous AI Hiring Platform",
  description: "Autonomous tool-calling AI agent for candidate shortlisting, semantic search, and deterministic ranking.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        <header className="sticky top-0 z-50 w-full border-b border-slate-200 bg-white/95 backdrop-blur">
          <div className="container mx-auto flex h-16 items-center justify-between px-6">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 font-bold text-white shadow-sm">
                RA
              </div>
              <div>
                <span className="font-semibold text-slate-900 tracking-tight">Recruiter Agent</span>
                <span className="ml-2 rounded-full bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700 border border-blue-200">
                  AI SaaS MVP
                </span>
              </div>
            </div>
            <nav className="flex items-center gap-6 text-sm font-medium text-slate-600">
              <a href="/" className="hover:text-blue-600 transition-colors">Dashboard</a>
              <a href="/agent" className="hover:text-blue-600 transition-colors">Agent Console</a>
            </nav>
          </div>
        </header>
        <main className="container mx-auto px-6 py-8">
          {children}
        </main>
      </body>
    </html>
  );
}
