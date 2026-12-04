export const SITE_NAME = "AdmissionTeam";

const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim();
const configuredSiteHost = (process.env.NEXT_PUBLIC_SITE_HOST ?? "admissionteam.com").replace(/^www\./i, "");

function isPlatformHost(hostname: string): boolean {
  const host = hostname.replace(/^www\./i, "").toLowerCase();
  return (
    host.endsWith(".vercel.app") ||
    host.endsWith(".railway.app") ||
    host === "localhost" ||
    host === "127.0.0.1"
  );
}

const siteUrl = new URL(
  configuredSiteUrl || `https://www.${configuredSiteHost}`,
);
if (
  !isPlatformHost(siteUrl.hostname) &&
  !siteUrl.hostname.toLowerCase().startsWith("www.")
) {
  siteUrl.hostname = `www.${siteUrl.hostname}`;
}
if (isPlatformHost(siteUrl.hostname) && siteUrl.hostname.toLowerCase().startsWith("www.")) {
  siteUrl.hostname = siteUrl.hostname.replace(/^www\./i, "");
}

export const SITE_URL = siteUrl.origin;
export const SITE_EMAIL = "contact@admissionteam.com";
export const SITE_PHONE = "+919999999999";
export const SITE_PHONE_DISPLAY = "9999999999";
export const SITE_TAGLINE = "Discover • Compare • Get Admitted";

export function publicBrandText(value: string): string {
  return value.replace(/\bboarding\s*edu\b/gi, SITE_NAME);
}
