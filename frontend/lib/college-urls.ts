import { profileSectionPath, toSeoSlug } from "@/lib/seo-slugs";

export type CollegeCategory = "ENGINEERING" | "MANAGEMENT";

export type CollegeProfilePathFields = {
  slug: string;
  college_name?: string;
  country_slug?: string | null;
  country_name?: string | null;
  state_slug?: string | null;
  city_slug?: string | null;
};

export function collegeDirectoryPath(
  category?: CollegeCategory | null,
  filters: Record<string, string | undefined> = {},
): string {
  const country = filters.country_slug || filters.country;
  const state = filters.state || filters.state_slug;
  const city = filters.city || filters.city_slug;
  const segments = state
    ? [
        toSeoSlug(country || "india"),
        toSeoSlug(state),
        ...(city ? [toSeoSlug(city)] : []),
        "colleges",
      ]
    : country
      ? [toSeoSlug(country), "colleges"]
      : ["colleges"];
  if (category) segments.push(category.toLowerCase());
  const filtersPath = Object.entries(filters)
    .filter((entry): entry is [string, string] => {
      const [key, value] = entry;
      if (!value) return false;
      if (["country", "country_slug"].includes(key)) return false;
      if (state && ["state", "state_slug"].includes(key)) return false;
      if (state && city && ["city", "city_slug"].includes(key)) return false;
      return true;
    })
    .flatMap(([key, value]) => {
      const filterKey = toSeoSlug(key);
      const filterValue = filterKey === "ordering" && value.startsWith("-")
        ? `descending-${toSeoSlug(value.slice(1))}`
        : toSeoSlug(value);
      return [filterKey, filterValue];
    });
  if (filtersPath.length) segments.push("filter", ...filtersPath);
  return `/${segments.join("/")}/`;
}

export function legacyCollegeDirectoryRedirect(
  category: CollegeCategory,
  searchParams?: Record<string, string | string[] | undefined>,
): string {
  const filters: Record<string, string> = {};
  Object.entries(searchParams ?? {}).forEach(([key, value]) => {
    if (key === "category" || value === undefined) return;
    filters[key] = (Array.isArray(value) ? value[0] : value) ?? "";
  });
  return collegeDirectoryPath(category, filters);
}

/** Public profile URL for a college based on its location and slug. */
export function collegeProfilePath(college: string | CollegeProfilePathFields): string {
  if (typeof college === "string") {
    return `/colleges/${toSeoSlug(college)}/`;
  }
  const slug = toSeoSlug(college.slug || college.college_name || "");
  if (college.state_slug && college.city_slug) {
    const country = toSeoSlug(college.country_slug || college.country_name || "india");
    return `/${country}/${toSeoSlug(college.state_slug)}/${toSeoSlug(college.city_slug)}/college/${slug}/`;
  }
  return `/colleges/${slug}/`;
}

export function collegeCityPath(stateSlug: string, citySlug: string, countrySlug = "india"): string {
  return `/${toSeoSlug(countrySlug)}/${toSeoSlug(stateSlug)}/${toSeoSlug(citySlug)}/colleges/`;
}

export function collegeSectionPath(profilePath: string, section?: string | null): string {
  return profileSectionPath(profilePath, section);
}
