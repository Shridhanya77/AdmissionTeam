import type { Metadata } from "next";
import { Suspense } from "react";
import { notFound } from "next/navigation";
import CategoryListing from "@/components/category/CategoryListing";
import { fetchAllPages, geography, schools } from "@/lib/api";
import { pageMetadata } from "@/lib/seo";
import { toSeoSlug } from "@/lib/seo-slugs";
import { cmsMetadata } from "@/lib/cms";

type PageProps = {
  searchParams?: Record<string, string | string[] | undefined>;
};

function first(value?: string | string[]) {
  return Array.isArray(value) ? value[0] ?? "" : value ?? "";
}

const fallbackMetadata: Metadata = pageMetadata({
  title: "Schools in India | AdmissionTeam",
  description: "Explore and compare schools by location, education board, school type, and annual fees.",
  path: "/schools/",
  keywords: ["school directory", "schools in India", "boarding schools", "education boards"],
  image: "/branding/category-boarding.jpg",
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/schools", fallbackMetadata);
}

export default async function SchoolsPage({ searchParams }: PageProps) {
  const stateParam = first(searchParams?.state_slug);
  const cityParam = first(searchParams?.city_slug);
  const boardParam = first(searchParams?.board_slug);
  const gradeParam = first(searchParams?.grade_slug);
  const typeParam = first(searchParams?.school_type_slug);

  let stateId = first(searchParams?.state);
  let cityId = first(searchParams?.city);
  let boardId = first(searchParams?.board);
  let gradeId = first(searchParams?.grade);
  let schoolTypeId = first(searchParams?.boarding);

  if (stateParam) {
    const stateRows = await fetchAllPages(await geography.states(), 500);
    const state = stateRows.find((row) =>
      row.status && toSeoSlug(row.slug || row.state_name) === stateParam,
    );
    if (!state) notFound();
    stateId = state.state_id;
  }
  if (cityParam) {
    const cityRows = stateId
      ? await fetchAllPages(await geography.citiesOf(stateId), 500)
      : await fetchAllPages(await geography.cities(), 1000);
    const city = cityRows.find((row) =>
      row.status && toSeoSlug(row.slug || row.city_name) === cityParam,
    );
    if (!city) notFound();
    cityId = city.city_id;
    stateId = city.state_id;
  }
  if (boardParam) {
    const boardRows = await fetchAllPages(await schools.boards());
    const board = boardRows.find((row) =>
      row.status && toSeoSlug(row.slug || row.board_name) === boardParam,
    );
    if (!board) notFound();
    boardId = board.board_id;
  }
  if (gradeParam) {
    const gradeRows = await fetchAllPages(await schools.grades());
    const grade = gradeRows.find((row) =>
      row.status && toSeoSlug(row.grade_code || row.grade_name) === gradeParam,
    );
    if (!grade) notFound();
    gradeId = grade.grade_id;
  }
  if (typeParam) {
    const typeRows = await fetchAllPages(await schools.types());
    const type = typeRows.find((row) =>
      row.status && toSeoSlug(row.slug || row.type_name) === typeParam,
    );
    if (!type) notFound();
    schoolTypeId = type.school_type_id;
  }

  return (
    <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
      <CategoryListing
        category="BOARDING_SCHOOL"
        title="Discover Boarding Schools"
        intro="Explore verified schools across India, compare education boards and facilities, and discover the right environment for your child's education."
        emptyLabel="No verified schools are published yet."
        image="/branding/category-boarding.jpg"
        filters={{ gender: true, board: true, classes: true, boarding: true, fees: true }}
        presetStateId={stateId}
        presetCityId={cityId}
        presetBoardId={boardId}
        presetGradeId={gradeId}
        presetSchoolTypeId={schoolTypeId}
      />
    </Suspense>
  );
}
