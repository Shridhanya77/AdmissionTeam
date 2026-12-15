import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { ArrowUpRight, GraduationCap } from "lucide-react";
import { pageMetadata } from "@/lib/seo";
import CollegeCityDirectory from "@/components/category/CollegeCityDirectory";
import CollegeDirectory, { type DirectoryFilters } from "@/components/category/CollegeDirectory";
import { collegeCityPath, collegeDirectoryPath, legacyCollegeDirectoryRedirect, type CollegeCategory } from "@/lib/college-urls";
import { fetchAllPages, geography, schools, type SchoolFAQListItem } from "@/lib/api";
import { toSeoSlug } from "@/lib/seo-slugs";
import SchoolFaqList from "@/components/SchoolFaqList";
import { cmsMetadata } from "@/lib/cms";

type PageProps = {
  searchParams?: Record<string, string | string[] | undefined>;
};

function firstSearchParam(value?: string | string[]) {
  return Array.isArray(value) ? value[0] ?? "" : value ?? "";
}

function selectedCategory(value: string): CollegeCategory | null {
  if (value === "engineering") return "ENGINEERING";
  if (value === "management") return "MANAGEMENT";
  return null;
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

export async function generateMetadata({ searchParams }: PageProps): Promise<Metadata> {
  const category = selectedCategory(firstSearchParam(searchParams?.category));
  const title = category === "ENGINEERING"
    ? "Engineering Colleges in India | AdmissionTeam"
    : category === "MANAGEMENT"
      ? "Management Colleges in India | AdmissionTeam"
      : "Explore Colleges in India | AdmissionTeam";
  const fallback = pageMetadata({
    title,
    description: "Explore college directories on AdmissionTeam and find institution details, courses, admissions, and more.",
    path: collegeDirectoryPath(category),
    keywords: ["colleges in India", "engineering colleges", "management colleges", "AdmissionTeam"],
  });
  return cmsMetadata(
    category === "ENGINEERING"
      ? "/engineering-colleges"
      : category === "MANAGEMENT"
        ? "/management-colleges"
        : "/colleges",
    fallback,
  );
}

export default async function CollegesPage({ searchParams }: PageProps) {
  const category = selectedCategory(firstSearchParam(searchParams?.category));
  if (category) redirect(legacyCollegeDirectoryRedirect(category, searchParams));
  let stateId = firstSearchParam(searchParams?.state);
  let cityId = firstSearchParam(searchParams?.city);
  const stateSlug = firstSearchParam(searchParams?.state_slug);
  let resolvedStateSlug = stateSlug;
  let resolvedCitySlug = firstSearchParam(searchParams?.city_slug);
  let resolvedCountrySlug = firstSearchParam(searchParams?.country_slug) || firstSearchParam(searchParams?.country);

  if (stateSlug) {
    const stateRows = await fetchAllPages(await geography.states(), 500);
    const state = stateRows.find((row) =>
      row.status && toSeoSlug(row.slug || row.state_name) === stateSlug,
    );
    if (!state) notFound();
    stateId = state.state_id;
    resolvedCountrySlug = toSeoSlug(state.country_name);
  }
  if (resolvedCitySlug) {
    const cityRows = stateId
      ? await fetchAllPages(await geography.citiesOf(stateId), 500)
      : await fetchAllPages(await geography.cities(), 1000);
    const city = cityRows.find((row) =>
      row.status && toSeoSlug(row.slug || row.city_name) === resolvedCitySlug,
    );
    if (!city) notFound();
    cityId = city.city_id;
    stateId = city.state_id;
    resolvedCountrySlug = city.country_slug || toSeoSlug(city.country_name);
    resolvedCitySlug = toSeoSlug(city.slug || city.city_name);
    resolvedStateSlug = toSeoSlug(city.state_slug || city.state_name);
    resolvedCountrySlug = city.country_slug || toSeoSlug(city.country_name);
  }
  if (cityId && !category) {
    if (!resolvedCitySlug) {
      const cityRows = await fetchAllPages(await geography.cities(), 1000);
      const city = cityRows.find((row) => row.city_id === cityId && row.status);
      if (city) {
        resolvedCitySlug = toSeoSlug(city.slug || city.city_name);
        resolvedStateSlug = toSeoSlug(city.state_slug || city.state_name);
      }
    }
    if (resolvedStateSlug && resolvedCitySlug) {
      redirect(collegeCityPath(resolvedStateSlug, resolvedCitySlug, resolvedCountrySlug || "india"));
    }
    return (
      <CollegeCityDirectory
        cityId={cityId}
        stateId={stateId}
        stateSlug={resolvedStateSlug}
        citySlug={resolvedCitySlug}
        countrySlug={resolvedCountrySlug || "india"}
      />
    );
  }
  if (category) {
    const engineering = category === "ENGINEERING";
    return (
      <CollegeDirectory
        category={category}
        title={engineering ? "Discover Engineering Colleges" : "Discover Management Colleges"}
        intro={engineering
          ? "Explore engineering colleges across India, compare courses, understand published fees and find the right institution."
          : "Explore management colleges across India, compare courses, understand published fees and find the right institution."}
        emptyLabel={`No verified ${engineering ? "engineering" : "management"} colleges are published yet.`}
        image={engineering ? "/branding/category-engineering.jpg" : "/branding/category-management.jpg"}
        initialFilters={{ ...initialFilters(searchParams), state: stateId, city: cityId }}
      />
    );
  }

  let directoryFaqs: SchoolFAQListItem[] = [];
  let directoryFaqError = "";
  try {
    directoryFaqs = await schools.faqs({
      page_scope: "LISTING",
      institution_type: "COLLEGE",
    });
  } catch (reason) {
    directoryFaqError = reason instanceof Error ? reason.message : "Could not load college directory FAQs.";
    console.error("Could not load college directory FAQs.", reason);
  }

  return (
    <main className="at-college-hub">
      <div className="at-college-hub__inner">
        <nav className="at-college-hub__breadcrumb" aria-label="Breadcrumb">
          <Link href="/">Home</Link>
          <span aria-hidden="true">/</span>
          <span>Colleges</span>
        </nav>

        <section className="at-college-hub__hero">
          <div>
            <p className="at-college-hub__eyebrow">AdmissionTeam · College discovery</p>
            <h1>Find a college for what comes next.</h1>
            <p>
              Explore college directories by study path, then browse institution
              profiles and the information available for each one.
            </p>
          </div>
          <div className="at-college-hub__mark" aria-hidden="true">
            <GraduationCap size={48} strokeWidth={1.4} />
            <span>Make your next move</span>
          </div>
        </section>

        <section className="at-college-hub__choices" aria-label="Choose a college directory">
          <Link className="at-college-hub__card at-college-hub__card--engineering" href={collegeDirectoryPath("ENGINEERING")}>
            <span className="at-college-hub__number">01</span>
            <div>
              <p>Explore by study path</p>
              <h2>Engineering colleges</h2>
              <span>Browse institutions and their published details.</span>
            </div>
            <ArrowUpRight size={22} aria-hidden="true" />
          </Link>
          <Link className="at-college-hub__card at-college-hub__card--management" href={collegeDirectoryPath("MANAGEMENT")}>
            <span className="at-college-hub__number">02</span>
            <div>
              <p>Explore by study path</p>
              <h2>Management colleges</h2>
              <span>Browse institutions and their published details.</span>
            </div>
            <ArrowUpRight size={22} aria-hidden="true" />
          </Link>
        </section>
      </div>
      <SchoolFaqList
        schoolName="college directory"
        city="India"
        description="Common questions about exploring and comparing colleges on AdmissionTeam."
        items={directoryFaqs}
      />
      {directoryFaqError && <p className="at-empty" role="alert">{directoryFaqError}</p>}
    </main>
  );
}
