import type { Metadata } from "next";
import { Suspense } from "react";
import { notFound, redirect } from "next/navigation";
import { ApiError, colleges, fees, fetchAllPages, geography, schools } from "@/lib/api";
import type { AcademicYearListItem, BoardListItem, CityListItem, CountryListItem, LocationListItem, SchoolDetail, SchoolTypeListItem, StateListItem } from "@/lib/api";
import {
  homeSchoolCategoryFromValue,
  homeSchoolTypeIds,
  schoolTypeCategory,
  schoolTypeLabel,
  toSeoSlug,
  withTrailingSlash,
  type HomeSchoolCategory,
} from "@/lib/seo-slugs";
import SchoolProfile, { schoolProfilePath } from "@/components/SchoolProfile";
import CategoryInstitutionProfile from "@/components/category/CategoryInstitutionProfile";
import CollegeProfile from "@/components/category/CollegeProfile";
import CollegeCityDirectory from "@/components/category/CollegeCityDirectory";
import CollegeDirectory, { type DirectoryFilters } from "@/components/category/CollegeDirectory";
import CategoryListing from "@/components/category/CategoryListing";
import SchoolDiscovery from "@/components/SchoolDiscovery";
import PlaceDirectory from "@/components/category/PlaceDirectory";
import StateSchoolHighlights from "@/components/category/StateSchoolHighlights";
import { listingCopy, pageMetadata } from "@/lib/seo";
import { boardListingPath, indiaRegionBoardListingPath, indiaRegionListingPath, schoolCityDirectoryPath, schoolDirectoryPath, schoolSearchPath, schoolStateDirectoryPath, withCategorySegment } from "@/lib/school-urls";
import { collegeCityPath, collegeDirectoryPath, collegeProfilePath, collegeSectionPath } from "@/lib/college-urls";
import { isSchoolSectionId, schoolSectionPath, schoolSectionSeo } from "@/lib/school-sections";
import { breadcrumbJsonLd } from "@/lib/structured-data";
import JsonLd from "@/components/JsonLd";
import { indiaRegionBySlug } from "@/lib/india-regions";
import { publicSchoolImageUrl } from "@/lib/school-media";
import { entranceExamsForCategory, OWNERSHIP_TYPES } from "@/lib/college-constants";
import { cmsMetadata, getPublicCmsSeo, getPublicRedirect } from "@/lib/cms";
import { PageCategory } from "@/components/contact/CategoryContact";
import { contactCategoryForSchool } from "@/lib/contact-category";
import {
  isSchoolProfileSegmentPath,
  profileSegmentsWithoutTypeSuffix,
  schoolGeographyMatchesProfilePath,
  schoolSlugFromProfileSegments,
  schoolSlugMatchesProfilePath,
} from "@/lib/school-profile-route";

export const dynamic = "force-dynamic";

type Place = { country: CountryListItem; state?: StateListItem; city?: CityListItem; location?: LocationListItem };
type PlaceListingCategory = HomeSchoolCategory | "day-boarding-school";
type Props = {
  params: { segments?: string[] };
  searchParams?: Record<string, string | string[] | undefined> & {
    type?: string;
    home_category?: string;
  };
};

function placeBreadcrumbs(place: Place, category?: PlaceListingCategory) {
  const country = toSeoSlug(place.country.slug);
  const items = [
    { name: "Home", url: "/" },
    { name: place.country.country_name, url: withTrailingSlash(`/${country}`) },
  ];
  if (place.state) {
    const state = toSeoSlug(place.state.slug);
    items.push({ name: place.state.state_name, url: withTrailingSlash(`/${country}/${state}`) });
    if (place.city) {
      const city = toSeoSlug(place.city.slug);
      items.push({ name: place.city.city_name, url: withTrailingSlash(`/${country}/${state}/${city}`) });
      if (place.location) {
        items.push({
          name: place.location.location_name,
          url: withTrailingSlash(`/${country}/${state}/${city}/${toSeoSlug(place.location.slug)}`),
        });
      }
    }
  }
  if (category) {
    items.push({
      name: category === "day-school"
        ? "Day Schools"
        : category === "day-boarding-school"
          ? "Day Boarding Schools"
          : "Boarding Schools",
      url: placeListingPath(place, category),
    });
  }
  return items;
}

async function resolvePlace(slugs: string[]): Promise<Place> {
  const [countrySlug, stateSlug, citySlug, localitySlug] = slugs;
  const countries = await fetchAllPages(await geography.countries());
  const country = countries.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(countrySlug));
  if (!country) notFound();
  if (!stateSlug) return { country };
  const states = await fetchAllPages(await geography.statesOf(country.country_id));
  const state = states.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(stateSlug) && row.country_id === country.country_id);
  if (!state) notFound();
  if (!citySlug) return { country, state };
  const cities = await fetchAllPages(await geography.citiesOf(state.state_id));
  const city = cities.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(citySlug) && row.state_id === state.state_id);
  if (!city) notFound();
  if (!localitySlug) return { country, state, city };
  const locations = await fetchAllPages(await geography.locationsOf(city.city_id));
  const location = locations.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(localitySlug) && row.city_id === city.city_id);
  if (!location) notFound();
  return { country, state, city, location };
}

async function findCountryBySlug(slug: string): Promise<CountryListItem | undefined> {
  const countries = await fetchAllPages(await geography.countries());
  return countries.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(slug));
}

async function resolveStateCity(stateSlug: string, citySlug: string) {
  const states = await fetchAllPages(await geography.states(), 500);
  const state = states.find(
    (row) => row.status && toSeoSlug(row.slug || row.state_name) === toSeoSlug(stateSlug),
  );
  if (!state) notFound();

  const cities = await fetchAllPages(await geography.citiesOf(state.state_id), 500);
  const city = cities.find(
    (row) => row.status && toSeoSlug(row.slug || row.city_name) === toSeoSlug(citySlug),
  );
  if (!city) notFound();
  return { state, city };
}

async function resolveTypes(typeSlug?: string): Promise<SchoolTypeListItem[]> {
  const allTypes = (await fetchAllPages(await schools.types())).filter((row) => row.status);
  const category = typeSlug === "full-boarding-school"
    ? "boarding-school"
    : typeSlug === "boarding-schools"
      ? "residential-school"
      : typeSlug ?? "day-school";
  const types = allTypes.filter((row) => schoolTypeCategory(row.type_code, row.slug, row.type_name) === category);
  if (types.length) return types;
  if (category === "residential-school") {
    const residential = allTypes.filter((row) => {
      const resolved = schoolTypeCategory(row.type_code, row.slug, row.type_name);
      return resolved === "boarding-school" || resolved === "day-boarding-school";
    });
    if (residential.length) return residential;
  }
  notFound();
}

async function resolveHomeTypes(category: HomeSchoolCategory): Promise<SchoolTypeListItem[]> {
  const allTypes = (await fetchAllPages(await schools.types())).filter((row) => row.status);
  const ids = new Set(homeSchoolTypeIds(allTypes, category));
  const types = allTypes.filter((type) => ids.has(type.school_type_id));
  if (!types.length) notFound();
  return types;
}

async function findActiveBoard(slug: string): Promise<BoardListItem | undefined> {
  const boards = await fetchAllPages(await schools.boards());
  return boards.find(
    (row) =>
      row.status &&
      [row.slug, row.board_code, row.board_name].some(
        (value) => toSeoSlug(value) === toSeoSlug(slug),
      ),
  );
}

function schoolRoutePath(
  school: SchoolDetail,
  section?: string,
  enquiry = false,
) {
  const profilePath = schoolProfilePath(school);
  if (enquiry) return `${profilePath}enquiry/`;
  return schoolSectionPath(profilePath, section);
}

function legacyBoardSlug(segment: string | undefined): string | undefined {
  if (!segment) return undefined;
  const prefix = /^board(?:=|%3d)/i;
  return prefix.test(segment) ? segment.replace(prefix, "") : undefined;
}

/**
 * Legacy `?type=` values map onto the two canonical listing families. Day
 * Boarding belongs to both families, so it resolves to the day-school family —
 * matching `homeSchoolCategoryForIds` on the client.
 */
function singleSearchParam(value?: string | string[]): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function legacyTypeCategory(value?: string): HomeSchoolCategory | null {
  if (!value) return null;
  if (value === "day-school" || value === "day-boarding-school") return "day-school";
  return homeSchoolCategoryFromValue(value);
}

/** Legacy query keys that used to encode the day/boarding listing category. */
const LEGACY_CATEGORY_KEYS = ["category", "home_category", "type"] as const;

function hasLegacyCategoryParam(searchParams: Props["searchParams"]): boolean {
  return LEGACY_CATEGORY_KEYS.some((key) => searchParams?.[key] !== undefined);
}

/** Day/boarding selection carried by a legacy query string, if any. */
function requestedListingCategory(searchParams: Props["searchParams"]): HomeSchoolCategory | null {
  return (
    legacyTypeCategory(singleSearchParam(searchParams?.type)) ??
    homeSchoolCategoryFromValue(singleSearchParam(searchParams?.category)) ??
    homeSchoolCategoryFromValue(searchParams?.home_category)
  );
}

/**
 * Canonical URL for a typed listing. The day/boarding category becomes the
 * trailing path segment (`day-schools` / `boarding-schools`) and every
 * unrelated filter (board, gender, fees…) is preserved.
 */
