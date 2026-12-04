export type CollegeCategory = "ENGINEERING" | "MANAGEMENT";

/** Public profile URL for a college based on its assigned categories. */
export function collegeProfilePath(
  slug: string,
  categories: readonly CollegeCategory[],
): string {
  const hasEngineering = categories.includes("ENGINEERING");
  const hasManagement = categories.includes("MANAGEMENT");
  if (hasEngineering && hasManagement) {
    return `/colleges/${slug}/`;
  }
  if (hasManagement) {
    return `/management-colleges/${slug}/`;
  }
  return `/engineering-colleges/${slug}/`;
}
