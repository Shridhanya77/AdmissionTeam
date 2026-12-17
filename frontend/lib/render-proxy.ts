import { NextRequest, NextResponse } from "next/server";
import { resolveServerApiBase } from "@/lib/self-hosted-api";

const DROPPED_REQUEST_HEADERS = new Set([
  "host",
  "connection",
  "content-length",
  "transfer-encoding",
  "x-forwarded-host",
  "x-forwarded-proto",
  "x-forwarded-port",
  "x-forwarded-for",
]);

export function renderOrigin(): string {
  const base = resolveServerApiBase();
  return base.replace(/\/+$/, "").replace(/\/api$/i, "");
}

export async function proxyToRender(request: NextRequest, upstreamPath: string): Promise<NextResponse> {
  const target = new URL(upstreamPath.replace(/\/{2,}/g, "/"), `${renderOrigin()}/`);
  if (!target.pathname.endsWith("/")) target.pathname += "/";
  target.search = request.nextUrl.search;

  const headers = new Headers();
  request.headers.forEach((value, key) => {
    if (!DROPPED_REQUEST_HEADERS.has(key.toLowerCase())) headers.set(key, value);
  });
  // Replace untrusted inbound forwarding data with the platform-parsed client IP.
  if (request.ip) {
    headers.set("x-forwarded-for", request.ip);
  }

  const method = request.method.toUpperCase();
  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method,
      headers,
      body: method === "GET" || method === "HEAD" ? undefined : await request.arrayBuffer(),
      redirect: "manual",
    });
  } catch (reason) {
    const message = reason instanceof Error ? reason.message : "Upstream fetch failed";
    return NextResponse.json(
      {
        detail: "AdmissionTeam API is not reachable from the web server.",
        hint: "Start Gunicorn on 127.0.0.1:8000 (see docs/HOSTINGER_VPS.md).",
        upstream: target.origin,
        error: message,
      },
      { status: 503 },
    );
  }

  const responseHeaders = new Headers();
  upstream.headers.forEach((value, key) => {
    const name = key.toLowerCase();
    if (name !== "content-encoding" && name !== "transfer-encoding" && name !== "content-length") {
      responseHeaders.set(key, value);
    }
  });
  return new NextResponse(upstream.body, { status: upstream.status, headers: responseHeaders });
}