function listingRedirectTarget(
  path: string,
  category: PlaceListingCategory | null,
  searchParams: Props["searchParams"],
): string {
  const query = new URLSearchParams();
  Object.entries(searchParams ?? {}).forEach(([key, value]) => {
    if (
      value === undefined ||
      (LEGACY_CATEGORY_KEYS as readonly string[]).includes(key) ||
      (category === "day-boarding-school" && key === "school_type")
    ) return;
    (Array.isArray(value) ? value : [value]).forEach((item) => query.append(key, item));
  });
  const base = category === "day-boarding-school"
    ? withTrailingSlash(`${path}/day-boarding-schools`)
    : withCategorySegment(path, category);
  const qs = query.toString();
  return qs ? `${base}${base.includes("?") ? "&" : "?"}${qs}` : base;
}

function requestedListingPath(segments: string[]): string {
  return withTrailingSlash(`/${segments.join("/")}`);
}

function pathFilterValues(segments: string[]): Record<string, string> {
  const values: Record<string, string> = {};
  const markerIndex = segments.lastIndexOf("filter");
  if (segments[markerIndex] !== "filter") return values;
  for (let index = markerIndex + 1; index + 1 < segments.length; index += 2) {
    const key = segments[index]!.replace(/-/g, "_");
    values[key] = segments[index + 1]!;
  }
  return values;
}

function readableFilterValue(value: string) {
  return value.replace(/-/g, " ");
}

function placePath(place: Place) {
  return [place.country.slug, place.state?.slug, place.city?.slug, place.location?.slug].filter(Boolean).map((slug) => toSeoSlug(slug!)).join("/");
}

function isDayBoardingSegment(segment?: string): boolean {
  return ["day-boarding-school", "day-boarding-schools"].includes(
    segment?.toLowerCase().replace(/_/g, "-") ?? "",
  );
}

function placeListingPath(place: Place, category?: PlaceListingCategory | null): string {
  const path = `/${placePath(place)}`;
  if (category === "day-boarding-school") {
    return withTrailingSlash(`${path}/day-boarding-schools`);
  }
  return withCategorySegment(path, category);
}

function placeLabel(place: Place) {
  return place.location?.location_name ?? place.city?.city_name ?? place.state?.state_name ?? place.country.country_name;
}

function relatedSearchesFor(
  place: Place,
  options: { currentCategory?: PlaceListingCategory | null; includeBase?: boolean },
) {
  if (options.currentCategory) return [];
  const label = placeLabel(place);
  const base = `/${placePath(place)}`;
  const candidates: { label: string; href: string }[] = [];
  if (options.includeBase ?? true) candidates.push({ label: `Schools in ${label}`, href: base });
  const categories: { category: HomeSchoolCategory; label: string }[] = [
    { category: "day-school", label: "Day Schools" },
    { category: "residential-school", label: "Boarding Schools" },
  ];
  for (const option of categories) {
    candidates.push({
      label: `${option.label} in ${label}`,
      href: withCategorySegment(`/${placePath(place)}`, option.category),
    });
  }
  const seen = new Set<string>();
  return candidates.filter((item) => (seen.has(item.href) ? false : (seen.add(item.href), true)));
}

/** Accept section-first canonical paths and trailing-section legacy URLs. */
const PROFILE_SECTION_IDS = new Set([
  "overview", "about", "fees", "admissions", "facilities", "infrastructure",
  "media", "gallery", "reviews", "location", "faq", "boards", "academics",
  "specializations", "faculty", "exams", "accreditation", "placements",
  "hostel", "meals", "sports", "safety", "transport", "similar",
]);

function isProfileSectionId(value?: string): value is string {
  return Boolean(value && PROFILE_SECTION_IDS.has(value.toLowerCase()));
}

function canonicalProfileSection(value: string): string {
  if (value === "about") return "overview";
  if (value === "gallery") return "media";
  return value;
}

function splitSchoolSection(segments: string[]): { schoolSegments: string[]; section?: string } {
  const canonicalSection = segments[1]?.toLowerCase();
  if (isProfileSectionId(canonicalSection)) {
    return {
      schoolSegments: [segments[0]!, ...segments.slice(2)],
      section: canonicalProfileSection(canonicalSection),
    };
  }

  const candidate = segments[segments.length - 1]?.toLowerCase();
  if (isProfileSectionId(candidate)) {
    return {
      schoolSegments: segments.slice(0, -1),
      section: canonicalProfileSection(candidate),
    };
  }
  return { schoolSegments: segments };
}

/**
 * School profiles use [school-slug, localitySlug?, citySlug, stateSlug, countrySlug],
 * or legacy [countrySlug, stateSlug, citySlug, schoolSlug].
 * Six-segment paths with a type suffix are accepted only to redirect old URLs.
 */
function isLegacySchoolPathWithTypeSuffix(segments: string[]): boolean {
  const last = segments[segments.length - 1]?.toLowerCase().replace(/_/g, "-");
  return (
    segments.length === 6 &&
    ["boarding-school", "boarding-schools", "day-school", "day-schools"].includes(last ?? "")
  );
}

