"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { FormEvent, useEffect, useRef, useState } from "react";
import {
  colleges,
  fetchAllPages,
  geography,
  type CollegeDirectorySpecialization,
  type CollegeDirectoryCourse,
  type CollegeListItem,
  type CityListItem,
  type StateListItem,
} from "@/lib/api";
import {
  degreeTypesForCategory,
  entranceExamsForCategory,
  OWNERSHIP_TYPES,
} from "@/lib/college-constants";
import DirectoryPagination from "@/components/category/DirectoryPagination";

const ACCREDITATION_OPTIONS = ["AICTE", "UGC", "NAAC", "NBA", "NIRF", "University"];

export type DirectoryFilters = {
  state: string;
  city: string;
  search: string;
  course: string;
  specialization: string;
  ownership: string;
  affiliation: string;
  accreditation: string;
  entrance_exam: string;
  min_fee: string;
  max_fee: string;
  ordering: "college_name" | "-college_name" | "established_year" | "-established_year" | "-created_at";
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
};

const DEFAULT_FILTERS: DirectoryFilters = {
  state: "",
  city: "",
  search: "",
  course: "",
  specialization: "",
  ownership: "",
  affiliation: "",
  accreditation: "",
  entrance_exam: "",
  min_fee: "",
  max_fee: "",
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
    "state",
    "city",
    "search",
    "course",
    "specialization",
    "ownership",
    "affiliation",
    "accreditation",
    "entrance_exam",
    "min_fee",
    "max_fee",
  ] as const;
  for (const key of textKeys) {
    const value = params?.get(key);
    if (value !== null && value !== undefined) filters[key] = value;
  }
  const ordering = params?.get("ordering");
  if (ordering && ["college_name", "-college_name", "established_year", "-established_year", "-created_at"].includes(ordering)) {
    filters.ordering = ordering as DirectoryFilters["ordering"];
  }
  const page = Number(params?.get("page") || "");
  const pageSize = Number(params?.get("page_size") || "");
  if (Number.isInteger(page) && page > 0) filters.page = page;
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

function collegeProfilePath(college: CollegeListItem): string {
  if (college.categories.includes("ENGINEERING") && college.categories.includes("MANAGEMENT")) {
    return `/colleges/${college.slug}/`;
  }
  const category = college.categories.includes("MANAGEMENT")
    ? "management-colleges"
    : "engineering-colleges";
  return `/${category}/${college.slug}/`;
}

