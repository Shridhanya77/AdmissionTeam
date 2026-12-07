import type { ParentApplication } from "@/lib/api";
import { collegeProfilePath, type CollegeCategory } from "@/lib/college-urls";
import { schoolProfilePathFromSlugs } from "@/lib/seo-slugs";
import type { ParentDashboardData } from "@/lib/api";

export type ShortlistItem = ParentDashboardData["shortlist"][number] & {
  institution_type?: "school" | "college";
  college_id?: string;
  college_name?: string;
  categories?: CollegeCategory[];
  logo_url?: string;
};

export function shortlistItemKey(item: ShortlistItem): string {
  return item.school_id ?? item.college_id ?? item.shortlist_id;
}

export function shortlistItemName(item: ShortlistItem): string {
  return item.school_name ?? item.college_name ?? "Institution";
}

export function shortlistItemHref(item: ShortlistItem): string {
  if (item.institution_type === "college" || item.college_id) {
    return collegeProfilePath({
      slug: item.slug,
      college_name: item.college_name,
      state_slug: item.state_slug,
      city_slug: item.city_slug,
    });
  }
  return schoolProfilePathFromSlugs({
    countrySlug: item.country_slug ?? "india",
    stateSlug: item.state_slug ?? "",
    citySlug: item.city_slug ?? "",
    localitySlug: item.location_slug,
    schoolSlug: item.slug,
    schoolName: item.school_name,
    schoolTypes: item.school_types_detail ?? [],
  });
}

export function applicationInstitutionName(application: ParentApplication): string {
  if (application.school?.school_name) return application.school.school_name;
  if (application.college?.college_name) return application.college.college_name;
  return "Institution";
}

export function applicationInstitutionLocation(application: ParentApplication): string {
  const city = application.school?.city_name ?? application.college?.city_name ?? "";
  const state = application.school?.state_name ?? application.college?.state_name ?? "";
  return [city, state].filter(Boolean).join(", ");
}

export function applicationDetailContact(application: ParentApplication) {
  return application.school ?? application.college;
}