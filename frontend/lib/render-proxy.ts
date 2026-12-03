import { NextRequest, NextResponse } from "next/server";

const RENDER_API_BASE = "https://admissionteam-backend.onrender.com/api";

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
  const configured = process.env.NEXT_PUBLIC_API_BASE?.trim();
  if (!configured && process.env.NODE_ENV === "production") {
    throw new Error(
      "NEXT_PUBLIC_API_BASE is required in production. Set it to the deployed Django API base URL, including /api.",
    );
  }
  const base = configured || RENDER_API_BASE;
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
  const upstream = await fetch(target, {
    method,
    headers,
    body: method === "GET" || method === "HEAD" ? undefined : await request.arrayBuffer(),
    redirect: "manual",
  });

  const responseHeaders = new Headers();
  upstream.headers.forEach((value, key) => {
    const name = key.toLowerCase();
    if (name !== "content-encoding" && name !== "transfer-encoding" && name !== "content-length") {
      responseHeaders.set(key, value);
    }
  });
  return new NextResponse(upstream.body, { status: upstream.status, headers: responseHeaders });
}
