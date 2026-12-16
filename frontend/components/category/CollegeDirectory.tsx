"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { LayoutGrid, List } from "lucide-react";
import {
  colleges,
  fetchAllPages,
  geography,
  schools,
  type CollegeDirectoryCourse,
  type CollegeListItem,
  type CityListItem,
  type SchoolFAQListItem,
  type StateListItem,
} from "@/lib/api";
import {
  degreeTypesForCategory,
  entranceExamsForCategory,
  OWNERSHIP_TYPES,
} from "@/lib/college-constants";
import DirectoryLoadMore from "@/components/category/DirectoryLoadMore";
import DirectoryMapPreview from "@/components/category/DirectoryMapPreview";
import CollegeShortlistButton from "@/components/CollegeShortlistButton";
import { useSearchExperience, MAX_COMPARED_INSTITUTIONS } from "@/lib/search-experience";
import { useToast } from "@/components/ui/Toast";
import { collegeDirectoryPath, collegeProfilePath } from "@/lib/college-urls";
import { toSeoSlug } from "@/lib/seo-slugs";
import ListingGuide from "@/components/ListingGuide";
import type { SeoGuideFaq } from "@/components/SeoGuide";
import { usePageCategory } from "@/components/contact/CategoryContact";
import SchoolFaqList from "@/components/SchoolFaqList";
import { useCmsConfig } from "@/components/CmsConfigProvider";

const ACCREDITATION_OPTIONS = ["AICTE", "UGC", "NAAC", "NBA", "NIRF", "University"];

export type DirectoryFilters = {
  country: string;
  state: string;
  city: string;
  location: string;
  gender: "" | "COED" | "BOYS" | "GIRLS";
  search: string;
  course: string;
  specialization: string;
  ownership: string;
  affiliation: string;
  accreditation: string;
  entrance_exam: string;
  min_fee: string;
  max_fee: string;
  academic_year: string;
  ordering: "college_name" | "-college_name" | "established_year" | "-established_year" | "-created_at" | "-average_rating" | "-review_count" | "-is_featured";
  page: number;
  page_size: number;
};

type Props = {
  category: "ENGINEERING" | "MANAGEMENT";
  title: string;
  intro: string;
  emptyLabel: string;
  image: string;
  initialFilters?: Partial<DirectoryFilters>;
  preservePath?: boolean;
  seoGuide?: {
    heading?: string;
    intro?: string;
    body?: string;
    faqs?: SeoGuideFaq[];
  };
};

const DEFAULT_FILTERS: DirectoryFilters = {
  country: "",
  state: "",
  city: "",
  location: "",
  gender: "",
  search: "",
  course: "",
  specialization: "",
  ownership: "",
  affiliation: "",
  accreditation: "",
  entrance_exam: "",
  min_fee: "",
  max_fee: "",
  academic_year: "",
  ordering: "college_name",
  page: 1,
  page_size: 12,
};

function filtersFrom(
  initial?: Partial<DirectoryFilters>,
  params?: URLSearchParams,
): DirectoryFilters {
  const filters = { ...DEFAULT_FILTERS, ...initial };
  const textKeys = [
    "country",
    "state",
    "city",
    "location",
    "search",
    "course",
    "specialization",
    "ownership",
    "affiliation",
    "accreditation",
    "entrance_exam",
    "min_fee",
    "max_fee",
    "academic_year",
  ] as const;
  for (const key of textKeys) {
    const value = params?.get(key);
    if (value !== null && value !== undefined) filters[key] = value;
  }
  const gender = params?.get("gender");
  if (gender === "COED" || gender === "BOYS" || gender === "GIRLS") {
    filters.gender = gender;
  }
  const ordering = params?.get("ordering");
  if (ordering && ["college_name", "-college_name", "established_year", "-established_year", "-created_at", "-average_rating", "-review_count", "-is_featured"].includes(ordering)) {
    filters.ordering = ordering as DirectoryFilters["ordering"];
  }
  const pageSize = Number(params?.get("page_size") || "");
  filters.page = 1;
  if ([12, 24, 48].includes(pageSize)) filters.page_size = pageSize;
  return filters;
}

