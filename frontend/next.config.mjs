/** @type {import('next').NextConfig} */
function hostnameFromEnv(value) {
  const raw = value?.trim();
  if (!raw) return "";
  try {
    return new URL(raw.includes("://") ? raw : `https://${raw}`).hostname;
  } catch {
    return raw.replace(/^https?:\/\//i, "").split("/")[0];
  }
}

// Canonical public host. Set NEXT_PUBLIC_SITE_URL or NEXT_PUBLIC_SITE_HOST when it changes.
const configuredSiteHost =
  hostnameFromEnv(process.env.NEXT_PUBLIC_SITE_URL) ||
  process.env.NEXT_PUBLIC_SITE_HOST ||
  (process.env.VERCEL_ENV === "production" ? "admission-team.vercel.app" : process.env.VERCEL_URL) ||
  "admission-team.vercel.app";
const siteHost = configuredSiteHost.replace(/^www\./i, "");

const selfHosted =
  process.env.SELF_HOSTED === "1" ||
  siteHost.endsWith(".nip.io") ||
  siteHost === "localhost" ||
  siteHost === "127.0.0.1";
const internalBackendOrigin = (
  process.env.INTERNAL_BACKEND_ORIGIN || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const nextConfig = {
  trailingSlash: true,
  skipTrailingSlashRedirect: false,
  eslint: { ignoreDuringBuilds: true },
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "admissionteam.com", pathname: "/media/**" },
      { protocol: "https", hostname: "www.admissionteam.com", pathname: "/media/**" },
      { protocol: "https", hostname: "media.admissionteam.com", pathname: "/**" },
      { protocol: "https", hostname: "boardingedu.com", pathname: "/media/**" },
      { protocol: "https", hostname: "www.boardingedu.com", pathname: "/media/**" },
      { protocol: "https", hostname: "media.boardingedu.com", pathname: "/**" },
      { protocol: "https", hostname: "imagedelivery.net", pathname: "/**" },
      { protocol: "https", hostname: "*.imagedelivery.net", pathname: "/**" },
      { protocol: "https", hostname: "*.r2.dev", pathname: "/**" },
      { protocol: "https", hostname: "*.r2.cloudflarestorage.com", pathname: "/**" },
      { protocol: "https", hostname: "*.up.railway.app", pathname: "/**" },
      { protocol: "https", hostname: "*.onrender.com", pathname: "/**" },
      { protocol: "http", hostname: "127.0.0.1", pathname: "/**" },
      { protocol: "http", hostname: "localhost", pathname: "/**" },
    ],
  },
  async redirects() {
    const isPlatformHost =
      process.env.VERCEL === "1" ||
      siteHost.endsWith(".vercel.app") ||
      siteHost.includes("vercel.app") ||
      siteHost.endsWith(".railway.app") ||
      siteHost.endsWith(".nip.io") ||
      siteHost === "localhost" ||
      siteHost === "127.0.0.1";

    const redirects = [
      ...["admissionteam.com", "www.admissionteam.com"]
        .filter((host) => host !== siteHost)
        .map((host) => ({
          source: "/:path*",
          has: [{ type: "host", value: host }],
          destination: `https://${siteHost}/:path*`,
          permanent: true,
        })),
      {
        source: "/universities/:path*",
        destination: "/",
        permanent: true,
      },
    ];

    // Only custom domains (admissionteam.com) should force www.
    // *.vercel.app has no working www certificate, so that redirect takes the
    // production site offline.
    if (!isPlatformHost) {
      redirects.push(
        {
          source: "/media/schools/:filename*",
          has: [{ type: "host", value: siteHost }],
          destination: `https://www.${siteHost}/media/schools/:filename*`,
          permanent: true,
        },
        {
          source: "/:path((?!media/schools/).*)",
          has: [{ type: "host", value: siteHost }],
          destination: `https://www.${siteHost}/:path*/`,
          permanent: true,
        },
      );
    }

    return redirects;
  },
  async rewrites() {
    if (!selfHosted) return [];
    return [
      { source: "/api/:path*", destination: `${internalBackendOrigin}/api/:path*` },
      { source: "/healthz", destination: `${internalBackendOrigin}/healthz` },
      { source: "/healthz/", destination: `${internalBackendOrigin}/healthz/` },
      { source: "/admin/:path*", destination: `${internalBackendOrigin}/admin/:path*` },
      { source: "/static/:path*", destination: `${internalBackendOrigin}/static/:path*` },
    ];
  },
  env: {
    ...(selfHosted && !process.env.API_BASE_URL
      ? { API_BASE_URL: "http://127.0.0.1:8000/api" }
      : {}),
  },
};

export default {
  ...nextConfig,
  webpack: (config) => {
    // Disable webpack persistent cache – fixes "Unable to snapshot resolve dependencies" on Windows
    config.cache = false;
    return config;
  },
};