async function loadSchoolProfileForRequest(
  rawSegments: string[],
  schoolSegments: string[],
  schoolSection: string | undefined,
  enquiryRoute: boolean,
  selectedBoardId?: string,
): Promise<SchoolDetail | null> {
  const slug = schoolSlugFromProfileSegments(schoolSegments);
  if (!slug) return null;
  try {
    const school = await schools.bySlug(slug);
    if (!schoolSlugMatchesProfilePath(school, schoolSegments)) {
      redirect(schoolProfilePath(school));
    }
    if (!schoolGeographyMatchesProfilePath(school, schoolSegments)) {
      redirect(schoolProfilePath(school));
    }
    const expectedPath = schoolRoutePath(school, schoolSection, enquiryRoute);
    if (selectedBoardId) {
      redirect(expectedPath);
    }
    if (requestedSchoolPath(rawSegments) !== expectedPath) {
      redirect(expectedPath);
    }
    return school;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

/**
 * Request path normalised with a trailing slash. `params.segments` never carries a
 * trailing empty segment, so it must be slashed before comparing against a canonical
 * path — otherwise every school request would redirect onto itself.
 */
function renderInstitutionProfile(
  school: SchoolDetail,
  options: { initialSection?: string; initialEnquiryOpen?: boolean; selectedBoardId?: string } = {},
) {
  if (
    school.institution_category === "BOARDING_SCHOOL"
    || school.institution_category === "MANAGEMENT_COLLEGE"
    || school.institution_category === "ENGINEERING_COLLEGE"
  ) {
    return (
      <>
        <PageCategory category={contactCategoryForSchool(school)} />
        <CategoryInstitutionProfile
          key={school.school_id}
          school={school}
          initialSection={options.initialSection}
          initialEnquiryOpen={Boolean(options.initialEnquiryOpen)}
        />
      </>
    );
  }
  return (
    <>
      <PageCategory category={contactCategoryForSchool(school)} />
      <SchoolProfile
        key={school.school_id}
        school={school}
        initialSection={isSchoolSectionId(options.initialSection) ? options.initialSection : "overview"}
        initialEnquiryOpen={Boolean(options.initialEnquiryOpen)}
        selectedBoardId={options.selectedBoardId}
      />
    </>
  );
}

function requestedSchoolPath(segments: string[]): string {
  return withTrailingSlash(`/${segments.join("/")}`);
}

function schoolPageMetadata(school: SchoolDetail, section?: string): Metadata {
  const city = school.city_detail.city_name;
  const state = school.state_detail.state_name;
  const boards = school.boards_detail.map((board) => board.board_name);
  const types = school.school_types_detail.map((type) =>
    schoolTypeLabel(type.type_code, type.slug, type.type_name),
  );
  const schoolSummary = school.tagline || school.about?.replace(/\s+/g, " ").trim();
  const schoolTypeText = types.length ? types.join(" and ").toLowerCase() : "school";
  const description = (
    schoolSummary
      ? `${school.school_name} is a ${schoolTypeText} in ${city}, ${state}. ${schoolSummary}`
      : `Explore ${school.school_name}, a ${schoolTypeText} in ${city}, ${state}${boards.length ? `, following ${boards.join(" and ")}` : ""}. View fees, facilities and admissions information.`
  );
  const sectionCopy = schoolSectionSeo({
    schoolName: school.school_name,
    city,
    section: isSchoolSectionId(section) ? section : "overview",
    overviewDescription: description,
  });
  const sectionLabel = section?.replace(/-/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
  const customTitle = school.seo_title?.trim();
  const customDescription = school.seo_description?.trim();
  return pageMetadata({
    title: section
      ? `${school.school_name} ${sectionLabel} | ${city} | AdmissionTeam`
      : (customTitle || sectionCopy.title),
    description: section
      ? sectionCopy.description
      : (customDescription || sectionCopy.description),
    path: schoolSectionPath(schoolProfilePath(school), section),
    image: publicSchoolImageUrl(school.school_image_url),
    keywords: [
      ...(school.seo_keywords ?? []),
      ...sectionCopy.keywords,
      ...boards.map((board) => `${board} schools in ${city}`),
      ...types.map((type) => `${type} in ${city}`),
    ],
  });
}

function unavailableMetadata(title: string): Metadata {
  return { title, robots: { index: false, follow: true } };
}

function collegeCategoryFromSegment(
  segment?: string,
): "ENGINEERING" | "MANAGEMENT" | "BOTH" | null {
  if (segment === "engineering-colleges") return "ENGINEERING";
  if (segment === "management-colleges") return "MANAGEMENT";
  if (segment === "colleges") return "BOTH";
  return null;
}

const COLLEGE_PROFILE_SECTIONS = new Set([
  "overview", "courses", "fees", "admissions", "placements", "facilities",
  "gallery", "similar-colleges", "faq", "reviews",
]);

type CollegeProfileRoute = {
  slug: string;
  section?: string;
  enquiry: boolean;
};

function parseCollegeProfileRoute(rawSegments: string[]): CollegeProfileRoute | null {
  let segments = rawSegments;
  const enquiry = segments[segments.length - 1]?.toLowerCase() === "enquiry";
  if (enquiry) segments = segments.slice(0, -1);
  const candidateSection = segments[segments.length - 1]?.toLowerCase();
  const section = candidateSection && COLLEGE_PROFILE_SECTIONS.has(candidateSection)
    ? candidateSection
    : undefined;
  if (section) segments = segments.slice(0, -1);

  if (segments.length === 5 && segments[3] === "college") {
    return { slug: segments[4]!, section, enquiry };
  }
  if (segments.length === 4 && segments[2] === "college") {
    return { slug: segments[3]!, section, enquiry };
  }
  if (segments.length === 2 && collegeCategoryFromSegment(segments[0])) {
    return { slug: segments[1]!, section, enquiry };
  }
  return null;
}

type CollegeDirectoryRoute = {
  category: "ENGINEERING" | "MANAGEMENT";
  countrySlug?: string;
  stateSlug?: string;
  citySlug?: string;
  filterSegments: string[];
};

function parseCollegeDirectoryRoute(segments: string[]): CollegeDirectoryRoute | null {
  const categoryAt = (index: number) => {
    if (segments[index] === "engineering") return "ENGINEERING";
    if (segments[index] === "management") return "MANAGEMENT";
    return null;
  };
  if (segments[0] === "colleges") {
    const category = categoryAt(1);
    return category
      ? { category, filterSegments: segments.slice(2) }
      : null;
  }
  if (segments[1] === "colleges") {
    const category = categoryAt(2);
    return category
      ? { category, stateSlug: segments[0], filterSegments: segments.slice(3) }
      : null;
  }
  if (segments[3] === "colleges") {
    const category = categoryAt(4);
    return category
      ? {
          category,
          countrySlug: segments[0],
          stateSlug: segments[1],
          citySlug: segments[2],
          filterSegments: segments.slice(5),
        }
      : null;
  }
  if (segments[2] === "colleges") {
    const category = categoryAt(3);
    return category
      ? {
          category,
          stateSlug: segments[0],
          citySlug: segments[1],
          filterSegments: segments.slice(4),
        }
      : null;
  }
  return null;
}

async function collegeDirectoryRouteForSegments(
  segments: string[],
): Promise<CollegeDirectoryRoute | null> {
  const route = parseCollegeDirectoryRoute(segments);
  if (
    route &&
    segments[2] === "colleges" &&
    route.citySlug
  ) {
    const country = await findCountryBySlug(segments[0]!);
    if (country) {
      return {
        category: route.category,
        countrySlug: country.slug,
        stateSlug: segments[1],
        filterSegments: route.filterSegments,
      };
    }
  }
  return route;
}

async function generateFallbackMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const segments = params.segments ?? [];
  const enquiryRoute = segments[segments.length - 1]?.toLowerCase() === "enquiry";
  const collegeProfileRoute = parseCollegeProfileRoute(segments);
  const isPotentialCountryStateSchoolListing =
    segments.length === 3 &&
    segments[2] === "schools";
  const listingCountry = isPotentialCountryStateSchoolListing
    ? await findCountryBySlug(segments[0]!)
    : undefined;
  if (listingCountry) {
    try {
      const place = await resolvePlace([listingCountry.slug, segments[1]!]);
      if (!place.state) notFound();
      return pageMetadata({
        title: `Schools in ${place.state.state_name}, ${place.country.country_name} | AdmissionTeam`,
        description: `Explore popular boarding schools in ${place.state.state_name}, compare education boards, and browse published school profiles.`,
        path: schoolStateDirectoryPath(place.state.slug || place.state.state_name, place.country.slug),
        keywords: ["schools", place.state.state_name, "boarding schools"],
      });
    } catch {
      return unavailableMetadata("School directory | AdmissionTeam");
    }
  }
  const isCountrySchoolCityListing =
    segments.length === 4 &&
    segments[3] === "schools";
  const isCountryCollegeCityListing =
    segments.length === 4 &&
    segments[3] === "colleges";
  const isLegacySchoolCityListing =
    segments.length === 3 &&
    segments[2] === "schools" &&
    !listingCountry;
  if (
    isCountrySchoolCityListing ||
    isCountryCollegeCityListing ||
    isLegacySchoolCityListing ||
    (segments.length === 3 && segments[2] === "colleges")
  ) {
    try {
      let state: StateListItem | undefined;
      let city: CityListItem | undefined;
      let countrySlug = "";
      if (isCountrySchoolCityListing || isCountryCollegeCityListing) {
        const place = await resolvePlace([segments[0]!, segments[1]!, segments[2]!]);
        state = place.state;
        city = place.city;
        countrySlug = place.country.slug;
      } else {
        const legacyPlace = await resolveStateCity(segments[0]!, segments[1]!);
        state = legacyPlace.state;
        city = legacyPlace.city;
        countrySlug = toSeoSlug(state.country_name);
      }
      if (!state || !city) notFound();
      if (isCountrySchoolCityListing || isLegacySchoolCityListing) {
        return pageMetadata({
          title: `Schools in ${city.city_name}, ${state.state_name} | AdmissionTeam`,
          description: `Explore published schools in ${city.city_name}, ${state.state_name}. Compare profiles, facilities, and admissions information.`,
          path: schoolCityDirectoryPath(state.slug || state.state_name, city.slug || city.city_name, countrySlug),
          keywords: ["schools", city.city_name, state.state_name],
        });
      }
      return pageMetadata({
        title: `Colleges in ${city.city_name}, ${state.state_name} | AdmissionTeam`,
        description: `Explore engineering and management colleges in ${city.city_name}, ${state.state_name}.`,
        path: collegeCityPath(state.slug || state.state_name, city.slug || city.city_name, countrySlug),
        keywords: ["colleges", city.city_name, state.state_name],
      });
    } catch {
      return unavailableMetadata("Institution directory | AdmissionTeam");
    }
  }
  if (collegeProfileRoute) {
    try {
      const college = await colleges.bySlug(collegeProfileRoute.slug);
      const profilePath = collegeProfilePath(college);
      const canonicalPath = collegeProfileRoute.enquiry
        ? `${profilePath}enquiry/`
        : collegeSectionPath(profilePath, collegeProfileRoute.section);
      return pageMetadata({
        title: collegeProfileRoute.section
          ? `${college.college_name} ${collegeProfileRoute.section.replace(/-/g, " ")} | AdmissionTeam`
          : `${college.college_name} | AdmissionTeam`,
        description: college.about || `Explore programs and details for ${college.college_name}.`,
        path: canonicalPath,
        image: college.cover_image_url || undefined,
        keywords: college.categories,
      });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error;
      return unavailableMetadata("College profile | AdmissionTeam");
    }
  }
  const collegeDirectoryRoute = await collegeDirectoryRouteForSegments(segments);
  if (collegeDirectoryRoute) {
    const filterValues = pathFilterValues([
      "colleges",
      collegeDirectoryRoute.category.toLowerCase(),
      ...collegeDirectoryRoute.filterSegments,
    ]);
    const stateSlug = collegeDirectoryRoute.stateSlug || filterValues.state || filterValues.state_slug;
    const citySlug = collegeDirectoryRoute.citySlug || filterValues.city || filterValues.city_slug;
    const filters = { ...filterValues };
    if (collegeDirectoryRoute.countrySlug) filters.country = collegeDirectoryRoute.countrySlug;
    if (stateSlug) filters.state = stateSlug;
    if (citySlug) filters.city = citySlug;
    const categoryLabel = collegeDirectoryRoute.category === "ENGINEERING" ? "Engineering" : "Management";
    const locationLabel = citySlug
      ? ` in ${readableFilterValue(citySlug)}${stateSlug ? `, ${readableFilterValue(stateSlug)}` : ""}`
      : stateSlug
        ? ` in ${readableFilterValue(stateSlug)}`
        : " in India";
    return pageMetadata({
      title: `${categoryLabel} Colleges${locationLabel} | AdmissionTeam`,
      description: `Explore ${categoryLabel.toLowerCase()} colleges${locationLabel}, compare published details, courses, and admissions.`,
      path: collegeDirectoryPath(collegeDirectoryRoute.category, filters),
      keywords: [`${categoryLabel.toLowerCase()} colleges`, ...(citySlug ? [citySlug] : []), ...(stateSlug ? [stateSlug] : [])],
    });
  }
  if (segments[0] === "colleges" && segments[1] === "city" && segments.length === 4) {
    const citySlug = segments[3] ?? "";
    return pageMetadata({
      title: `Colleges in ${citySlug.replace(/-/g, " ")} | AdmissionTeam`,
      description: "Explore engineering and management colleges in this city.",
      path: collegeCityPath(segments[2] ?? "", citySlug),
      keywords: ["colleges by city", citySlug],
    });
  }
  if (segments[0] === "schools" && segments[1] === "filter") {
    return pageMetadata({
      title: "Schools in India | AdmissionTeam",
      description: "Explore boarding schools by location, board, school type, and fees.",
      path: `/${segments.join("/")}/`,
      keywords: ["school directory", "boarding schools", "schools in India"],
    });
  }
  if (segments[segments.length - 1]?.toLowerCase() === "sitemap.xml") {
    return { title: "Sitemap | AdmissionTeam", robots: { index: false, follow: true } };
  }
  if (segments[0] === "schools" && segments[1] === "search" && segments.length === 3) {
    return {
      title: `School search: ${segments[2]?.replace(/-/g, " ")} | AdmissionTeam`,
      description: "Search schools by name, location, board, and other details.",
      robots: { index: false, follow: true },
      alternates: { canonical: `/schools/search/${toSeoSlug(segments[2] ?? "")}/` },
    };
  }
  if (segments.length > 1) {
    const requestedBoards = segments[0]!.split(",").filter(Boolean);
    const matchedBoards = await Promise.all(requestedBoards.map(findActiveBoard));
    const category = homeSchoolCategoryFromValue(segments[segments.length - 1]);
    if (requestedBoards.length && matchedBoards.every(Boolean) && (category || segments.length === 2)) {
      const boards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
      const categoryLabel = category === "day-school"
        ? "Day schools"
        : category
          ? "Boarding schools"
          : "Schools";
      const boardNames = boards.map((board) => board.board_name).join(", ");
      return pageMetadata({
        title: `${boardNames} ${categoryLabel} | AdmissionTeam`,
        description: `Explore ${boardNames} ${categoryLabel.toLowerCase()} and compare school details.`,
        path: `/${segments.join("/")}`,
        keywords: boards.map((board) => `${board.board_name} schools`),
      });
    }
  }
  const boardMetaCategory = homeSchoolCategoryFromValue(segments[2]?.toLowerCase());
  if (segments[0] === "board" && (segments.length === 2 || (segments.length === 3 && Boolean(boardMetaCategory)))) {
    try {
      const board = await findActiveBoard(segments[1]);
      if (board) {
        const homeCategory = boardMetaCategory ?? homeSchoolCategoryFromValue(searchParams?.home_category);
        const categoryLabel = homeCategory === "day-school"
          ? "Day School"
          : homeCategory === "residential-school"
            ? "Boarding School"
            : undefined;
        const copy = listingCopy({ boardName: board.board_name, categoryLabel, place: "India" });
        return pageMetadata({
          title: copy.title,
          description: copy.description,
          path: boardListingPath(board.slug, homeCategory),
          keywords: [board.board_name, `${board.board_name} schools in India`],
        });
      }
    } catch {
      return unavailableMetadata("School directory | AdmissionTeam");
    }
    return unavailableMetadata("Education board not found | AdmissionTeam");
  }
  const oldBoardSegment = segments.length === 1 ? segments[0] : undefined;
  const oldBoardSlug = oldBoardSegment
    ? legacyBoardSlug(oldBoardSegment) ?? oldBoardSegment
    : undefined;
  if (oldBoardSlug !== undefined) {
    try {
      const board = await findActiveBoard(oldBoardSlug);
      if (board) {
        const homeCategory = homeSchoolCategoryFromValue(searchParams?.home_category);
        const categoryLabel = homeCategory === "day-school"
          ? "Day School"
          : homeCategory
            ? "Boarding School"
            : undefined;
        const copy = listingCopy({ boardName: board.board_name, categoryLabel, place: "India" });
        return pageMetadata({
          title: copy.title,
          description: copy.description,
          path: `/${board.slug}`,
          keywords: [board.board_name, `${board.board_name} schools in India`],
        });
      }
    } catch {
      return unavailableMetadata("School directory | AdmissionTeam");
    }
    if (legacyBoardSlug(oldBoardSegment)) {
      return unavailableMetadata("Education board not found | AdmissionTeam");
    }
  }
  if (segments[0] === "schools" && segments.length === 1) {
    return pageMetadata({
      title: "School directory | AdmissionTeam",
      description: "Explore and compare schools by location, education board, school type, and annual fees.",
      path: "/schools",
      keywords: ["school directory", "schools in India", "boarding schools", "day schools"],
    });
  }
  // Typed directory listing: /schools/{day-schools|boarding-schools}/.
  if (segments[0] === "schools" && segments.length === 2) {
    const directoryCategory = homeSchoolCategoryFromValue(segments[1]?.toLowerCase());
    if (directoryCategory) {
      const label = directoryCategory === "day-school" ? "Day School" : "Boarding School";
      const copy = listingCopy({ categoryLabel: label, place: "India" });
      return pageMetadata({
        title: copy.title,
        description: copy.description,
        path: schoolDirectoryPath(directoryCategory),
        keywords: [copy.heading, label, "schools in India"],
      });
    }
  }
  const metadataRegion =
    segments[0]?.toLowerCase() === "india"
      ? indiaRegionBySlug(segments[1]?.toLowerCase())
      : undefined;
  const metadataRegionBoardRoute =
    metadataRegion &&
    segments[2]?.toLowerCase() === "board" &&
    (segments.length === 4 || segments.length === 5);
  if (
    metadataRegion &&
    (segments.length === 2 ||
      segments.length === 3 ||
      metadataRegionBoardRoute)
  ) {
    const boardSlugs = metadataRegionBoardRoute
      ? (segments[3] ?? "").split(",").filter(Boolean)
      : [];
    const matchedBoards = await Promise.all(boardSlugs.map(findActiveBoard));
    if (matchedBoards.some((board) => !board)) {
      return unavailableMetadata("School discovery | AdmissionTeam");
    }
    const boards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
    const categoryIndex = metadataRegionBoardRoute ? 4 : 2;
    const category = segments.length > categoryIndex
      ? homeSchoolCategoryFromValue(segments[categoryIndex]?.toLowerCase())
      : null;
    if (segments.length > categoryIndex && !category) {
      return unavailableMetadata("School discovery | AdmissionTeam");
    }
    const label = category === "day-school"
      ? "Day School"
      : category
        ? "Boarding School"
        : undefined;
    const boardName = boards.map((board) => board.board_name).join(", ");
    const copy = listingCopy({
      boardName: boardName || undefined,
      categoryLabel: label,
      place: metadataRegion.label,
    });
    const regionSubject = [
      boardName,
      label === "Day School" ? "day schools" : label === "Boarding School" ? "boarding schools" : "schools",
    ].filter(Boolean).join(" ");
    return pageMetadata({
      title: copy.title,
      description: `Browse ${regionSubject} across ${metadataRegion.label}. Compare fees, education boards, facilities, and admission information on AdmissionTeam.`,
      path: boards.length
        ? indiaRegionBoardListingPath(metadataRegion.id, boards.map((board) => board.slug), category)
        : indiaRegionListingPath(metadataRegion.id, category),
      keywords: [copy.heading, metadataRegion.label, ...boards.map((board) => board.board_name), "schools in India"],
    });
  }
  const schoolRouteSegments = enquiryRoute ? segments.slice(0, -1) : segments;
  const { schoolSegments, section: schoolSection } = splitSchoolSection(schoolRouteSegments);
  const profileSlug = schoolSlugFromProfileSegments(schoolSegments);
  if (profileSlug) {
    try {
      return schoolPageMetadata(await schools.bySlug(profileSlug), schoolSection);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) {
        return unavailableMetadata("School profile | AdmissionTeam");
      }
    }
  }
  if (schoolSegments.length === 4 && ["boarding", "dayschool", "fullboarding"].includes(schoolSegments[2] ?? "")) {
    try {
      return schoolPageMetadata(await schools.bySlug(schoolSegments[3]!), schoolSection);
    } catch {
      return unavailableMetadata("School profile | AdmissionTeam");
    }
  }
  const isDayBoardingListing = isDayBoardingSegment(segments[segments.length - 1]);
  const category = homeSchoolCategoryFromValue(segments[segments.length - 1]?.toLowerCase());
  if (category || isDayBoardingListing) {
    const placeSlugs = segments.slice(0, -1);
    try {
      const place = await resolvePlace(placeSlugs);
      const location = [place.location?.location_name, place.city?.city_name, place.state?.state_name, place.country.country_name].filter(Boolean).join(", ");
      const listingCategory: PlaceListingCategory = isDayBoardingListing
        ? "day-boarding-school"
        : category!;
      if (isDayBoardingListing) await resolveTypes("day-boarding-school");
      const label = listingCategory === "day-school"
        ? "Day School"
        : listingCategory === "day-boarding-school"
          ? "Day Boarding School"
          : "Boarding School";
      const copy = listingCopy({ categoryLabel: label, place: location });
      return pageMetadata({
        title: copy.title,
        description: copy.description,
        path: placeListingPath(place, listingCategory),
        keywords: [copy.heading, location, label],
      });
    } catch {
      return unavailableMetadata("School discovery | AdmissionTeam");
    }
  }
  const isHomePrefix = segments[0] === "home";
  const isLegacyTypePrefix = ["day-school", "residential-school"].includes(segments[0] ?? "");
  const slugs = isHomePrefix ? segments.slice(1) : isLegacyTypePrefix ? segments.slice(1, 5) : segments.slice(0, 4);
  if (!slugs.length) return { title: "AdmissionTeam" };
  try {
    const place = await resolvePlace(slugs);
    const location = [place.location?.location_name, place.city?.city_name, place.state?.state_name, place.country.country_name].filter(Boolean).join(", ");
    const base = `${isHomePrefix && slugs.length === 1 ? "/home/" : "/"}${placePath(place)}`;
    const category = isLegacyTypePrefix
      ? homeSchoolCategoryFromValue(segments[0])
      : legacyTypeCategory(searchParams?.type);
    if (!category) {
      const copy = listingCopy({ place: location });
      return pageMetadata({
        title: copy.title,
        description: copy.description,
        path: base,
        keywords: [copy.heading, location],
      });
    }
    const label = category === "day-school" ? "Day School" : "Boarding School";
    const copy = listingCopy({ categoryLabel: label, place: location });
    return pageMetadata({
      title: copy.title,
      description: copy.description,
      path: base,
      keywords: [copy.heading, location, label],
    });
  } catch {
    return unavailableMetadata("School discovery | AdmissionTeam");
  }
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  const segments = props.params.segments ?? [];
  const path = segments.length ? `/${segments.join("/")}` : "/";
  const fallback = await generateFallbackMetadata(props);
  return cmsMetadata(path, fallback);
}

export default async function LocationRoute({ params, searchParams }: Props) {
  const segments = params.segments ?? [];
  const requestedPath = `/${segments.join("/")}`;
  const redirectTarget = await getPublicRedirect(requestedPath);
  if (redirectTarget && redirectTarget !== requestedPath && redirectTarget !== `${requestedPath}/`) {
    redirect(redirectTarget);
  }
  const seoLanding = await getPublicCmsSeo(requestedPath);
  if (seoLanding?.listing_type === "BOARDING_SCHOOL") {
    const title = seoLanding.title || "Boarding schools in India";
    return (
      <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published schools…</p></main>}>
        <CategoryListing
          category="BOARDING_SCHOOL"
          title={title}
          intro={seoLanding.description || `Explore ${title.toLowerCase()} and compare verified school profiles.`}
          emptyLabel={`No schools match ${title.toLowerCase()}.`}
          image="/branding/category-boarding.jpg"
          filters={{ gender: true, board: true, classes: true, boarding: true, fees: true }}
          presetFilters={{
            countryId: seoLanding.country || "",
            stateId: seoLanding.state || "",
            cityId: seoLanding.city || "",
            locationId: seoLanding.location || "",
            boardId: seoLanding.board || "",
            gender: seoLanding.gender || "",
            academicYearCode: seoLanding.academic_year_code || "",
            minFee: seoLanding.min_fee == null ? "" : String(seoLanding.min_fee),
            maxFee: seoLanding.max_fee == null ? "" : String(seoLanding.max_fee),
            query: seoLanding.institution_name || "",
            ordering: seoLanding.listing_ordering || "school_name",
          }}
          preservePath
        />
      </Suspense>
    );
  }
  if (
    seoLanding?.listing_type === "DAY_SCHOOL"
    || seoLanding?.listing_type === "DAY_BOARDING_SCHOOL"
  ) {
    const isDayBoarding = seoLanding.listing_type === "DAY_BOARDING_SCHOOL";
    const dayBoardingTypes = isDayBoarding
      ? await resolveTypes("day-boarding-school")
      : [];
    const title = seoLanding.title || (
      isDayBoarding ? "Day boarding schools in India" : "Day schools in India"
    );
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: title, url: requestedPath },
    ];
    return (
      <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published schools…</p></main>}>
        <SchoolDiscovery
          initialFilter={{
            homeCategory: isDayBoarding ? "residential-school" : "day-school",
            ...(isDayBoarding
              ? { schoolTypes: dayBoardingTypes.map((type) => type.school_type_id) }
              : {}),
            ...(seoLanding.board ? { boardIds: [seoLanding.board] } : {}),
            ...(seoLanding.country ? { country: seoLanding.country } : {}),
            ...(seoLanding.state ? { state: seoLanding.state } : {}),
            ...(seoLanding.city ? { city: seoLanding.city } : {}),
            ...(seoLanding.location ? { location: seoLanding.location } : {}),
            ...(seoLanding.gender ? { gender: seoLanding.gender } : {}),
            ...(seoLanding.institution_name ? { search: seoLanding.institution_name } : {}),
            ...(seoLanding.min_fee != null ? { minFee: String(seoLanding.min_fee) } : {}),
            ...(seoLanding.max_fee != null ? { maxFee: String(seoLanding.max_fee) } : {}),
            ...(seoLanding.academic_year_code
              ? { academicYearCode: seoLanding.academic_year_code }
              : {}),
            ...(seoLanding.listing_ordering
              ? { ordering: seoLanding.listing_ordering }
              : {}),
          }}
          breadcrumbs={breadcrumbs}
        />
      </Suspense>
    );
  }
  if (
    seoLanding?.listing_type === "ENGINEERING_COLLEGE"
    || seoLanding?.listing_type === "MANAGEMENT_COLLEGE"
  ) {
    const category = seoLanding.listing_type === "ENGINEERING_COLLEGE"
      ? "ENGINEERING"
      : "MANAGEMENT";
    const title = seoLanding.title || `${category === "ENGINEERING" ? "Engineering" : "Management"} colleges in India`;
    return (
      <CollegeDirectory
        category={category}
        title={title}
        intro={seoLanding.description || `Explore ${title.toLowerCase()} and compare verified college profiles.`}
        emptyLabel={`No colleges match ${title.toLowerCase()}.`}
        image={category === "ENGINEERING" ? "/branding/category-engineering.jpg" : "/branding/category-management.jpg"}
        initialFilters={{
          country: seoLanding.country || "",
          state: seoLanding.state || "",
          city: seoLanding.city || "",
          location: seoLanding.location_name || "",
          gender: seoLanding.gender || "",
          affiliation: seoLanding.affiliation || "",
          course: seoLanding.course || "",
          search: seoLanding.institution_name || "",
          min_fee: seoLanding.min_fee == null ? "" : String(seoLanding.min_fee),
          max_fee: seoLanding.max_fee == null ? "" : String(seoLanding.max_fee),
          academic_year: seoLanding.academic_year_code || "",
          specialization: seoLanding.specialization || "",
          ...(seoLanding.listing_ordering === "-average_rating"
            || seoLanding.listing_ordering === "-review_count"
            || seoLanding.listing_ordering === "-is_featured"
            ? { ordering: seoLanding.listing_ordering }
            : {}),
        }}
        preservePath
      />
    );
  }
  const enquiryRoute = segments[segments.length - 1]?.toLowerCase() === "enquiry";
  if (segments[segments.length - 1]?.toLowerCase() === "sitemap.xml") {
    redirect("/sitemap.xml");
  }
  const isPotentialCountryStateSchoolListing =
    segments.length === 3 &&
    segments[2] === "schools";
  const listingCountry = isPotentialCountryStateSchoolListing
    ? await findCountryBySlug(segments[0]!)
    : undefined;
  if (listingCountry) {
    const place = await resolvePlace([listingCountry.slug, segments[1]!]);
    if (!place.state) notFound();
    const stateSlug = place.state.slug || toSeoSlug(place.state.state_name);
    const canonicalPath = schoolStateDirectoryPath(stateSlug, place.country.slug);
    if (withTrailingSlash(`/${segments.join("/")}`) !== canonicalPath) {
      redirect(listingRedirectTarget(canonicalPath, null, searchParams));
    }
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: place.country.country_name, url: `/${toSeoSlug(place.country.slug)}/` },
      { name: `Schools in ${place.state.state_name}`, url: canonicalPath },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <StateSchoolHighlights
          stateId={place.state.state_id}
          stateName={place.state.state_name}
          stateSlug={stateSlug}
        />
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published schools…</p></main>}>
          <PlaceDirectory
            title={`Schools in ${place.state.state_name}`}
            intro={`Explore published boarding schools in ${place.state.state_name}. Compare schools by board, facilities, and admissions information.`}
            stateId={place.state.state_id}
          />
        </Suspense>
      </>
    );
  }
  const isCountrySchoolCityListing =
    segments.length === 4 &&
    segments[3] === "schools";
  const isCountryCollegeCityListing =
    segments.length === 4 &&
    segments[3] === "colleges";
  const isLegacySchoolCityListing =
    segments.length === 3 &&
    segments[2] === "schools" &&
    !listingCountry;
  if (
    isCountrySchoolCityListing ||
    isCountryCollegeCityListing ||
    isLegacySchoolCityListing ||
    (segments.length === 3 && segments[2] === "colleges")
  ) {
    let state: StateListItem;
    let city: CityListItem;
    let countrySlug: string;
    if (isCountrySchoolCityListing || isCountryCollegeCityListing) {
      const place = await resolvePlace([segments[0]!, segments[1]!, segments[2]!]);
      if (!place.state || !place.city) notFound();
      state = place.state;
      city = place.city;
      countrySlug = place.country.slug;
    } else {
      const place = await resolveStateCity(segments[0]!, segments[1]!);
      state = place.state;
      city = place.city;
      countrySlug = toSeoSlug(state.country_name);
    }
    const isSchoolCityListing = isCountrySchoolCityListing || isLegacySchoolCityListing;
    const canonicalPath = isSchoolCityListing
      ? schoolCityDirectoryPath(state.slug || state.state_name, city.slug || city.city_name, countrySlug)
      : collegeCityPath(state.slug || state.state_name, city.slug || city.city_name, countrySlug);
    if (withTrailingSlash(`/${segments.join("/")}`) !== canonicalPath) {
      redirect(canonicalPath);
    }
    if (isSchoolCityListing) {
      return (
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published schools…</p></main>}>
          <PlaceDirectory
            title={`Schools in ${city.city_name}, ${state.state_name}`}
            intro={`Explore published schools in ${city.city_name}, ${state.state_name}. Compare profiles, facilities, and admissions information.`}
            stateId={state.state_id}
            cityId={city.city_id}
          />
        </Suspense>
      );
    }
    return (
      <CollegeCityDirectory
        cityId={city.city_id}
        stateId={state.state_id}
        stateSlug={toSeoSlug(state.slug || state.state_name)}
        citySlug={toSeoSlug(city.slug || city.city_name)}
        countrySlug={countrySlug}
      />
    );
  }
  if (segments[0] === "colleges" && segments[1] === "city" && segments.length === 4) {
    const states = await fetchAllPages(await geography.states(), 500);
    const state = states.find(
      (item) => item.status && toSeoSlug(item.slug || item.state_name) === segments[2],
    );
    if (!state) notFound();
    const cities = await fetchAllPages(await geography.citiesOf(state.state_id), 500);
    const city = cities.find(
      (item) => item.status && toSeoSlug(item.slug || item.city_name) === segments[3],
    );
    if (!city) notFound();
    redirect(collegeCityPath(
      state.slug || state.state_name,
      city.slug || city.city_name,
      state.country_name,
    ));
  }
  const collegeDirectoryRoute = await collegeDirectoryRouteForSegments(segments);
  if (collegeDirectoryRoute) {
    const category = collegeDirectoryRoute.category;
    const filterSegments = collegeDirectoryRoute.filterSegments;
    const filterValues = pathFilterValues([
      "colleges",
      category.toLowerCase(),
      ...filterSegments,
    ]);
    const allowedFilters = new Set([
      "state", "state_slug", "city", "city_slug", "search", "course", "ownership",
      "affiliation", "accreditation", "entrance_exam", "min_fee", "max_fee",
      "ordering", "page", "page_size",
    ]);
    if (
      (filterSegments.length > 0 && filterSegments[0] !== "filter")
      || (filterSegments.length > 1 && (filterSegments.length - 1) % 2 !== 0)
      || Object.keys(filterValues).some((key) => !allowedFilters.has(key))
    ) notFound();

    const stateValue = collegeDirectoryRoute.stateSlug || filterValues.state || filterValues.state_slug;
    const cityValue = collegeDirectoryRoute.citySlug || filterValues.city || filterValues.city_slug;
    let selectedState: StateListItem | undefined;
    let selectedCity: CityListItem | undefined;
    let countryId: string | undefined;
    if (collegeDirectoryRoute.countrySlug) {
      const countrySlug = collegeDirectoryRoute.countrySlug;
      const countryRows = await fetchAllPages(await geography.countries(), 500);
      const country = countryRows.find((item) =>
        item.status && toSeoSlug(item.slug || item.country_name) === toSeoSlug(countrySlug),
      );
      if (!country) notFound();
      countryId = country.country_id;
    }
    if (stateValue) {
      const stateRows = await fetchAllPages(
        countryId ? await geography.statesOf(countryId) : await geography.states(),
        500,
      );
      selectedState = stateRows.find((item) =>
        item.status
        && (item.state_id === stateValue || toSeoSlug(item.slug || item.state_name) === stateValue),
      );
      if (!selectedState) notFound();
    }
    if (cityValue) {
      const cityRows = selectedState
        ? await fetchAllPages(await geography.citiesOf(selectedState.state_id), 500)
        : await fetchAllPages(await geography.cities(), 1000);
      selectedCity = cityRows.find((item) =>
        item.status
        && (item.city_id === cityValue || toSeoSlug(item.slug || item.city_name) === cityValue),
      );
      if (!selectedCity) notFound();
      if (selectedState && selectedCity.state_id !== selectedState.state_id) notFound();
      if (!selectedState) {
        const stateRows = await fetchAllPages(await geography.states(), 500);
        selectedState = stateRows.find((item) => item.state_id === selectedCity?.state_id);
      }
    }

    const canonicalFilters = { ...filterValues };
    delete canonicalFilters.state;
    delete canonicalFilters.state_slug;
    delete canonicalFilters.city;
    delete canonicalFilters.city_slug;
    const canonicalPath = collegeDirectoryPath(category, {
      ...canonicalFilters,
      ...(collegeDirectoryRoute.countrySlug
        ? { country: collegeDirectoryRoute.countrySlug }
        : selectedState
          ? { country: selectedState.country_name }
          : {}),
      ...(selectedState ? { state: selectedState.slug || selectedState.state_name } : {}),
      ...(selectedCity ? { city: selectedCity.slug || selectedCity.city_name } : {}),
    });
    if (requestedListingPath(segments) !== canonicalPath) redirect(canonicalPath);

    const readable = (key: string) => readableFilterValue(filterValues[key] ?? "");
    const courseSlug = filterValues.course;
    let course = courseSlug ? readable("course").toUpperCase() : "";
    if (courseSlug) {
      const facets = await colleges.directoryFacets(category);
      course = facets.courses.find((item) =>
        toSeoSlug(item.degree_type) === courseSlug
        || toSeoSlug(item.degree_type_display) === courseSlug,
      )?.degree_type ?? course;
    }
    const ownershipValue = readable("ownership");
    const ownership = OWNERSHIP_TYPES.find((item) =>
      toSeoSlug(item.label) === filterValues.ownership
      || toSeoSlug(item.value) === filterValues.ownership,
    )?.label ?? ownershipValue;
    const examCategory = category === "ENGINEERING" ? "ENGINEERING_COLLEGE" : "MANAGEMENT_COLLEGE";
    const entranceExam = entranceExamsForCategory(examCategory).find((item) =>
      toSeoSlug(item.label) === filterValues.entrance_exam
      || toSeoSlug(item.value) === filterValues.entrance_exam,
    )?.label ?? readable("entrance_exam");
    const accreditationOptions = ["AICTE", "UGC", "NAAC", "NBA", "NIRF", "University"];
    const accreditation = accreditationOptions.find((item) =>
      toSeoSlug(item) === filterValues.accreditation,
    ) ?? readable("accreditation");
    const orderingValue = filterValues.ordering ?? "";
    const ordering = orderingValue.startsWith("descending-")
      ? `-${orderingValue.slice("descending-".length).replace(/-/g, "_")}`
      : orderingValue.replace(/-/g, "_");
    const validOrdering = ["college_name", "-college_name", "established_year", "-established_year", "-created_at"] as const;
    const matchedOrdering = validOrdering.find((item) => item === ordering);
    if (ordering && !matchedOrdering) notFound();
    const page = Number(filterValues.page || 1);
    const pageSize = Number(filterValues.page_size || 12);
    if (!Number.isInteger(page) || page < 1 || ![12, 24, 48].includes(pageSize)) notFound();
    const initialFilters: Partial<DirectoryFilters> = {
      state: selectedState?.state_id ?? "",
      city: selectedCity?.city_id ?? "",
      search: readable("search"),
      course,
      ownership,
      affiliation: readable("affiliation"),
      accreditation,
      entrance_exam: entranceExam,
      min_fee: filterValues.min_fee ?? "",
      max_fee: filterValues.max_fee ?? "",
      ordering: matchedOrdering ?? "college_name",
      page,
      page_size: pageSize,
    };
    const label = category === "ENGINEERING" ? "Engineering" : "Management";
    const location = [selectedCity?.city_name, selectedState?.state_name].filter(Boolean).join(", ");
    const listingTitle = `${label} Colleges${location ? ` in ${location}` : ""}`;
    const listingScope = location ? `in ${location}` : "across India";
    return (
      <CollegeDirectory
        category={category}
        title={listingTitle}
        intro={`Explore ${label.toLowerCase()} colleges ${listingScope}, compare courses, understand published fees and find the right institution.`}
        emptyLabel={`No verified ${label.toLowerCase()} colleges are published ${listingScope}.`}
        image={category === "ENGINEERING" ? "/branding/category-engineering.jpg" : "/branding/category-management.jpg"}
        initialFilters={initialFilters}
      />
    );
  }
  if (segments[0] === "schools" && segments[1] === "filter") {
    const filterValues = pathFilterValues(segments);
    const allowedFilters = new Set([
      "state", "state_slug", "city", "city_slug", "board", "board_slug", "grade",
      "grade_slug", "school_type", "school_type_slug", "gender", "degree",
      "specialization", "exam", "accreditation", "min_fee", "max_fee", "q",
      "academic_year", "sort", "page",
    ]);
    if (
      (segments.length - 2) % 2 !== 0
      || Object.keys(filterValues).some((key) => !allowedFilters.has(key))
    ) notFound();

    const matchSlugOrId = (id: string, slug: string, candidateId: string, candidateSlug: string) =>
      candidateId === id || toSeoSlug(candidateSlug) === slug;
    let stateId = "";
    let cityId = "";
    const stateValue = filterValues.state || filterValues.state_slug || "";
    const cityValue = filterValues.city || filterValues.city_slug || "";
    if (stateValue) {
      const stateRows = await fetchAllPages(await geography.states(), 500);
      const state = stateRows.find((item) =>
        item.status && matchSlugOrId(stateValue, stateValue, item.state_id, item.slug || item.state_name),
      );
      if (!state) notFound();
      stateId = state.state_id;
    }
    if (cityValue) {
      const cityRows = stateId
        ? await fetchAllPages(await geography.citiesOf(stateId), 500)
        : await fetchAllPages(await geography.cities(), 1000);
      const city = cityRows.find((item) =>
        item.status && matchSlugOrId(cityValue, cityValue, item.city_id, item.slug || item.city_name),
      );
      if (!city) notFound();
      if (stateId && city.state_id !== stateId) notFound();
      cityId = city.city_id;
      stateId = city.state_id;
    }
    const boardValue = filterValues.board || filterValues.board_slug || "";
    const gradeValue = filterValues.grade || filterValues.grade_slug || "";
    const schoolTypeValue = filterValues.school_type || filterValues.school_type_slug || "";
    const [boardRows, gradeRows, schoolTypeRows] = await Promise.all([
      boardValue ? fetchAllPages(await schools.boards(), 500) : Promise.resolve([]),
      gradeValue ? fetchAllPages(await schools.grades(), 100) : Promise.resolve([]),
      schoolTypeValue ? fetchAllPages(await schools.types(), 100) : Promise.resolve([]),
    ]);
    const board = boardRows.find((item) =>
      item.status && (item.board_id === boardValue || toSeoSlug(item.slug || item.board_name) === boardValue),
    );
    const grade = gradeRows.find((item) =>
      item.status && (item.grade_id === gradeValue || toSeoSlug(item.grade_code || item.grade_name) === gradeValue),
    );
    const schoolType = schoolTypeRows.find((item) =>
      item.status && (item.school_type_id === schoolTypeValue || toSeoSlug(item.slug || item.type_name) === schoolTypeValue),
    );
    if ((boardValue && !board) || (gradeValue && !grade) || (schoolTypeValue && !schoolType)) notFound();
    const academicYearCode = filterValues.academic_year || "";
    let academicYearRows: AcademicYearListItem[] = [];
    if (academicYearCode) {
      academicYearRows = await fetchAllPages(await fees.academicYears(), 100);
      if (!academicYearRows.some((year) => year.status && year.code === academicYearCode)) notFound();
    }
    const sortValue = filterValues.sort ?? "";
    const ordering = sortValue.startsWith("descending-")
      ? `-${sortValue.slice("descending-".length).replace(/-/g, "_")}`
      : sortValue.replace(/-/g, "_");
    const validSorts = [
      "school_name", "-school_name", "annual_fee", "-annual_fee",
      "average_rating", "-average_rating", "established_year",
      "-established_year", "-created_at",
    ] as const;
    const matchedSort = validSorts.find((item) => item === ordering);
    const page = Number(filterValues.page || 1);
    if (!Number.isInteger(page) || page < 1 || (ordering && !matchedSort)) notFound();
    const genderValue = (filterValues.gender || "").toUpperCase();
    if (genderValue && !["COED", "BOYS", "GIRLS"].includes(genderValue)) notFound();
    const readable = (key: string) => readableFilterValue(filterValues[key] ?? "");
    return (
      <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
        <CategoryListing
          category="BOARDING_SCHOOL"
          title="Discover Boarding Schools"
          intro="Explore verified schools across India, compare education boards and facilities, and discover the right environment for your child's education."
          emptyLabel="No verified schools are published yet."
          image="/branding/category-boarding.jpg"
          filters={{ gender: true, board: true, classes: true, boarding: true, fees: true }}
          presetFilters={{
            stateId,
            cityId,
            gender: genderValue as "" | "COED" | "BOYS" | "GIRLS",
            boardId: board?.board_id ?? "",
            gradeId: grade?.grade_id ?? "",
            schoolTypeId: schoolType?.school_type_id ?? "",
            degreeType: readable("degree"),
            specialization: readable("specialization"),
            entranceExam: readable("exam"),
            accreditation: readable("accreditation").toUpperCase(),
            minFee: filterValues.min_fee ?? "",
            maxFee: filterValues.max_fee ?? "",
            academicYearCode,
            query: readable("q"),
            ordering: matchedSort ?? "school_name",
            page,
          }}
        />
      </Suspense>
    );
  }
  const collegeProfileRoute = parseCollegeProfileRoute(segments);
  if (collegeProfileRoute) {
    try {
      const college = await colleges.bySlug(collegeProfileRoute.slug);
      const profilePath = collegeProfilePath(college);
      const canonicalPath = collegeProfileRoute.enquiry
        ? `${profilePath}enquiry/`
        : collegeSectionPath(profilePath, collegeProfileRoute.section);
      if (requestedListingPath(segments) !== canonicalPath) redirect(canonicalPath);
      const category = college.categories.includes("ENGINEERING") ? "ENGINEERING" : "MANAGEMENT";
      return (
        <CollegeProfile
          college={college}
          categoryPath={collegeDirectoryPath(category, {
            country: college.country_slug || college.country_name,
            state: college.state_slug,
            city: college.city_slug,
          })}
          initialSection={collegeProfileRoute.section ?? "overview"}
          initialEnquiryOpen={collegeProfileRoute.enquiry}
        />
      );
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) notFound();
      throw error;
    }
  }
  const schoolRouteSegments = enquiryRoute ? segments.slice(0, -1) : segments;
  const { schoolSegments, section: schoolSection } = splitSchoolSection(schoolRouteSegments);
  if (segments.length > 1) {
    const requestedBoards = segments[0]!.split(",").filter(Boolean);
    const matchedBoards = await Promise.all(requestedBoards.map(findActiveBoard));
    const category = homeSchoolCategoryFromValue(segments[segments.length - 1]);
    const hasCategory = Boolean(category);
    if (
      requestedBoards.length &&
      matchedBoards.every(Boolean) &&
      (hasCategory || segments.length === 2)
    ) {
      const boards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
      const placeSegments = segments.slice(1, hasCategory ? -1 : undefined);
      const placeSlugs = new Set(placeSegments.map(toSeoSlug));
      const cityRows = await fetchAllPages(await geography.cities());
      const city = cityRows.find(
        (item) =>
          item.status &&
          (placeSlugs.has(toSeoSlug(item.slug)) || placeSlugs.has(toSeoSlug(item.city_name))),
      );
      const stateCity = cityRows.find(
        (item) =>
          item.status &&
          (placeSlugs.has(toSeoSlug(item.state_slug ?? "")) ||
            placeSlugs.has(toSeoSlug(item.state_name))),
      );
      const countryCity = cityRows.find(
        (item) =>
          item.status &&
          (placeSlugs.has(toSeoSlug(item.country_slug ?? "")) ||
            placeSlugs.has(toSeoSlug(item.country_name))),
      );
      const placeCity = city ?? stateCity ?? countryCity;
      const placeName = city?.city_name ?? stateCity?.state_name ?? countryCity?.country_name;
      const breadcrumbPlaceName = city
        ? `${city.city_name}, ${city.state_name}`
        : stateCity
          ? `${stateCity.state_name}, ${stateCity.country_name}`
          : countryCity?.country_name;
      const types = category ? await resolveHomeTypes(category) : [];
      const breadcrumbs = [
        { name: "Home", url: "/" },
        { name: "School directory", url: schoolDirectoryPath(category) },
        ...(breadcrumbPlaceName ? [{ name: breadcrumbPlaceName, url: `/${segments.join("/")}/` }] : []),
        {
          name: `${boards.map((board) => board.board_name).join(", ")} ${category === "day-school" ? "day" : category ? "boarding" : ""} schools`.replace(/\s+/g, " ").trim(),
          url: `/${segments.join("/")}/`,
        },
      ];
      return (
        <>
          <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
          <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
          <PlaceDirectory
            title={`${boards.map((board) => board.board_name).join(", ")} schools${placeName ? ` in ${placeName}` : ""}`}
            intro="Browse verified boarding schools that match this board and location."
            stateId={city?.state_id || stateCity?.state_id || ""}
            cityId={city?.city_id || ""}
            boardId={boards[0]?.board_id || ""}
          />
          </Suspense>
        </>
      );
    }
  }
  if (isSchoolProfileSegmentPath(schoolSegments) || isLegacySchoolPathWithTypeSuffix(schoolSegments)) {
    const profileSegments = profileSegmentsWithoutTypeSuffix(schoolSegments);
    const school = await loadSchoolProfileForRequest(
      segments,
      profileSegments,
      schoolSection,
      enquiryRoute,
      singleSearchParam(searchParams?.board),
    );
    if (school) {
      return (
        renderInstitutionProfile(school, {
          initialSection: schoolSection ?? "overview",
          initialEnquiryOpen: enquiryRoute,
          selectedBoardId: singleSearchParam(searchParams?.board),
        })
      );
    }
  }
  const boardPathCategory = segments.length === 3 ? homeSchoolCategoryFromValue(segments[2]?.toLowerCase()) : null;
  if (segments[0] === "board" && (segments.length === 2 || (segments.length === 3 && Boolean(boardPathCategory)))) {
    const board = await findActiveBoard(segments[1]);
    if (!board) notFound();
    const homeCategory = boardPathCategory ?? requestedListingCategory(searchParams);
    // Legacy `?category=`/`?home_category=`/`?type=` board links fold into the path URL.
    if (requestedListingPath(segments) !== boardListingPath(board.slug, homeCategory) || hasLegacyCategoryParam(searchParams)) {
      redirect(listingRedirectTarget(`/board/${toSeoSlug(board.slug)}`, homeCategory, searchParams));
    }
    if (homeCategory) await resolveHomeTypes(homeCategory);
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: "School directory", url: "/schools" },
      {
        name: `${board.board_name} ${homeCategory === "day-school" ? "Day" : homeCategory ? "Boarding" : ""} schools`.replace(/\s+/g, " ").trim(),
        url: boardListingPath(board.slug, homeCategory),
      },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
          <PlaceDirectory
            title={`${board.board_name} boarding schools`}
            intro={`Browse verified boarding schools affiliated with ${board.board_name} on AdmissionTeam.`}
            boardId={board.board_id}
          />
        </Suspense>
      </>
    );
  }
  if (segments[0] === "schools" && segments[1] === "search" && segments.length === 3) {
    const searchSlug = toSeoSlug(segments[2] ?? "");
    if (!searchSlug) redirect(schoolDirectoryPath());
    const searchQuery = searchSlug.replace(/-/g, " ");
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: "School directory", url: schoolDirectoryPath() },
      { name: `Search: ${searchQuery}`, url: `/schools/search/${searchSlug}/` },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
          <PlaceDirectory
            title={`Schools matching “${searchQuery}”`}
            intro="Results from published boarding school records on AdmissionTeam."
            query={searchQuery}
          />
        </Suspense>
      </>
    );
  }
  const legacyBoardSegment = segments.length === 1 ? segments[0] : undefined;
  const oldBoardSlug = legacyBoardSegment
    ? legacyBoardSlug(legacyBoardSegment) ?? legacyBoardSegment
    : undefined;
  if (oldBoardSlug !== undefined) {
    const board = await findActiveBoard(oldBoardSlug);
    if (board) {
      const category = homeSchoolCategoryFromValue(searchParams?.home_category);
      const types = category ? await resolveHomeTypes(category) : [];
      const breadcrumbs = [
        { name: "Home", url: "/" },
        { name: "School directory", url: schoolDirectoryPath(category) },
        {
          name: `${board.board_name} ${category === "day-school" ? "Day" : category ? "Boarding" : ""} schools`.replace(/\s+/g, " ").trim(),
          url: `/${legacyBoardSegment}/`,
        },
      ];
      return (
        <>
          <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
          <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
            <PlaceDirectory
              title={`${board.board_name} boarding schools`}
              intro={`Browse verified boarding schools affiliated with ${board.board_name} on AdmissionTeam.`}
              boardId={board.board_id}
            />
          </Suspense>
        </>
      );
    }
    if (legacyBoardSlug(legacyBoardSegment)) notFound();
  }
  const directoryPathCategory = segments[0] === "schools" && segments.length === 2
    ? homeSchoolCategoryFromValue(segments[1]?.toLowerCase())
    : null;
  if (segments[0] === "schools" && (segments.length === 1 || Boolean(directoryPathCategory))) {
    if (segments.length === 1) {
      const searchQuery = Array.isArray(searchParams?.search)
        ? searchParams.search[0]
        : searchParams?.search;
      if (searchQuery?.trim()) {
        const remainingParams = new URLSearchParams();
        Object.entries(searchParams ?? {}).forEach(([key, value]) => {
          if (key === "search" || value === undefined) return;
          (Array.isArray(value) ? value : [value]).forEach((item) => {
            remainingParams.append(key, item);
          });
        });
        const query = remainingParams.toString();
        redirect(`${schoolSearchPath(searchQuery)}${query ? `?${query}` : ""}`);
      }
    }
    const category = directoryPathCategory ?? requestedListingCategory(searchParams);
    // Legacy `?category=`/`?home_category=`/`?type=` directory links fold into the path URL.
    if (requestedListingPath(segments) !== schoolDirectoryPath(category) || hasLegacyCategoryParam(searchParams)) {
      redirect(listingRedirectTarget("/schools", category, searchParams));
    }
    const types = category ? await resolveHomeTypes(category) : [];
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: "School directory", url: "/schools" },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
          <PlaceDirectory
            title={category === "day-school" ? "Day schools in India" : "Boarding schools in India"}
            intro="Explore verified boarding schools published on AdmissionTeam."
            contactCategory={category === "day-school" ? "DAY_SCHOOL" : "BOARDING_SCHOOL"}
          />
        </Suspense>
      </>
    );
  }
  if (segments[0] === "home" && segments.length === 1) {
    const homeCategory = searchParams?.home_category;
    const category = homeSchoolCategoryFromValue(homeCategory);
    if (category) redirect(schoolDirectoryPath(category));
    if (!searchParams?.type) {
      return (
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
          <PlaceDirectory
            title="Boarding schools in India"
            intro="Explore verified boarding schools published on AdmissionTeam."
          />
        </Suspense>
      );
    }
    await resolveTypes(searchParams.type);
    return (
      <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
        <PlaceDirectory
          title="Boarding schools in India"
          intro="Explore verified boarding schools published on AdmissionTeam."
        />
      </Suspense>
    );
  }

  // /schools/{school-slug}/ redirects to the canonical school profile.
  if (segments[0] === "schools" && segments.length === 2) {
    try {
      const school = await schools.bySlug(segments[1]!);
      redirect(schoolProfilePath(school));
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) notFound();
      throw error;
    }
  }

  const regionalSlug = segments[0]?.toLowerCase() === "india"
    ? segments[1]?.toLowerCase()
    : undefined;
  const region = indiaRegionBySlug(regionalSlug);
  const regionBoardRoute =
    region &&
    segments[2]?.toLowerCase() === "board" &&
    (segments.length === 4 || segments.length === 5);
  if (
    region &&
    (segments.length === 2 || segments.length === 3 || regionBoardRoute)
  ) {
    const boardSlugs = regionBoardRoute
      ? (segments[3] ?? "").split(",").filter(Boolean)
      : [];
    const matchedBoards = await Promise.all(boardSlugs.map(findActiveBoard));
    if (matchedBoards.some((board) => !board)) notFound();
    const selectedBoards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
    const categoryIndex = regionBoardRoute ? 4 : 2;
    const pathCategory = segments.length > categoryIndex
      ? homeSchoolCategoryFromValue(segments[categoryIndex]?.toLowerCase())
      : null;
    if (segments.length > categoryIndex && !pathCategory) notFound();
    const category = pathCategory ?? requestedListingCategory(searchParams);

    const countries = await fetchAllPages(await geography.countries());
    const india = countries.find(
      (country) => country.status && toSeoSlug(country.slug || country.country_name) === "india",
    );
    if (!india) notFound();

    const types = category ? await resolveHomeTypes(category) : [];
    const basePath = selectedBoards.length
      ? `/india/${region.slug}/board/${selectedBoards.map((board) => toSeoSlug(board.slug)).join(",")}`
      : `/india/${region.slug}`;
    const canonicalPath = withCategorySegment(basePath, category);
    // Legacy `?category=`/`?home_category=`/`?type=` region links fold into the path URL.
    if (requestedListingPath(segments) !== canonicalPath || hasLegacyCategoryParam(searchParams)) {
      redirect(listingRedirectTarget(basePath, category, searchParams));
    }
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: india.country_name, url: withTrailingSlash(`/${toSeoSlug(india.slug)}`) },
      { name: region.label, url: indiaRegionListingPath(region.id) },
    ];
    if (selectedBoards.length) {
      breadcrumbs.push({
        name: selectedBoards.map((board) => board.board_name).join(", "),
        url: canonicalPath,
      });
    }
    if (category) {
      breadcrumbs.push({
        name: category === "day-school" ? "Day Schools" : "Boarding Schools",
        url: canonicalPath,
      });
    }
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
        <PlaceDirectory
          title={`Schools in ${region.label}`}
          intro={`Explore verified boarding schools in ${region.label} on AdmissionTeam.`}
          boardId={selectedBoards[0]?.board_id || ""}
        />
        </Suspense>
      </>
    );
  }

  if (schoolSegments.length === 4 && ["boarding", "dayschool", "fullboarding"].includes(schoolSegments[2] ?? "")) {
    try {
      const school = await schools.bySlug(schoolSegments[3]!);
      const expectedPath = schoolRoutePath(school, schoolSection, enquiryRoute);
      if (requestedSchoolPath(segments) !== expectedPath) {
        redirect(expectedPath);
      }
      return (
        renderInstitutionProfile(school, {
          initialSection: schoolSection ?? "overview",
          initialEnquiryOpen: enquiryRoute,
          selectedBoardId: singleSearchParam(searchParams?.board),
        })
      );
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) notFound();
      throw error;
    }
  }

  // Legacy /day-school/... and /residential-school/... listings fold into the
  // canonical /{place}/{day-school|boarding-school}/ form.
  if (["day-school", "residential-school"].includes(schoolSegments[0] ?? "") && (schoolSegments.length === 4 || schoolSegments.length === 5)) {
    if (schoolSegments.length === 5) {
      try {
        const school: SchoolDetail = await schools.bySlug(schoolSegments[4]!);
        const expectedPath = schoolRoutePath(school, schoolSection, enquiryRoute);
        if (requestedSchoolPath(segments) !== expectedPath) {
          redirect(expectedPath);
        }
        return renderInstitutionProfile(school, {
          initialSection: schoolSection ?? "overview",
          initialEnquiryOpen: enquiryRoute,
          selectedBoardId: singleSearchParam(searchParams?.board),
        });
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) throw error;
      }
    }
    const place = await resolvePlace(schoolSegments.slice(1, 5));
    const category: HomeSchoolCategory = schoolSegments[0] === "day-school" ? "day-school" : "residential-school";
    redirect(withCategorySegment(`/${placePath(place)}`, category));
  }

  // Place landing pages: /home/country, /country/state[/city[/locality]],
  // optionally suffixed with a school-category path segment.
  const isHomePrefix = segments[0] === "home";
  const rawSlugs = isHomePrefix ? segments.slice(1) : segments;
  const trailingDayBoarding = isDayBoardingSegment(rawSlugs[rawSlugs.length - 1]);
  const trailingCategory = homeSchoolCategoryFromValue(rawSlugs[rawSlugs.length - 1]?.toLowerCase());
  const slugs = trailingCategory || trailingDayBoarding ? rawSlugs.slice(0, -1) : rawSlugs;
  if (slugs.length >= 1 && slugs.length <= 4) {
    // Historical /country/state/city/school-slug links continue to resolve first.
    if (!isHomePrefix && slugs.length === 4) {
      try {
        const school = await schools.bySlug(slugs[3]);
        redirect(schoolProfilePath(school));
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) throw error;
      }
    }
    const place = await resolvePlace(slugs);
    const requestedType: PlaceListingCategory | null = trailingDayBoarding
      ? "day-boarding-school"
      : trailingCategory ?? requestedListingCategory(searchParams);
    const canonicalPath = placeListingPath(place, requestedType);
    if (requestedListingPath(segments) !== canonicalPath || hasLegacyCategoryParam(searchParams)) {
      const isCityListing = Boolean(place.state && place.city && !place.location);
      redirect(
        isCityListing
          ? listingRedirectTarget(canonicalPath, null, searchParams)
          : listingRedirectTarget(`/${placePath(place)}`, requestedType, searchParams),
      );
    }
    if (requestedType === "day-boarding-school") {
      await resolveTypes("day-boarding-school");
    } else if (requestedType) {
      await resolveHomeTypes(requestedType);
    }
    const breadcrumbs = placeBreadcrumbs(place, requestedType ?? undefined);
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
          <PlaceDirectory
            title={`Schools in ${[place.location?.location_name, place.city?.city_name, place.state?.state_name, place.country.country_name].filter(Boolean).join(", ")}`}
            intro="Explore verified boarding schools in this location. Compare profiles, facilities, and admission details."
            stateId={place.state?.state_id ?? ""}
            cityId={place.city?.city_id ?? ""}
          />
        </Suspense>
      </>
    );
  }
  notFound();
}