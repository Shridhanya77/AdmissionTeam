"use client";

import { usePathname } from "next/navigation";
import DiscoverySections, { type FeaturedSpotlightScope } from "@/components/home/DiscoverySections";
import { useActivePageCategory } from "@/components/contact/CategoryContact";
import type { ContactCategory } from "@/lib/contact-category";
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

function scopeFromCategory(category: ContactCategory): FeaturedSpotlightScope {
  if (category === "ENGINEERING_COLLEGE") return { mode: "colleges", category: "ENGINEERING" };
  if (category === "MANAGEMENT_COLLEGE") return { mode: "colleges", category: "MANAGEMENT" };
  return { mode: "schools", family: "boarding" };
}

function scopeFromPath(segments: string[]): FeaturedSpotlightScope {
  const collegeProfile = segments.includes("college");
  const collegeListing = segments.includes("colleges")
    || segments[0] === "engineering-colleges"
    || segments[0] === "management-colleges";
  if (collegeProfile || collegeListing) {
    if (segments.includes("engineering") || segments[0] === "engineering-colleges") {
      return { mode: "colleges", category: "ENGINEERING" };
    }
    if (segments.includes("management") || segments[0] === "management-colleges") {
      return { mode: "colleges", category: "MANAGEMENT" };
    }
    return { mode: "colleges", category: "all" };
  }

  const schoolProfile = isSchoolProfileSegmentPath(segments);
  const schoolListing = segments.includes("schools")
    || segments.includes("school")
    || segments.some((segment) => segment.startsWith("day") || segment.startsWith("boarding"))
    || segments[0] === "board";
  if (schoolProfile || schoolListing) {
    if (segments.some((segment) => segment === "day" || segment.startsWith("day-") || segment.startsWith("day_"))) {
      return { mode: "schools", family: "day" };
    }
    if (segments.some((segment) => segment === "boarding" || segment.startsWith("boarding"))) {
      return { mode: "schools", family: "boarding" };
    }
    return { mode: "schools", family: schoolProfile ? "all" : "all" };
  }

  return { mode: "mixed" };
}

export default function PublicPageDiscovery() {
  const pathname = usePathname() ?? "/";
  const pageCategory = useActivePageCategory();
  const segments = pathname.split("/").filter(Boolean).map((segment) => segment.toLowerCase());

  if (pathname === "/") return null;
  if (PRIVATE_OR_TRANSACTIONAL_ROUTES.has(segments[0] ?? "")) return null;
  if (["api", "backend-api", "sitemaps"].includes(segments[0] ?? "")) return null;

  const featuredScope = pageCategory ? scopeFromCategory(pageCategory) : scopeFromPath(segments);
  const isCollegeDirectory = segments.includes("colleges")
    || segments[0] === "engineering-colleges"
    || segments[0] === "management-colleges";
  const isBlogListing =
    pathname.replace(/\/+$/, "") === "/blogs" ||
    pathname.startsWith("/blogs/category/");

  return (
    <DiscoverySections
      showNewsletter={!isBlogListing}
      showStreams={isCollegeDirectory}
      featuredScope={featuredScope}
    />
  );
}
