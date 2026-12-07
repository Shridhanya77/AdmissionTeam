"use client";

import { usePathname } from "next/navigation";
import DiscoverySections from "@/components/home/DiscoverySections";
import { isSchoolProfileSegmentPath } from "@/lib/school-profile-route";

const PRIVATE_OR_TRANSACTIONAL_ROUTES = new Set([
  "admin",
  "dashboard",
  "login",
  "parent",
  "reset-password",
  "school",
  "signup",
  "staff-admin",
  "unsubscribe",
  "verify-otp",
]);

export default function PublicPageDiscovery() {
  const pathname = usePathname() ?? "/";
  const segments = pathname.split("/").filter(Boolean);

  if (pathname === "/") return null;
  if (PRIVATE_OR_TRANSACTIONAL_ROUTES.has(segments[0] ?? "")) return null;
  if (["api", "backend-api", "sitemaps"].includes(segments[0] ?? "")) return null;

  const schoolSegments = segments.at(-1)?.toLowerCase() === "enquiry"
    ? segments.slice(0, -1)
    : segments;
  const isSchoolProfile = isSchoolProfileSegmentPath(schoolSegments);
  const isCollegeProfile =
    segments.length === 2 &&
    ["colleges", "engineering-colleges", "management-colleges"].includes(segments[0] ?? "");
  if (isSchoolProfile || isCollegeProfile) return null;

  const isCollegeDirectory = [
    "colleges",
    "engineering-colleges",
    "management-colleges",
  ].includes(segments[0] ?? "");
  const isBlogListing =
    pathname.replace(/\/+$/, "") === "/blogs" ||
    pathname.startsWith("/blogs/category/");

  return (
    <DiscoverySections
      showNewsletter={!isBlogListing}
      showStreams={isCollegeDirectory}
    />
  );
}
