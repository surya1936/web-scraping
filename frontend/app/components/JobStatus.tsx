"use client";

import { useEffect, useState } from "react";
import { getJobStatus, JobStatus as JobStatusEnum, JobDetail, APIError } from "@/lib/api";

interface JobStatusProps {
  jobId: string;
  onCompleted: () => void;
  onFailed: () => void;
}

const statusLabels: Record<JobStatusEnum, string> = {
  [JobStatusEnum.PENDING]: "Queued",
  [JobStatusEnum.IN_PROGRESS]: "Scraping in progress...",
  [JobStatusEnum.COMPLETED]: "Completed",
  [JobStatusEnum.FAILED]: "Failed",
};

const statusColors: Record<JobStatusEnum, string> = {
  [JobStatusEnum.PENDING]: "bg-yellow-100 text-yellow-800 border-yellow-300",
  [JobStatusEnum.IN_PROGRESS]: "bg-blue-100 text-blue-800 border-blue-300",
  [JobStatusEnum.COMPLETED]: "bg-green-100 text-green-800 border-green-300",
  [JobStatusEnum.FAILED]: "bg-red-100 text-red-800 border-red-300",
};

export default function JobStatus({
  jobId,
  onCompleted,
  onFailed,
}: JobStatusProps) {
  const [job, setJob] = useState<JobDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const poll = async () => {
      try {
        const data = await getJobStatus(jobId);
        setJob(data);
        setError(null);

        if (data.status === JobStatusEnum.COMPLETED) {
          setLoading(false);
          onCompleted();
        } else if (data.status === JobStatusEnum.FAILED) {
          setLoading(false);
          onFailed();
        }
      } catch (err) {
        if (err instanceof APIError) {
          setError(`Error: ${err.detail}`);
        } else {
          setError("Failed to fetch job status");
        }
      }
    };

    poll();
    const interval = setInterval(poll, 2000);
    return () => clearInterval(interval);
  }, [jobId, onCompleted, onFailed]);

  if (!job) {
    return (
      <div className="text-center">
        <div className="inline-block w-8 h-8 border-4 border-blue-200 border-t-blue-600 rounded-full animate-spin mb-4" />
        <p className="text-gray-600">Loading job status...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Status Badge */}
      <div className="flex items-center justify-center">
        <div
          className={`inline-flex items-center px-6 py-3 rounded-full border-2 font-semibold text-lg ${
            statusColors[job.status]
          }`}
        >
          {job.status === JobStatusEnum.IN_PROGRESS && (
            <span className="inline-block w-3 h-3 bg-current rounded-full animate-pulse mr-3" />
          )}
          {statusLabels[job.status]}
        </div>
      </div>

      {/* URL */}
      <div>
        <p className="text-sm text-gray-500 mb-2">Website URL</p>
        <p className="text-gray-900 break-all font-mono text-sm bg-gray-50 p-3 rounded">
          {job.url}
        </p>
      </div>

      {/* Job Info */}
      <div className="grid grid-cols-2 gap-4 text-sm">
        <div>
          <p className="text-gray-500">Job ID</p>
          <p className="font-mono text-gray-900">{job.id.substring(0, 8)}...</p>
        </div>
        <div>
          <p className="text-gray-500">Retry Count</p>
          <p className="text-gray-900">{job.retry_count}/3</p>
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg text-sm">
          {error}
        </div>
      )}

      {/* Failure Details */}
      {job.status === JobStatusEnum.FAILED && job.error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-sm font-semibold text-red-900 mb-2">Error Details</p>
          <p className="text-sm text-red-800 break-words">{job.error}</p>
        </div>
      )}

      {/* Loading Indicator */}
      {job.status === JobStatusEnum.IN_PROGRESS && (
        <div className="flex items-center justify-center gap-2 py-4">
          <div className="w-2 h-2 bg-blue-600 rounded-full animate-bounce" />
          <div className="w-2 h-2 bg-blue-600 rounded-full animate-bounce" style={{ animationDelay: "0.2s" }} />
          <div className="w-2 h-2 bg-blue-600 rounded-full animate-bounce" style={{ animationDelay: "0.4s" }} />
        </div>
      )}
    </div>
  );
}
