export enum JobStatus {
  PENDING = "pending",
  IN_PROGRESS = "in_progress",
  COMPLETED = "completed",
  FAILED = "failed",
}

export interface Job {
  id: string;
  url: string;
  status: JobStatus;
  retry_count: number;
  created_at: string;
  updated_at: string;
}

export interface JobDetail extends Job {
  result_path?: string;
  error?: string;
}

export interface JobResult extends Job {
  scraped_data?: Record<string, unknown>;
  result_path?: string;
  download_url?: string;
  error?: string;
}

export class APIError extends Error {
  constructor(
    public status: number,
    public detail: string
  ) {
    super(detail);
    this.name = "APIError";
  }
}

// Relative path: hits this Next.js app's own server-side proxy route
// (app/api/v1/[...path]/route.ts), which forwards to the backend and
// attaches the API key server-side. Never call the backend directly
// from the browser.
const API_BASE = "/api/v1";
async function fetchAPI<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;
  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      detail = data.detail || detail;
    } catch {
      // Ignore parse errors
    }
    throw new APIError(response.status, detail);
  }

  return response.json();
}

export async function submitJob(url: string): Promise<Job> {
  return fetchAPI<Job>("/jobs", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}

export async function getJobStatus(jobId: string): Promise<JobDetail> {
  return fetchAPI<JobDetail>(`/jobs/${jobId}`);
}

export async function getJobResult(jobId: string): Promise<JobResult> {
  return fetchAPI<JobResult>(`/jobs/${jobId}/result`);
}

export async function listJobs(
  skip: number = 0,
  limit: number = 10
): Promise<{ jobs: Job[]; total: number }> {
  return fetchAPI(`/jobs?skip=${skip}&limit=${limit}`);
}
