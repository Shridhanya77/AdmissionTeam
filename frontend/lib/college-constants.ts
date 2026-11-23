/**
 * AdmissionTeam – College-specific constants and label maps.
 * Used by listing filters, profile pages, and structured-data builders.
 */

// ─── Institution Categories ──────────────────────────────────────────────────

export const INSTITUTION_CATEGORIES = [
  { value: "BOARDING_SCHOOL",      label: "Boarding Schools",       slug: "boarding-schools" },
  { value: "MANAGEMENT_COLLEGE",   label: "Management Colleges",    slug: "management-colleges" },
  { value: "ENGINEERING_COLLEGE",  label: "Engineering Colleges",   slug: "engineering-colleges" },
] as const;

export type InstitutionCategoryValue =
  (typeof INSTITUTION_CATEGORIES)[number]["value"];

export type InstitutionCategorySlug =
  (typeof INSTITUTION_CATEGORIES)[number]["slug"];

/** Map slug → API value  e.g. "management-colleges" → "MANAGEMENT_COLLEGE" */
export const SLUG_TO_INSTITUTION_CATEGORY: Record<InstitutionCategorySlug, InstitutionCategoryValue> = {
  "boarding-schools":     "BOARDING_SCHOOL",
  "management-colleges":  "MANAGEMENT_COLLEGE",
  "engineering-colleges": "ENGINEERING_COLLEGE",
};

/** Map API value → slug */
export const INSTITUTION_CATEGORY_TO_SLUG: Record<InstitutionCategoryValue, InstitutionCategorySlug> = {
  BOARDING_SCHOOL:     "boarding-schools",
  MANAGEMENT_COLLEGE:  "management-colleges",
  ENGINEERING_COLLEGE: "engineering-colleges",
};

export function institutionCategoryLabel(value: InstitutionCategoryValue | null | undefined): string {
  return INSTITUTION_CATEGORIES.find((c) => c.value === value)?.label ?? "Institution";
}

// ─── Degree Types ────────────────────────────────────────────────────────────

export const DEGREE_TYPES = [
  // Management
  { value: "MBA",     label: "MBA",                      category: "MANAGEMENT_COLLEGE" },
  { value: "PGDM",    label: "PGDM",                     category: "MANAGEMENT_COLLEGE" },
  { value: "BBA",     label: "BBA",                      category: "MANAGEMENT_COLLEGE" },
  { value: "BCOM",    label: "B.Com",                    category: "MANAGEMENT_COLLEGE" },
  { value: "MCOM",    label: "M.Com",                    category: "MANAGEMENT_COLLEGE" },
  { value: "EXEC_MBA",label: "Executive MBA",            category: "MANAGEMENT_COLLEGE" },
  // Engineering
  { value: "BTECH",   label: "B.Tech",                   category: "ENGINEERING_COLLEGE" },
  { value: "BE",      label: "B.E.",                     category: "ENGINEERING_COLLEGE" },
  { value: "MTECH",   label: "M.Tech",                   category: "ENGINEERING_COLLEGE" },
  { value: "MCA",     label: "MCA",                      category: "ENGINEERING_COLLEGE" },
  { value: "DIPLOMA", label: "Diploma / Polytechnic",    category: "ENGINEERING_COLLEGE" },
  { value: "BARCH",   label: "B.Arch",                   category: "ENGINEERING_COLLEGE" },
] as const;

export type DegreeTypeValue = (typeof DEGREE_TYPES)[number]["value"];

export function degreeTypeLabel(value: DegreeTypeValue | string | null | undefined): string {
  return DEGREE_TYPES.find((d) => d.value === value)?.label ?? (value ?? "");
}

export function degreeTypesForCategory(category: InstitutionCategoryValue | null | undefined) {
  return DEGREE_TYPES.filter((d) => d.category === category);
}

// ─── Entrance Exams ──────────────────────────────────────────────────────────

