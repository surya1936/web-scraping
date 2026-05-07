"use client";

import { useState , useCallback } from "react";
import UrlForm from "./components/UrlForm";
import JobStatus from "./components/JobStatus";
import ResultPreview from "./components/ResultPreview";

type Stage = "idle" | "submitted" | "completed" | "failed";

export default function Home() {
  const [jobId, setJobId] = useState<string | null>(null);
  const [stage, setStage] = useState<Stage>("idle");

  const handleJobSubmitted = (id: string) => {
    setJobId(id);
    setStage("submitted");
  };

  const handleJobCompleted = useCallback(() => {
    setStage("completed");
  }, []);

  const handleJobFailed = useCallback(() => {
    setStage("failed");
  }, []);


  const handleReset = () => {
    setJobId(null);
    setStage("idle");
  };

  return (
    <main className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 py-12 px-4">
      <div className="max-w-2xl mx-auto">
        {/* Header */}
        <div className="text-center mb-12">
          <h1 className="text-4xl font-bold text-gray-900 mb-2">Web Scraper</h1>
          <p className="text-lg text-gray-600">
            Extract content from any webpage in seconds
          </p>
        </div>

        {/* Main Card */}
        <div className="bg-white rounded-lg shadow-lg p-8">
          {stage === "idle" && (
            <UrlForm onJobSubmitted={handleJobSubmitted} />
          )}

          {stage === "submitted" && jobId && (
            <JobStatus
              jobId={jobId}
              onCompleted={handleJobCompleted}
              onFailed={handleJobFailed}
            />
          )}

          {(stage === "completed" || stage === "failed") && jobId && (
            <>
              <ResultPreview jobId={jobId} failed={stage === "failed"} />
              <button
                onClick={handleReset}
                className="w-full mt-6 bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2 px-4 rounded-lg transition-colors"
              >
                Start New Scrape
              </button>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="text-center mt-8 text-gray-600 text-sm">
          <p>Queue-based scraping with Celery workers</p>
        </div>
      </div>
    </main>
  );
}
