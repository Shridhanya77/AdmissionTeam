import { homeSchoolCategory } from "@/lib/seo-slugs";

export type ContactCategory = "BOARDING_SCHOOL" | "DAY_SCHOOL" | "ENGINEERING_COLLEGE" | "MANAGEMENT_COLLEGE";

export function contactCategoryForSchool(school: {
  institution_category?: string | null;
  school_types_detail?: { type_code: string; slug?: string; type_name?: string }[];
}): ContactCategory | null {
  if (school.institution_category === "ENGINEERING_COLLEGE" || school.institution_category === "MANAGEMENT_COLLEGE") {
    return school.institution_category;
  }
  const types = school.school_types_detail ?? [];
  const families = types.map((type) => homeSchoolCategory(type.type_code, type.slug ?? "", type.type_name ?? ""));
  const hasDay = families.includes("day-school");
  const hasBoarding = families.includes("residential-school");
  if (hasDay && !hasBoarding) return "DAY_SCHOOL";
  if (school.institution_category === "BOARDING_SCHOOL" || hasBoarding) return "BOARDING_SCHOOL";
  return null;
}
