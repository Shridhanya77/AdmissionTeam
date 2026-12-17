const DEFAULT_RENDER_API = "https://admissionteam-backend.onrender.com/api";
const LOOPBACK_API = "http://127.0.0.1:8000/api";

function siteHostname(): string {
  const raw = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (!raw) return "";
  try {
    return new URL(raw.includes("://") ? raw : `https://${raw}`).hostname.toLowerCase();
  } catch {
    return "";
  }
}

/** True when Next and Django run on the same machine (typical VPS / docker-compose). */
export function isSelfHostedDeployment(): boolean {
  const flag = process.env.SELF_HOSTED?.trim().toLowerCase();
  if (flag === "1" || flag === "true" || flag === "yes") return true;

  const host = siteHostname();
  if (host.endsWith(".nip.io") || host === "localhost" || host === "127.0.0.1") {
    return true;
  }

  const internal =
    process.env.API_BASE_URL?.trim() || process.env.INTERNAL_API_BASE?.trim();
  if (internal && /127\.0\.0\.1|localhost/i.test(internal)) return true;

  return process.env.VERCEL !== "1" && Boolean(process.env.SELF_HOSTED_API);
}

export function loopbackApiBase(): string {
  return LOOPBACK_API;
}

export function defaultRenderApiBase(): string {
  return DEFAULT_RENDER_API;
}

/** API base for server-side fetch and `/backend-api` upstream (never the public site URL through nginx). */
export function resolveServerApiBase(): string {
  const explicit =
    process.env.API_BASE_URL?.trim() || process.env.INTERNAL_API_BASE?.trim();
  if (explicit) return explicit.replace(/\/+$/, "");
  if (isSelfHostedDeployment()) return LOOPBACK_API;
  const publicBase = process.env.NEXT_PUBLIC_API_BASE?.trim();
  return (publicBase || DEFAULT_RENDER_API).replace(/\/+$/, "");
}

/** API base baked into client bundle semantics (browser still uses `/backend-api`). */
export function resolvePublicApiBase(): string {
  return (process.env.NEXT_PUBLIC_API_BASE?.trim() || DEFAULT_RENDER_API).replace(/\/+$/, "");
}

export function internalBackendOrigin(): string {
  const fromEnv = process.env.INTERNAL_BACKEND_ORIGIN?.trim();
  if (fromEnv) return fromEnv.replace(/\/+$/, "");
  return "http://127.0.0.1:8000";
}