export const ENTRANCE_EXAMS = [
  // Engineering
  { value: "JEE_MAIN",   label: "JEE Main",   category: "ENGINEERING_COLLEGE" },
  { value: "JEE_ADV",    label: "JEE Advanced",category: "ENGINEERING_COLLEGE" },
  { value: "MHT_CET",    label: "MHT-CET",    category: "ENGINEERING_COLLEGE" },
  { value: "WBJEE",      label: "WBJEE",       category: "ENGINEERING_COLLEGE" },
  { value: "KCET",       label: "KCET",        category: "ENGINEERING_COLLEGE" },
  { value: "TANCET",     label: "TANCET",      category: "ENGINEERING_COLLEGE" },
  { value: "AP_EAPCET",  label: "AP EAPCET",   category: "ENGINEERING_COLLEGE" },
  { value: "GATE",       label: "GATE",        category: "ENGINEERING_COLLEGE" },
  // Management
  { value: "CAT",        label: "CAT",         category: "MANAGEMENT_COLLEGE" },
  { value: "XAT",        label: "XAT",         category: "MANAGEMENT_COLLEGE" },
  { value: "GMAT",       label: "GMAT",        category: "MANAGEMENT_COLLEGE" },
  { value: "MAT",        label: "MAT",         category: "MANAGEMENT_COLLEGE" },
  { value: "CMAT",       label: "CMAT",        category: "MANAGEMENT_COLLEGE" },
  { value: "SNAP",       label: "SNAP",        category: "MANAGEMENT_COLLEGE" },
  { value: "NMAT",       label: "NMAT",        category: "MANAGEMENT_COLLEGE" },
  { value: "IIFT",       label: "IIFT",        category: "MANAGEMENT_COLLEGE" },
] as const;

export type EntranceExamValue = (typeof ENTRANCE_EXAMS)[number]["value"];

export function entranceExamLabel(value: EntranceExamValue | string | null | undefined): string {
  return ENTRANCE_EXAMS.find((e) => e.value === value)?.label ?? (value ?? "");
}

export function entranceExamsForCategory(category: InstitutionCategoryValue | null | undefined) {
  return ENTRANCE_EXAMS.filter((e) => e.category === category);
}

// ─── Accreditation / Ranking ─────────────────────────────────────────────────

export const NAAC_GRADES = [
  { value: "A_PLUS_PLUS", label: "A++" },
  { value: "A_PLUS",      label: "A+" },
  { value: "A",           label: "A" },
  { value: "B_PLUS_PLUS", label: "B++" },
  { value: "B_PLUS",      label: "B+" },
  { value: "B",           label: "B" },
  { value: "C",           label: "C" },
] as const;

export type NaacGradeValue = (typeof NAAC_GRADES)[number]["value"];

export function naacGradeLabel(value: NaacGradeValue | string | null | undefined): string {
  return NAAC_GRADES.find((g) => g.value === value)?.label ?? (value ?? "");
}

// ─── Ownership Types ─────────────────────────────────────────────────────────

export const OWNERSHIP_TYPES = [
  { value: "GOVERNMENT",          label: "Government" },
  { value: "GOVERNMENT_AIDED",    label: "Government Aided" },
  { value: "PRIVATE",             label: "Private" },
  { value: "DEEMED",              label: "Deemed University" },
  { value: "AUTONOMOUS",          label: "Autonomous" },
] as const;

export type OwnershipTypeValue = (typeof OWNERSHIP_TYPES)[number]["value"];

export function ownershipTypeLabel(value: OwnershipTypeValue | string | null | undefined): string {
  return OWNERSHIP_TYPES.find((o) => o.value === value)?.label ?? (value ?? "");
}

// ─── Specializations (popular) ───────────────────────────────────────────────

export const MANAGEMENT_SPECIALIZATIONS = [
  "Finance", "Marketing", "Human Resources", "Operations",
  "Information Technology", "International Business", "Entrepreneurship",
  "Healthcare Management", "Rural Management", "Agri-Business",
];

export const ENGINEERING_SPECIALIZATIONS = [
  "Computer Science Engineering",
  "Information Technology",
  "Electronics & Communication Engineering",
  "Mechanical Engineering",
  "Civil Engineering",
  "Electrical Engineering",
  "Chemical Engineering",
  "Biotechnology",
  "Aerospace Engineering",
  "Data Science & AI",
];
