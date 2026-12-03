import type { Metadata } from "next";
import CollegeDirectory, { type DirectoryFilters } from "@/components/category/CollegeDirectory";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Management Colleges in India | AdmissionTeam",
  description: "Browse verified management colleges on AdmissionTeam. Programmes, fees, cutoffs, and placements stay blank until a sourced record is published.",
  path: "/management-colleges/",
  keywords: ["management colleges", "MBA", "PGDM", "AdmissionTeam"],
  image: "/branding/category-management.jpg",
});

type PageProps = {
  searchParams?: Record<string, string | string[] | undefined>;
};

function firstSearchParam(value?: string | string[]) {
  return Array.isArray(value) ? value[0] ?? "" : value ?? "";
}

function initialFilters(params: PageProps["searchParams"]): Partial<DirectoryFilters> {
  const pageSize = Number(firstSearchParam(params?.page_size));
  const requestedPage = Number(firstSearchParam(params?.page));
  const ordering = firstSearchParam(params?.ordering);
  return {
    state: firstSearchParam(params?.state),
    city: firstSearchParam(params?.city),
    search: firstSearchParam(params?.search),
    course: firstSearchParam(params?.course),
    specialization: firstSearchParam(params?.specialization),
    ownership: firstSearchParam(params?.ownership),
    affiliation: firstSearchParam(params?.affiliation),
    accreditation: firstSearchParam(params?.accreditation),
    entrance_exam: firstSearchParam(params?.entrance_exam),
    min_fee: firstSearchParam(params?.min_fee),
    max_fee: firstSearchParam(params?.max_fee),
    page: Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1,
    page_size: [12, 24, 48].includes(pageSize) ? pageSize : 12,
    ordering: ["college_name", "-college_name", "established_year", "-established_year", "-created_at"].includes(ordering)
      ? ordering as DirectoryFilters["ordering"]
      : "college_name",
  };
}

export default function ManagementCollegesPage({ searchParams }: PageProps) {
  return (
    <CollegeDirectory
      category="MANAGEMENT"
      title="Discover Management Colleges"
      intro="Explore management colleges across India, compare courses, understand published fees and find the right institution."
      emptyLabel="No verified management colleges are published yet."
      image="/branding/category-management.jpg"
      initialFilters={initialFilters(searchParams)}
    />
  );
}