function stateCollegeCount(
  state: StateListItem,
  category: Props["category"],
): number {
  return category === "ENGINEERING"
    ? state.engineering_colleges_count ?? 0
    : state.management_colleges_count ?? 0;
}

function cityCollegeCount(
  city: CityListItem,
  category: Props["category"],
): number {
  return category === "ENGINEERING"
    ? city.engineering_colleges_count ?? 0
    : city.management_colleges_count ?? 0;
}

export default function CollegeDirectory({
  category,
  title,
  intro,
  emptyLabel,
  image,
  initialFilters,
  preservePath = false,
  seoGuide,
}: Props) {
  usePageCategory(category === "ENGINEERING" ? "ENGINEERING_COLLEGE" : "MANAGEMENT_COLLEGE");
  const cms = useCmsConfig();
  const router = useRouter();
  const searchParams = useSearchParams();
  const searchQuery = searchParams.toString();
  const initial = filtersFrom(initialFilters, new URLSearchParams(searchQuery));
  const [states, setStates] = useState<StateListItem[]>([]);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [courseFacets, setCourseFacets] = useState<CollegeDirectoryCourse[]>([]);
  const [facetsError, setFacetsError] = useState("");
  const [directoryFaqs, setDirectoryFaqs] = useState<SchoolFAQListItem[]>([]);
  const [directoryFaqError, setDirectoryFaqError] = useState("");
  const [rows, setRows] = useState<CollegeListItem[]>([]);
  const [featuredRows, setFeaturedRows] = useState<CollegeListItem[]>([]);
  const [featuredError, setFeaturedError] = useState("");
  const [nextPage, setNextPage] = useState(2);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState("");
  const [loadedListKey, setLoadedListKey] = useState("");
  const [filters, setFilters] = useState<DirectoryFilters>(initial);
  const [draft, setDraft] = useState<DirectoryFilters>(initial);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [sidebarScrolled, setSidebarScrolled] = useState(false);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [view, setView] = useState<"grid" | "list">("list");
  const firstUrlSync = useRef(true);
  const listQueryKey = JSON.stringify({ category, filters });
  const listQueryKeyRef = useRef(listQueryKey);
  listQueryKeyRef.current = listQueryKey;
  const { comparedSchools, comparedColleges, toggleCollege } = useSearchExperience();
  const { toast } = useToast();
  const collegeCategory = category === "ENGINEERING" ? "ENGINEERING_COLLEGE" : "MANAGEMENT_COLLEGE";
  const categoryConfig = cms?.categories?.find((item) => item.category === collegeCategory && item.is_active);
  const headingKey = category === "ENGINEERING" ? "engineering-heading" : "management-heading";
  const managedHeading = cms?.content?.find((field) => field.key === headingKey)?.value;
  const courseOptions = courseFacets.length > 0
    ? courseFacets.map((course) => ({
        value: course.degree_type,
        label: course.degree_type_display,
      }))
    : degreeTypesForCategory(collegeCategory);
  const examOptions = entranceExamsForCategory(collegeCategory);

  function recordDirectoryClick(college: CollegeListItem) {
    const eventType = filters.search?.trim() ? "SEARCH_RESULT_CLICK" : "LISTING_CLICK";
    colleges.trackEngagement(college.college_id, eventType).catch((reason: unknown) => {
      console.error("Could not record this college directory click.", reason);
    });
  }

  useEffect(() => {
    const next = filtersFrom(initialFilters, new URLSearchParams(searchQuery));
    setFilters((current) => JSON.stringify(current) === JSON.stringify(next) ? current : next);
    setDraft((current) => JSON.stringify(current) === JSON.stringify(next) ? current : next);
  }, [initialFilters, searchQuery]);

  useEffect(() => {
    const updateScrollState = () => setSidebarScrolled(window.scrollY > 180);
    updateScrollState();
    window.addEventListener("scroll", updateScrollState, { passive: true });
    return () => window.removeEventListener("scroll", updateScrollState);
  }, []);

  useEffect(() => {
    let active = true;
    geography.states()
      .then((response) => fetchAllPages(response, 500))
      .then((items) => {
        if (active) {
          setStates(items
            .filter((item) => item.status && stateCollegeCount(item, category) > 0)
            .sort((left, right) => left.state_name.localeCompare(right.state_name)));
        }
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load states.");
      });
    return () => {
      active = false;
    };
  }, [category]);

  useEffect(() => {
    let active = true;
    colleges.directoryFacets(category)
      .then((response) => {
        if (active) {
          setCourseFacets(response.courses);
          setFacetsError("");
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setCourseFacets([]);
        setFacetsError(reason instanceof Error ? reason.message : "Could not load courses.");
        }
      });
    return () => {
      active = false;
    };
  }, [category]);

  useEffect(() => {
    let active = true;
    setFeaturedError("");
    colleges.list({
      category,
      country: filters.country || undefined,
      state: filters.state || undefined,
      city: filters.city || undefined,
      location: filters.location || undefined,
      gender: filters.gender || undefined,
      is_featured: true,
      ordering: "-average_rating",
      page_size: 6,
      academic_year: filters.academic_year || undefined,
      search: filters.search || undefined,
      course: filters.course || undefined,
      specialization: filters.specialization || undefined,
      affiliation: filters.affiliation || undefined,
      min_fee: filters.min_fee || undefined,
      max_fee: filters.max_fee || undefined,
    })
      .then((response) => {
        if (!active) return;
        setFeaturedRows(response.results.filter((college) => college.is_featured && college.categories.includes(category)));
      })
      .catch((reason: unknown) => {
        if (!active) return;
        setFeaturedRows([]);
        setFeaturedError(reason instanceof Error ? reason.message : "Could not load featured colleges.");
      });
    return () => {
      active = false;
    };
  }, [category, filters]);

  useEffect(() => {
    let active = true;
    schools.faqs({
      page_scope: "LISTING",
      institution_type: "COLLEGE",
      college_category: category,
      ...(filters.state ? { state: filters.state } : {}),
      ...(filters.city ? { city: filters.city } : {}),
    })
      .then((items) => {
        if (active) {
          setDirectoryFaqs(items);
          setDirectoryFaqError("");
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setDirectoryFaqs([]);
          setDirectoryFaqError(reason instanceof Error ? reason.message : "Could not load directory FAQs.");
        }
      });
    return () => {
      active = false;
    };
  }, [category, filters.city, filters.state]);

  useEffect(() => {
    let active = true;
    if (!draft.state) {
      setCities([]);
      return;
    }
    geography.citiesOf(draft.state)
      .then((response) => fetchAllPages(response, 500))
      .then((items) => {
        if (active) {
          setCities(items
            .filter((item) => item.status && cityCollegeCount(item, category) > 0)
            .sort((left, right) => left.city_name.localeCompare(right.city_name)));
        }
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load cities.");
      });
    return () => {
      active = false;
    };
  }, [draft.state, category]);

  useEffect(() => {
    if (firstUrlSync.current) {
      if (preservePath) {
        firstUrlSync.current = false;
        if (searchParams.toString()) {
          router.replace(window.location.pathname, { scroll: false });
        }
        return;
      }
      const selectedState = states.find((state) => state.state_id === filters.state);
      const selectedCity = cities.find((city) => city.city_id === filters.city);
      if ((filters.state && !selectedState) || (filters.city && !selectedCity)) return;
      firstUrlSync.current = false;
    }
    if (preservePath) return;
    const pathFilters: Record<string, string> = {};
    const selectedState = states.find((state) => state.state_id === filters.state);
    const selectedCity = cities.find((city) => city.city_id === filters.city);
    if ((filters.state && !selectedState) || (filters.city && !selectedCity)) return;
    if (selectedState) pathFilters.state = toSeoSlug(selectedState.slug || selectedState.state_name);
    if (selectedCity) pathFilters.city = toSeoSlug(selectedCity.slug || selectedCity.city_name);
    Object.entries(filters).forEach(([key, value]) => {
      if (key === "state" || key === "city") return;
      if (value && value !== DEFAULT_FILTERS[key as keyof DirectoryFilters]) {
        pathFilters[key.replace(/_/g, "-")] = String(value);
      }
    });
    router.replace(collegeDirectoryPath(category, {
      ...pathFilters,
      ...(selectedState ? { country: selectedState.country_name } : {}),
    }), { scroll: false });
  }, [filters, router, category, states, cities, searchParams, preservePath, initialFilters]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setRows([]);
    setHasMore(false);
    setNextPage(2);
    setLoadingMore(false);
    setLoadMoreError("");
    setError("");
    colleges.list({
      category,
      country: filters.country || undefined,
      state: filters.state || undefined,
      city: filters.city || undefined,
      location: filters.location || undefined,
      gender: filters.gender || undefined,
      search: filters.search || undefined,
      course: filters.course || undefined,
      specialization: filters.specialization || undefined,
      ownership: filters.ownership || undefined,
      affiliation: filters.affiliation || undefined,
      accreditation: filters.accreditation || undefined,
      entrance_exam: filters.entrance_exam || undefined,
      min_fee: filters.min_fee || undefined,
      max_fee: filters.max_fee || undefined,
      academic_year: filters.academic_year || undefined,
      ordering: filters.ordering,
      page: 1,
      page_size: filters.page_size,
    })
      .then((response) => {
        if (!active) return;
        setRows(response.results);
        setTotal(response.count ?? response.results.length);
        setHasMore(Boolean(response.next));
        setLoadedListKey(listQueryKey);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        setRows([]);
        setTotal(0);
        setError(reason instanceof Error ? reason.message : "Could not load colleges.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, filters, listQueryKey]);

  function applyFilters(event: FormEvent) {
    event.preventDefault();
    const next = { ...draft, page: 1 };
    setDraft(next);
    setFilters(next);
    setFiltersOpen(false);
  }

  function clearFilters() {
    setDraft(DEFAULT_FILTERS);
    setFilters(DEFAULT_FILTERS);
  }

  function removeFilter(key: keyof DirectoryFilters) {
    const next = { ...filters, [key]: DEFAULT_FILTERS[key], page: 1 };
    setFilters(next);
    setDraft(next);
  }

  const loadMore = useCallback(async () => {
    if (loading || loadingMore || !hasMore || loadedListKey !== listQueryKey) return;
    const requestKey = listQueryKey;
    setLoadingMore(true);
    setLoadMoreError("");
    try {
      const response = await colleges.list({
        category,
        country: filters.country || undefined,
        state: filters.state || undefined,
        city: filters.city || undefined,
        location: filters.location || undefined,
        gender: filters.gender || undefined,
        search: filters.search || undefined,
        course: filters.course || undefined,
        specialization: filters.specialization || undefined,
        ownership: filters.ownership || undefined,
        affiliation: filters.affiliation || undefined,
        accreditation: filters.accreditation || undefined,
        entrance_exam: filters.entrance_exam || undefined,
        min_fee: filters.min_fee || undefined,
        max_fee: filters.max_fee || undefined,
        academic_year: filters.academic_year || undefined,
        ordering: filters.ordering,
        page: nextPage,
        page_size: filters.page_size,
      });
      if (listQueryKeyRef.current !== requestKey) return;
      setRows((current) => {
        const existingIds = new Set(current.map((row) => row.college_id));
        return [...current, ...response.results.filter((row) => !existingIds.has(row.college_id))];
      });
      setTotal(response.count ?? total);
      setHasMore(Boolean(response.next));
      setNextPage((current) => current + 1);
    } catch (reason: unknown) {
      if (listQueryKeyRef.current === requestKey) {
        setLoadMoreError(reason instanceof Error ? reason.message : "Could not load more colleges.");
      }
    } finally {
      if (listQueryKeyRef.current === requestKey) setLoadingMore(false);
    }
  }, [category, filters, hasMore, listQueryKey, loadedListKey, loading, loadingMore, nextPage, total]);
  const hasActiveFilters = Object.entries(filters).some(
    ([key, value]) => key !== "page" && value !== DEFAULT_FILTERS[key as keyof DirectoryFilters],
  );
  const stateName = states.find((state) => state.state_id === filters.state)?.state_name;
  const cityName = cities.find((city) => city.city_id === filters.city)?.city_name;
  const locationSummary = [cityName, stateName].filter(Boolean).join(", ");
  const pageTitle = preservePath || locationSummary
    ? title
    : managedHeading || categoryConfig?.heading || categoryConfig?.title || title;
  const pageIntro = preservePath ? intro : categoryConfig?.description || categoryConfig?.subtitle || intro;
  const pageImage = categoryConfig?.banner || image;
  const chips = [
    ...(stateName ? [{ key: "state" as const, label: stateName }] : []),
    ...(cityName ? [{ key: "city" as const, label: cityName }] : []),
    ...([
      ["search", filters.search],
      ["course", filters.course],
      ["ownership", filters.ownership],
      ["affiliation", filters.affiliation],
      ["accreditation", filters.accreditation],
      ["entrance_exam", filters.entrance_exam],
      ["min_fee", filters.min_fee ? `Min fee ₹${filters.min_fee}` : ""],
      ["max_fee", filters.max_fee ? `Max fee ₹${filters.max_fee}` : ""],
    ] as const)
      .filter(([, label]) => Boolean(label))
      .map(([key, label]) => ({ key, label: String(label) })),
  ];
  function toggleCompare(college: CollegeListItem) {
    const alreadySelected = comparedColleges.some((item) => item.college_id === college.college_id);
    if (
      !alreadySelected &&
      comparedSchools.length + comparedColleges.length >= MAX_COMPARED_INSTITUTIONS
    ) {
      toast(`Compare up to ${MAX_COMPARED_INSTITUTIONS} institutions at a time.`, "warn");
      return;
    }
    toggleCollege(college);
  }

  return (
    <main className="at-listing at-college-directory">
      <header className="at-listing__hero">
        <div className="at-listing__shade">
          <nav className="at-crumbs" aria-label="Breadcrumb">
            <Link href="/">Home</Link>
            <span aria-hidden="true">/</span>
            <Link href="/colleges/">Colleges</Link>
            <span aria-hidden="true">/</span>
            <span>{pageTitle}</span>
          </nav>
          <div className="at-college-directory__hero-content">
            <div className="at-college-directory__hero-copy">
              <p className="at-kicker">College discovery, made clearer</p>
              <h1>{pageTitle}</h1>
              <p>{pageIntro}</p>
              <ListingGuide
                placement="hero"
                tone="light"
                title={pageTitle}
                subject={category === "ENGINEERING" ? "engineering colleges" : "management colleges"}
                place={locationSummary || "India"}
                article={seoGuide?.body}
                faqs={seoGuide?.faqs}
                listingType={category === "ENGINEERING" ? "ENGINEERING_COLLEGE" : "MANAGEMENT_COLLEGE"}
              />
            </div>
            <div className="at-college-directory__hero-image">
              <Image src={pageImage} alt={categoryConfig?.display_name || ""} width={900} height={600} priority unoptimized />
              <span>Explore your next step</span>
            </div>
          </div>
        </div>
      </header>
      {(featuredRows.length > 0 || featuredError) && (
        <section className="at-listing__featured" aria-labelledby="featured-colleges-heading">
          <div className="at-listing__section-heading">
            <p className="at-kicker">Featured {category === "ENGINEERING" ? "engineering" : "management"} colleges</p>
            <h2 id="featured-colleges-heading">
              Featured colleges{locationSummary ? ` in ${locationSummary}` : ""}
            </h2>
          </div>
          {featuredError ? (
            <p className="at-empty" role="alert">{featuredError}</p>
          ) : (
            <div className="at-listing__grid">
              {featuredRows.map((college) => (
                <article className="at-listing__card" key={college.college_id}>
                  <Link className="at-listing__media" href={collegeProfilePath(college)}>
                    {college.logo_url ? (
                      <Image
                        className="at-listing__institution-logo"
                        src={college.logo_url}
                        alt=""
                        width={160}
                        height={160}
                        unoptimized
                      />
                    ) : (
                      <span className="at-listing__monogram">{college.college_name.charAt(0)}</span>
                    )}
                    <span className="at-badge at-badge--gold">Featured</span>
                  </Link>
                  <div className="at-listing__body">
                    <p className="at-kicker">{college.categories.join(" · ")}</p>
                    <h3><Link href={collegeProfilePath(college)}>{college.college_name}</Link></h3>
                    <div className="at-listing__meta">
                      <span>{[college.city_name, college.state_name].filter(Boolean).join(", ")}</span>
                      <span>{college.display_review_count ?? college.review_count} reviews</span>
                      <span>{(college.display_view_count ?? college.profile_view_count ?? college.actual_view_count ?? 0).toLocaleString("en-IN")} views</span>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}
      <div className="at-listing__layout">
        {filtersOpen && (
          <button
            className="at-listing__filter-backdrop"
            type="button"
            aria-label="Close filters"
            onClick={() => setFiltersOpen(false)}
          />
        )}
        <button
          className="at-listing__drawer"
          type="button"
          aria-expanded={filtersOpen}
          onClick={() => setFiltersOpen((open) => !open)}
        >
          {filtersOpen ? "Hide filters" : "Show filters"}
        </button>
        <form className={`at-listing__filters${filtersOpen ? " is-open" : ""}${sidebarScrolled ? " is-scrolled" : ""}`} onSubmit={applyFilters}>
          <div className="at-listing__filter-head">
            <h2>Filters</h2>
            {hasActiveFilters && <button type="button" onClick={clearFilters}>Reset</button>}
            {filtersOpen && <button type="button" onClick={() => setFiltersOpen(false)}>Close</button>}
          </div>
          <p className="at-listing__filter-count" aria-live="polite">
            {loading ? "Updating results…" : `${total.toLocaleString("en-IN")} colleges match`}
          </p>
          <label>
            Search colleges
            <input
              value={draft.search}
              onChange={(event) => setDraft({ ...draft, search: event.target.value })}
              placeholder="College name or keyword"
              type="search"
            />
          </label>
          <label>
            State
            <select
              value={draft.state}
              onChange={(event) => setDraft({ ...draft, state: event.target.value, city: "" })}
            >
              <option value="">All states</option>
              {states.map((state) => (
                <option key={state.state_id} value={state.state_id}>
                  {state.state_name} ({stateCollegeCount(state, category).toLocaleString("en-IN")})
                </option>
              ))}
            </select>
          </label>
          <label>
            City
            <select
              value={draft.city}
              disabled={!draft.state}
              onChange={(event) => setDraft({ ...draft, city: event.target.value })}
            >
              <option value="">All cities</option>
              {cities.map((city) => (
                <option key={city.city_id} value={city.city_id}>
                  {city.city_name} ({cityCollegeCount(city, category).toLocaleString("en-IN")})
                </option>
              ))}
            </select>
          </label>
          <label>
            Course or degree
            <select value={draft.course} onChange={(event) => setDraft({ ...draft, course: event.target.value })}>
              <option value="">All courses</option>
              {draft.course && !courseOptions.some((option) => option.value === draft.course) && (
                <option value={draft.course}>{draft.course}</option>
              )}
              {courseOptions.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          </label>
          <label>
            Ownership
            <select
              value={draft.ownership}
              onChange={(event) => setDraft({ ...draft, ownership: event.target.value })}
            >
              <option value="">Any ownership</option>
              {draft.ownership && !OWNERSHIP_TYPES.some((option) => option.label === draft.ownership) && (
                <option value={draft.ownership}>{draft.ownership}</option>
              )}
              {OWNERSHIP_TYPES.map((option) => (
                <option key={option.value} value={option.label}>{option.label}</option>
              ))}
            </select>
          </label>
          <label>
            Affiliation
            <input value={draft.affiliation} onChange={(event) => setDraft({ ...draft, affiliation: event.target.value })} placeholder="Search published affiliation" />
          </label>
          <label>
            Accreditation
            <select
              value={draft.accreditation}
              onChange={(event) => setDraft({ ...draft, accreditation: event.target.value })}
            >
              <option value="">Any accreditation</option>
              {draft.accreditation && !ACCREDITATION_OPTIONS.includes(draft.accreditation) && (
                <option value={draft.accreditation}>{draft.accreditation}</option>
              )}
              {ACCREDITATION_OPTIONS.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </label>
          <label>
            Entrance exam
            <select
              value={draft.entrance_exam}
              onChange={(event) => setDraft({ ...draft, entrance_exam: event.target.value })}
            >
              <option value="">Any entrance exam</option>
              {draft.entrance_exam && !examOptions.some((option) => option.label === draft.entrance_exam) && (
                <option value={draft.entrance_exam}>{draft.entrance_exam}</option>
              )}
              {examOptions.map((option) => (
                <option key={option.value} value={option.label}>{option.label}</option>
              ))}
            </select>
          </label>
          <fieldset>
            <legend>Annual tuition fee (₹)</legend>
            <div className="at-listing__fees">
              <input
                type="number"
                min="0"
                value={draft.min_fee}
                onChange={(event) => setDraft({ ...draft, min_fee: event.target.value })}
                placeholder="Minimum"
                aria-label="Minimum annual tuition fee"
              />
              <input
                type="number"
                min="0"
                value={draft.max_fee}
                onChange={(event) => setDraft({ ...draft, max_fee: event.target.value })}
                placeholder="Maximum"
                aria-label="Maximum annual tuition fee"
              />
            </div>
          </fieldset>
          <button type="submit">Apply filters</button>
        </form>
        <section id="institution-results" className="at-listing__results" aria-label={`${title} directory`} aria-busy={loading}>
          <div className="at-listing__toolbar">
            <p>
              <strong>{loading ? "…" : total.toLocaleString("en-IN")}</strong>{" "}
              {total === 1 ? "college" : "colleges"} found
              {stateName ? ` in ${stateName}` : ""}
            </p>
            {hasActiveFilters && <button type="button" onClick={clearFilters}>Clear filters</button>}
            <label>
              Sort
              <select
                value={filters.ordering}
                onChange={(event) => setFilters({ ...filters, ordering: event.target.value as DirectoryFilters["ordering"], page: 1 })}
              >
                <option value="college_name">Name, A to Z</option>
                <option value="-college_name">Name, Z to A</option>
                <option value="-created_at">Recently added</option>
                <option value="-average_rating">Highest rated</option>
                <option value="-review_count">Most reviewed</option>
                <option value="-is_featured">Featured first</option>
                <option value="-established_year">Established, newest</option>
                <option value="established_year">Established, oldest</option>
              </select>
            </label>
            <label>
              Listings per load
              <select
                value={filters.page_size}
                onChange={(event) => setFilters({ ...filters, page_size: Number(event.target.value), page: 1 })}
              >
                {[12, 24, 48].map((size) => <option key={size} value={size}>{size}</option>)}
              </select>
            </label>
            <div className="at-listing__view" role="group" aria-label="Result layout">
              <button type="button" className={view === "grid" ? "is-selected" : ""} onClick={() => setView("grid")} aria-label="Card view" title="Card view" aria-pressed={view === "grid"}><LayoutGrid size={17} aria-hidden="true" /></button>
              <button type="button" className={view === "list" ? "is-selected" : ""} onClick={() => setView("list")} aria-label="Compact view" title="Compact view" aria-pressed={view === "list"}><List size={17} aria-hidden="true" /></button>
            </div>
          </div>
          {chips.length > 0 && (
            <div className="at-listing__chips" aria-label="Active filters">
              {chips.map((chip) => (
                <button key={chip.key} type="button" onClick={() => removeFilter(chip.key)}>
                  {chip.label} ×
                </button>
              ))}
              <button type="button" onClick={clearFilters}>Clear all</button>
            </div>
          )}
          {error && <p className="at-empty" role="alert">{error}</p>}
          {!loading && !error && rows.length === 0 && <p className="at-empty">{emptyLabel}</p>}
          {loading && <p className="at-note" role="status">Finding colleges…</p>}
          <div className={view === "list" ? "at-listing__grid is-list" : "at-listing__grid"}>
            {rows.map((college) => {
              const href = collegeProfilePath(college);
              const mapQuery = [college.address, college.city_name, college.state_name]
                .map((value) => value.trim())
                .filter(Boolean)
                .join(", ");
              return (
                <article className={`at-listing__card${mapQuery ? " has-map" : ""}`} key={college.college_id}>
                  <Link className="at-listing__media" href={href} onClick={() => recordDirectoryClick(college)}>
                    {college.logo_url ? (
                      <Image
                        className="at-listing__institution-logo"
                        src={college.logo_url}
                        alt=""
                        width={160}
                        height={160}
                        unoptimized
                      />
                    ) : (
                      <span className="at-listing__monogram">{college.college_name.charAt(0)}</span>
                    )}
                    {college.verification_status === "VERIFIED" && <span className="at-badge">Verified</span>}
                  </Link>
                  <div className="at-listing__body">
                    <div className="at-listing__title">
                      <div>
                        <p className="at-kicker">{college.categories.join(" · ")}</p>
                        <h2><Link href={href} onClick={() => recordDirectoryClick(college)}>{college.college_name}</Link></h2>
                      </div>
                    </div>
                    <div className="at-listing__meta">
                      <span>{[college.city_name, college.state_name].filter(Boolean).join(", ") || "Location not published"}</span>
                      <span>{college.ownership_display || "Ownership not published"}</span>
                      {college.established_year && <span>Est. {college.established_year}</span>}
                      <span>
                        {college.display_review_count ?? college.review_count} reviews
                        {college.average_rating != null && ` · ${Number(college.average_rating).toFixed(1)} rating`}
                      </span>
                      <span>
                        {(college.display_view_count ?? college.profile_view_count ?? college.actual_view_count ?? 0).toLocaleString("en-IN")} views
                      </span>
                    </div>
                    <div className="at-card__actions">
                      <CollegeShortlistButton
                        institution={college}
                      />
                      <button
                        type="button"
                        aria-pressed={comparedColleges.some((item) => item.college_id === college.college_id)}
                        onClick={() => toggleCompare(college)}
                      >
                        {comparedColleges.some((item) => item.college_id === college.college_id) ? "Added to compare" : "Compare"}
                      </button>
                      <Link href={`${href}enquiry/`} onClick={() => recordDirectoryClick(college)}>Enquire now</Link>
                      <Link href={href} onClick={() => recordDirectoryClick(college)}>View details</Link>
                    </div>
                  </div>
                  {mapQuery && (
                    <DirectoryMapPreview
                      institutionName={college.college_name}
                      query={mapQuery}
                    />
                  )}
                </article>
              );
            })}
          </div>
          {!loading && !error && (
            <DirectoryLoadMore
              hasMore={hasMore && loadedListKey === listQueryKey}
              loading={loading}
              loadingMore={loadingMore}
              error={loadMoreError}
              onLoadMore={loadMore}
            />
          )}
        </section>
      </div>
      <div className="at-directory-blocks">
        {states.some((state) => state.status) && (
          <section aria-labelledby="college-states-heading">
            <p className="at-kicker">Explore by location</p>
            <h2 id="college-states-heading">Browse colleges by state</h2>
            <div className="at-directory-blocks__links">
              {[...states]
                .filter((state) => state.status && stateCollegeCount(state, category) > 0)
                .sort((left, right) => left.state_name.localeCompare(right.state_name))
                .map((state) => (
                  <Link
                    key={state.state_id}
                    href={collegeDirectoryPath(category, {
                      country: state.country_name,
                      state: toSeoSlug(state.slug || state.state_name),
                    })}
                  >
                    <span>{state.state_name}</span>
                    <small className="at-directory-blocks__count">
                      {stateCollegeCount(state, category).toLocaleString("en-IN")} colleges
                    </small>
                  </Link>
                ))}
            </div>
          </section>
        )}
        <section aria-labelledby="college-streams-heading">
          <p className="at-kicker">Explore by course</p>
          <h2 id="college-streams-heading">Browse college courses</h2>
          {courseFacets.map((course) => (
            <section className="at-course-facet" key={course.degree_type}>
              <h3>
                <Link href={collegeDirectoryPath(category, { course: course.degree_type })}>
                  {course.degree_type_display}
                </Link>
                <small>{course.college_count.toLocaleString("en-IN")} colleges</small>
              </h3>
            </section>
          ))}
          {facetsError && <p role="alert">{facetsError}</p>}
        </section>
      </div>
      <SchoolFaqList
        schoolName={title}
        city={locationSummary || "India"}
        description={`Common questions about ${title.toLowerCase()} and how to compare options${locationSummary ? ` in ${locationSummary}` : ""}.`}
        items={directoryFaqs}
      />
      {directoryFaqError && <p className="at-empty" role="alert">{directoryFaqError}</p>}
    </main>
  );
}
