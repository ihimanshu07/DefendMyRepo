/**
 * The only place that talks to the backend.
 *
 * A visitor's own Gemini key is held in sessionStorage and sent as a header on
 * the requests that need it. It is never put in a URL, never logged, and never
 * written into the page.
 */

// A trailing slash here would produce "https://api.example.com//api/health".
// Vercel answers a double slash with a 308 redirect, and a browser refuses to
// follow a redirect on a CORS preflight, so every request would fail with an
// error that says nothing about the real cause. Strip it instead.
const BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export const OWN_KEY_STORAGE = "dmr-gemini-key";

export type QuestionKind =
  | "design"
  | "trace"
  | "edge_case"
  | "change"
  | "debugging";

export interface RepoFunction {
  id: string;
  path: string;
  name: string;
  line_start: number;
  line_end: number;
  source: string;
  shortened: boolean;
  traits: string[];
}

/** A topic worth revising, chosen from what the repository actually uses. */
export interface Topic {
  name: string;
  why: string;
  docs_url: string;
  docs_label: string;
  watch_url: string;
  watch_label: string;
}

export interface Question {
  kind: QuestionKind;
  question: string;
  line_start: number;
  line_end: number;
  function: RepoFunction | null;
}

export interface MarkItem {
  index: number;
  question: string;
  kind?: QuestionKind;
  answer: string;
  score?: number;
  good?: string;
  missing?: string;
  model_answer?: string;
  /** Practice mode only. */
  checklist?: string[];
  answered?: boolean;
}

export interface InterviewResult {
  mode: "ai" | "practice";
  ai_marked: boolean;
  total: number | null;
  out_of?: number;
  percent?: number;
  answered?: number;
  of?: number;
  summary: string;
  study_next?: string[];
  items: MarkItem[];
}

export interface Interview {
  id: string;
  repo: string;
  sha: string;
  mode: "ai" | "practice";
  submitted: boolean;
  created_at: string;
  questions: Question[];
  answers?: string[];
  result?: InterviewResult;
  topics?: Topic[];
  default_branch?: string;
}

export class ApiError extends Error {
  readonly code: string;

  constructor(code: string, message: string) {
    super(message);
    this.code = code;
    this.name = "ApiError";
  }
}

const NETWORK_MESSAGE =
  "We couldn't reach the server. Check your connection and try again.";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError("network", NETWORK_MESSAGE);
  }

  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok) {
    const error = body as { code?: string; message?: string } | null;
    throw new ApiError(
      error?.code ?? "internal_error",
      error?.message ??
        "Something went wrong. Please try again in a moment.",
    );
  }

  return body as T;
}

function ownKeyHeader(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const key = window.sessionStorage.getItem(OWN_KEY_STORAGE);
  return key ? { "X-Gemini-Key": key } : {};
}

export interface Health {
  status: string;
  ai_available: boolean;
  model: string | null;
}

export function getHealth(): Promise<Health> {
  return request<Health>("/api/health");
}

export function startInterview(
  repoUrl: string,
  practice: boolean,
): Promise<Interview> {
  return request<Interview>("/api/interviews", {
    method: "POST",
    headers: practice ? {} : ownKeyHeader(),
    body: JSON.stringify({ repo_url: repoUrl, practice }),
  });
}

export function getInterview(id: string): Promise<Interview> {
  return request<Interview>(`/api/interviews/${encodeURIComponent(id)}`);
}

export function submitAnswers(
  id: string,
  answers: string[],
): Promise<Interview> {
  return request<Interview>(
    `/api/interviews/${encodeURIComponent(id)}/submit`,
    {
      method: "POST",
      headers: ownKeyHeader(),
      body: JSON.stringify({ answers }),
    },
  );
}

/** The GitHub link for one line of one file, pinned to the exact commit. */
export function githubLineUrl(
  repo: string,
  sha: string,
  path: string,
  line: number,
): string {
  return `https://github.com/${repo}/blob/${sha}/${path}#L${line}`;
}
