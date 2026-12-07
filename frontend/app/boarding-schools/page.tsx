import { redirect } from "next/navigation";
import { schoolDirectoryFilteredPath } from "@/lib/school-urls";

type PageProps = {
  searchParams?: Record<string, string | string[] | undefined>;
};

export default function BoardingSchoolsPage({ searchParams }: PageProps) {
  const filters: Record<string, string> = {};
  const keys: Record<string, string> = {
    state_slug: "state",
    city_slug: "city",
    board_slug: "board",
    grade_slug: "grade",
    school_type_slug: "school_type",
    boarding: "school_type",
    q: "q",
    search: "q",
    gender: "gender",
    degree: "degree",
    specialization: "specialization",
    exam: "exam",
    accreditation: "accreditation",
    min_fee: "min_fee",
    max_fee: "max_fee",
    sort: "sort",
    page: "page",
  };
  Object.entries(searchParams ?? {}).forEach(([key, value]) => {
    const filterKey = keys[key];
    if (!filterKey || value === undefined) return;
    filters[filterKey] = (Array.isArray(value) ? value[0] : value) ?? "";
  });
  redirect(schoolDirectoryFilteredPath(filters));
}
