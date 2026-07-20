import { NextRequest, NextResponse } from "next/server";

// Server-side proxy to the backend API. Keeps API_KEY out of the browser:
// this route runs on the Next.js server, attaches the key here, and the
// client (lib/api.ts) only ever talks to this same-origin /api/v1/* path.

const INTERNAL_API_URL = process.env.INTERNAL_API_URL || "http://localhost:8000";
const API_KEY = process.env.API_KEY;

async function proxy(req: NextRequest, path: string[]): Promise<NextResponse> {
  const targetUrl = `${INTERNAL_API_URL}/api/v1/${path.join("/")}${req.nextUrl.search}`;

  const headers: Record<string, string> = {
    "Content-Type": req.headers.get("content-type") || "application/json",
  };
  if (API_KEY) {
    headers["X-API-Key"] = API_KEY;
  }

  const init: RequestInit = {
    method: req.method,
    headers,
  };
  if (req.method !== "GET" && req.method !== "HEAD") {
    init.body = await req.text();
  }

  const upstream = await fetch(targetUrl, init);
  const contentType = upstream.headers.get("content-type") || "application/octet-stream";
  const body = await upstream.arrayBuffer();

  const responseHeaders: Record<string, string> = { "Content-Type": contentType };
  const disposition = upstream.headers.get("content-disposition");
  if (disposition) {
    responseHeaders["Content-Disposition"] = disposition;
  }

  return new NextResponse(body, { status: upstream.status, headers: responseHeaders });
}

export async function GET(req: NextRequest, { params }: { params: { path: string[] } }) {
  return proxy(req, params.path);
}

export async function POST(req: NextRequest, { params }: { params: { path: string[] } }) {
  return proxy(req, params.path);
}