export default function CollegeDirectory({
  category,
  title,
  intro,
  emptyLabel,
  image,
  initialFilters,
}: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const searchQuery = searchParams.toString();
  const initial = filtersFrom(initialFilters, new URLSearchParams(searchQuery));
  const [states, setStates] = useState<StateListItem[]>([]);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [specializations, setSpecializations] = useState<CollegeDirectorySpecialization[]>([]);
  const [courseFacets, setCourseFacets] = useState<CollegeDirectoryCourse[]>([]);
  const [facetsError, setFacetsError] = useState("");
  const [rows, setRows] = useState<CollegeListItem[]>([]);
  const [filters, setFilters] = useState<DirectoryFilters>(initial);
  const [draft, setDraft] = useState<DirectoryFilters>(initial);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [sidebarScrolled, setSidebarScrolled] = useState(false);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [comparedColleges, setComparedColleges] = useState<CollegeListItem[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareMessage, setCompareMessage] = useState("");
  const firstUrlSync = useRef(true);
  const collegeCategory = category === "ENGINEERING" ? "ENGINEERING_COLLEGE" : "MANAGEMENT_COLLEGE";
  const courseOptions = courseFacets.length > 0
    ? courseFacets.map((course) => ({
        value: course.degree_type,
        label: course.degree_type_display,
      }))
    : degreeTypesForCategory(collegeCategory);
  const examOptions = entranceExamsForCategory(collegeCategory);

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
          setSpecializations(response.results);
          setCourseFacets(response.courses);
          setFacetsError("");
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setSpecializations([]);
          setCourseFacets([]);
          setFacetsError(reason instanceof Error ? reason.message : "Could not load specializations.");
        }
      });
    return () => {
      active = false;
    };
  }, [category]);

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
      firstUrlSync.current = false;
      return;
    }
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value && value !== DEFAULT_FILTERS[key as keyof DirectoryFilters]) {
        params.set(key, String(value));
      }
    });
    const query = params.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }, [filters, pathname, router]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    colleges.list({
      category,
      state: filters.state || undefined,
      city: filters.city || undefined,
      search: filters.search || undefined,
      course: filters.course || undefined,
      specialization: filters.specialization || undefined,
      ownership: filters.ownership || undefined,
      affiliation: filters.affiliation || undefined,
      accreditation: filters.accreditation || undefined,
      entrance_exam: filters.entrance_exam || undefined,
      min_fee: filters.min_fee || undefined,
      max_fee: filters.max_fee || undefined,
      ordering: filters.ordering,
      page: filters.page,
      page_size: filters.page_size,
    })
      .then((response) => {
        if (!active) return;
        setRows(response.results);
        setTotal(response.count ?? response.results.length);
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
  }, [category, filters]);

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

  const pageCount = Math.max(1, Math.ceil(total / filters.page_size));
  const hasActiveFilters = Object.entries(filters).some(
    ([key, value]) => key !== "page" && value !== DEFAULT_FILTERS[key as keyof DirectoryFilters],
  );
  const stateName = states.find((state) => state.state_id === filters.state)?.state_name;
  const cityName = cities.find((city) => city.city_id === filters.city)?.city_name;
  const chips = [
    ...(stateName ? [{ key: "state" as const, label: stateName }] : []),
    ...(cityName ? [{ key: "city" as const, label: cityName }] : []),
    ...([
      ["search", filters.search],
      ["course", filters.course],
      ["specialization", filters.specialization],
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
  const comparisonRows: { label: string; value: (college: CollegeListItem) => string }[] = [
    { label: "Location", value: (college) => [college.city_name, college.state_name].filter(Boolean).join(", ") || "Not published" },
    { label: "Ownership", value: (college) => college.ownership_display || "Not published" },
    { label: "Established", value: (college) => college.established_year ? String(college.established_year) : "Not published" },
    { label: "Rating", value: (college) => college.average_rating != null && college.review_count > 0
      ? `${Number(college.average_rating).toFixed(1)} (${college.review_count} reviews)`
      : "No published reviews" },
    { label: "Categories", value: (college) => college.categories.join(", ") || "Not published" },
  ];

  function toggleCompare(college: CollegeListItem) {
    setCompareMessage("");
    setCompareOpen(false);
    const alreadySelected = comparedColleges.some((item) => item.college_id === college.college_id);
    if (alreadySelected) {
      setComparedColleges((current) => current.filter((item) => item.college_id !== college.college_id));
    } else if (comparedColleges.length >= 4) {
      setCompareMessage("Compare up to four colleges at a time.");
    } else {
      setComparedColleges((current) => [...current, college]);
    }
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
            <span>{title}</span>
          </nav>
          <div className="at-college-directory__hero-content">
            <div className="at-college-directory__hero-copy">
              <p className="at-kicker">College discovery, made clearer</p>
              <h1>{title}</h1>
              <p>{intro}</p>
            </div>
            <div className="at-college-directory__hero-image">
              <Image src={image} alt="" width={900} height={600} priority />
              <span>Explore your next step</span>
            </div>
          </div>
        </div>
      </header>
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
            Specialization
            <select
              value={draft.specialization}
              onChange={(event) => setDraft({ ...draft, specialization: event.target.value })}
            >
              <option value="">Any specialization</option>
              {draft.specialization && !specializations.some((option) => option.name === draft.specialization) && (
                <option value={draft.specialization}>{draft.specialization}</option>
              )}
              {specializations.map((option) => (
                <option key={option.name} value={option.name}>
                  {option.name} ({option.college_count.toLocaleString("en-IN")})
                </option>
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
                <option value="-established_year">Established, newest</option>
                <option value="established_year">Established, oldest</option>
              </select>
            </label>
            <label>
              Results per page
              <select
                value={filters.page_size}
                onChange={(event) => setFilters({ ...filters, page_size: Number(event.target.value), page: 1 })}
              >
                {[12, 24, 48].map((size) => <option key={size} value={size}>{size}</option>)}
              </select>
            </label>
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
          {comparedColleges.length > 0 && (
            <section className="at-college-compare" aria-label="College comparison selection">
              <div className="at-college-compare__toolbar">
                <div>
                  <strong>Compare colleges ({comparedColleges.length}/4)</strong>
                  <p>{comparedColleges.length < 2 ? "Add one more college to compare side by side." : "Compare published details side by side."}</p>
                </div>
                <div className="at-college-compare__actions">
                  <button
                    type="button"
                    disabled={comparedColleges.length < 2}
                    onClick={() => setCompareOpen((open) => !open)}
                  >
                    {compareOpen ? "Hide comparison" : "Compare selected"}
                  </button>
                  <button type="button" onClick={() => { setComparedColleges([]); setCompareOpen(false); }}>
                    Clear
                  </button>
                </div>
              </div>
              <div className="at-college-compare__selected">
                {comparedColleges.map((college) => (
                  <button
                    key={college.college_id}
                    type="button"
                    onClick={() => toggleCompare(college)}
                    aria-label={`Remove ${college.college_name} from comparison`}
                  >
                    {college.college_name} ×
                  </button>
                ))}
              </div>
              {compareMessage && <p role="status">{compareMessage}</p>}
              {compareOpen && (
                <div className="at-college-compare__table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Details</th>
                        {comparedColleges.map((college) => <th scope="col" key={college.college_id}>{college.college_name}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {comparisonRows.map((row) => (
                        <tr key={row.label}>
                          <th scope="row">{row.label}</th>
                          {comparedColleges.map((college) => <td key={college.college_id}>{row.value(college)}</td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
          {error && <p className="at-empty" role="alert">{error}</p>}
          {!loading && !error && rows.length === 0 && <p className="at-empty">{emptyLabel}</p>}
          {loading && <p className="at-note" role="status">Finding colleges…</p>}
          <div className="at-listing__grid is-list">
            {rows.map((college) => {
              const href = collegeProfilePath(college);
              return (
                <article className="at-listing__card" key={college.college_id}>
                  <Link className="at-listing__media" href={href}>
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
                        <h2><Link href={href}>{college.college_name}</Link></h2>
                      </div>
                    </div>
                    <div className="at-listing__meta">
                      <span>{[college.city_name, college.state_name].filter(Boolean).join(", ") || "Location not published"}</span>
                      <span>{college.ownership_display || "Ownership not published"}</span>
                      {college.established_year && <span>Est. {college.established_year}</span>}
                      {college.average_rating != null && college.review_count > 0 && (
                        <span>{Number(college.average_rating).toFixed(1)} · {college.review_count} review{college.review_count === 1 ? "" : "s"}</span>
                      )}
                    </div>
                    <div className="at-card__actions">
                      <button
                        type="button"
                        aria-pressed={comparedColleges.some((item) => item.college_id === college.college_id)}
                        onClick={() => toggleCompare(college)}
                      >
                        {comparedColleges.some((item) => item.college_id === college.college_id) ? "Added to compare" : "Compare"}
                      </button>
                      <Link href={`${href}#contact`}>Enquire now</Link>
                      <Link href={href}>View details</Link>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
          {total > filters.page_size && (
            <DirectoryPagination
              currentPage={filters.page}
              pageCount={pageCount}
              onPageChange={(page) => setFilters({ ...filters, page })}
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
                    href={`${pathname}?state=${encodeURIComponent(state.state_id)}`}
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
          <p className="at-kicker">Explore by stream</p>
          <h2 id="college-streams-heading">Browse courses and specializations</h2>
          {courseFacets.map((course) => (
            <section className="at-course-facet" key={course.degree_type}>
              <h3>
                <Link href={`${pathname}?course=${encodeURIComponent(course.degree_type)}`}>
                  {course.degree_type_display}
                </Link>
                <small>{course.college_count.toLocaleString("en-IN")} colleges</small>
              </h3>
              <div className="at-directory-blocks__links">
                {course.specializations.slice(0, 4).map((specialization) => (
                  <Link
                    key={`${course.degree_type}-${specialization.name.toLocaleLowerCase()}`}
                    href={`${pathname}?course=${encodeURIComponent(course.degree_type)}&specialization=${encodeURIComponent(specialization.name)}`}
                  >
                    <span>{specialization.name}</span>
                    <small className="at-directory-blocks__count">
                      {specialization.college_count.toLocaleString("en-IN")} colleges
                    </small>
                  </Link>
                ))}
              </div>
            </section>
          ))}
          {facetsError && <p role="alert">{facetsError}</p>}
        </section>
      </div>
    </main>
  );
}
