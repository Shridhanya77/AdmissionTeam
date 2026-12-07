import { toSeoSlug } from "@/lib/seo-slugs";

export type CollegeCategory = "ENGINEERING" | "MANAGEMENT";

export function collegeDirectoryPath(
  category?: CollegeCategory | null,
  filters: Record<string, string | undefined> = {},
): string {
  const segments = category ? ["colleges", category.toLowerCase()] : ["colleges"];
  const filtersPath = Object.entries(filters)
    .filter((entry): entry is [string, string] => Boolean(entry[1]))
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

/** Public profile URL for a college based on its assigned categories. */
export function collegeProfilePath(slug: string): string {
  return `/colleges/${slug}/`;
}

export function collegeCityPath(stateSlug: string, citySlug: string): string {
  return `/colleges/city/${toSeoSlug(stateSlug)}/${toSeoSlug(citySlug)}/`;
}
