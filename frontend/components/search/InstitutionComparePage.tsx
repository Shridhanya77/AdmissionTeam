"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowLeftRight,
  Building2,
  GraduationCap,
  MapPin,
  Search,
  Star,
  Trash2,
  X,
} from "lucide-react";
import {
  apiErrorMessage,
  colleges,
  schools,
  type CollegeDetail,
  type CollegeListItem,
  type SchoolDetail,
  type SchoolListItem,
} from "@/lib/api";
import { collegeProfilePath } from "@/lib/college-urls";
import { schoolListPath } from "@/lib/school-urls";
import { schoolTypeLabel } from "@/lib/seo-slugs";
import {
  MAX_COMPARED_INSTITUTIONS,
  useSearchExperience,
} from "@/lib/search-experience";
import { useToast } from "@/components/ui/Toast";

type InstitutionRef =
  | { type: "school"; item: SchoolListItem }
  | { type: "college"; item: CollegeListItem };

type InstitutionDetail = SchoolDetail | CollegeDetail;

function keyFor(institution: InstitutionRef) {
  return institution.type === "school"
    ? `school:${institution.item.school_id}`
    : `college:${institution.item.college_id}`;
}

function institutionName(institution: InstitutionRef) {
  return institution.type === "school"
    ? institution.item.school_name
    : institution.item.college_name;
}

function institutionLocation(institution: InstitutionRef) {
  return [institution.item.city_name, institution.item.state_name].filter(Boolean).join(", ");
}

function institutionHref(institution: InstitutionRef) {
  return institution.type === "school"
    ? schoolListPath(institution.item)
    : collegeProfilePath(institution.item.slug);
}

function institutionImage(institution: InstitutionRef) {
  if (institution.type === "school") {
    return institution.item.school_image_url || institution.item.school_logo_url || "";
  }
  return institution.item.cover_image_url || institution.item.logo_url || "";
}

function institutionLogo(institution: InstitutionRef) {
  return institution.type === "school"
    ? institution.item.school_logo_url || ""
    : institution.item.logo_url || "";
}

function institutionRating(institution: InstitutionRef, detail?: InstitutionDetail) {
  const rating = institution.type === "school"
    ? (detail as SchoolDetail | undefined)?.average_rating ?? institution.item.average_rating
    : (detail as CollegeDetail | undefined)?.average_rating ?? institution.item.average_rating;
  const reviews = institution.type === "school"
    ? (detail as SchoolDetail | undefined)?.review_count ?? institution.item.review_count
    : (detail as CollegeDetail | undefined)?.review_count ?? institution.item.review_count;
  return rating == null
    ? "Not Available"
    : `${rating.toFixed(1)} / 5${reviews ? ` · ${reviews} reviews` : ""}`;
}

function feeLabel(value: string | null | undefined) {
  if (!value) return "Not Available";
  const amount = Number(value);
  return Number.isFinite(amount) && amount > 0
    ? `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(amount)}`
    : "Not Available";
}

function valuesFor(
  institution: InstitutionRef,
  detail: InstitutionDetail | undefined,
  schoolAnnualFee?: string | null,
): Record<string, string> {
  const unavailable = "Not Available";
  if (institution.type === "school") {
    const school = detail as SchoolDetail | undefined;
    const facilities = school?.facilities_detail ?? [];
    const sports = facilities
      .filter((facility) => /sport|playground|gym|swimming|activity|arts|music/i.test(facility.facility_name))
      .map((facility) => facility.facility_name);
    const transport = facilities
      .filter((facility) => /transport|bus|vehicle|pick.?up/i.test(facility.facility_name))
      .map((facility) => facility.facility_name);
    const accommodation = facilities
      .filter((facility) => /hostel|accommodation|boarding|residential/i.test(facility.facility_name))
      .map((facility) => facility.facility_name);
    const admission = school?.admission_open === undefined
      ? unavailable
      : school.admission_open
        ? "Admissions open"
        : "Admissions closed";
    const admissionResources = school?.admission_resources_detail
      .map((resource) => [
        resource.title,
        resource.description,
        resource.resource_type === "BROCHURE" ? "Admission brochure" : "Required document",
      ].filter(Boolean).join(" — "))
      .filter(Boolean) ?? [];
    const typeLabel = institution.item.school_types_detail
      .map((type) => schoolTypeLabel(type.type_code, type.slug, type.type_name))
      .filter(Boolean)
      .join(", ");
    const programmes = school?.grades_offered_detail
      .map((grade) => grade.grade_name)
      .filter(Boolean)
      .join(", ");
    const hostel = school?.boarding_profile?.hostel_available === true
      ? school.boarding_profile.accommodation_notes || "Available"
      : school?.boarding_profile?.hostel_available === false
        ? "Not available"
        : accommodation.join(", ") || unavailable;
    return {
      "Institution Name": institution.item.school_name,
      "Institution Type": typeLabel || "School",
      Location: institutionLocation(institution) || unavailable,
      Rating: school?.average_rating == null
        ? institutionRating(institution)
        : `${school.average_rating.toFixed(1)} / 5${school.review_count ? ` · ${school.review_count} reviews` : ""}`,
      "Annual Fees": feeLabel(schoolAnnualFee ?? institution.item.annual_fee),
      "Courses / Programmes": programmes || institution.item.grades_range || unavailable,
      Facilities: facilities.map((facility) => facility.facility_name).join(", ") || unavailable,
      Sports: sports.join(", ") || unavailable,
      "Hostel / Accommodation": hostel,
      Transportation: transport.join(", ") || unavailable,
      "Admission Information": [
        admission,
        ...admissionResources,
      ].filter((value) => value !== unavailable).join(" · ") || unavailable,
    };
  }

  const college = detail as CollegeDetail | undefined;
  const programmes = college?.programs ?? [];
  const fees = programmes
    .map((program) => Number(program.annual_tuition_fee))
    .filter((amount) => Number.isFinite(amount) && amount > 0);
  const facilities = college?.facilities ?? [];
  const sports = facilities
    .filter((facility) => /sport|playground|gym|swimming|activity/i.test(facility.facility_name))
    .map((facility) => facility.facility_name);
  const transport = facilities
    .filter((facility) => /transport|bus|vehicle|pick.?up/i.test(facility.facility_name))
    .map((facility) => facility.facility_name);
  const accommodation = facilities
    .filter((facility) => /hostel|accommodation|boarding|residential/i.test(facility.facility_name))
    .map((facility) => facility.facility_name);
  const hostel = college?.detail?.hostel_available === true
    ? "Available"
    : college?.detail?.hostel_available === false
      ? "Not available"
      : accommodation.join(", ") || unavailable;
  const annualFees = fees.length
    ? `${feeLabel(String(Math.min(...fees)))}${Math.min(...fees) !== Math.max(...fees) ? ` – ${feeLabel(String(Math.max(...fees)))}` : ""} / year`
    : unavailable;
  const admissionDetails = programmes
    .flatMap((program) => [
      ...program.entrance_exams,
      program.eligibility_criteria,
    ])
    .map((value) => value.trim())
    .filter(Boolean);
  const rating = college?.average_rating ?? institution.item.average_rating;
  const reviewCount = college?.review_count ?? institution.item.review_count;
  const categories = institution.item.categories
    .map((category) => category === "ENGINEERING" ? "Engineering" : "Management")
    .join(" · ");

  return {
    "Institution Name": institution.item.college_name,
    "Institution Type": categories ? `${categories} College` : "College",
    Location: institutionLocation(institution) || unavailable,
    Rating: rating == null
      ? "Not Available"
      : `${rating.toFixed(1)} / 5${reviewCount ? ` · ${reviewCount} reviews` : ""}`,
    "Annual Fees": annualFees,
    "Courses / Programmes": programmes.map((program) => program.program_name).filter(Boolean).join(", ") || unavailable,
    Facilities: facilities.map((facility) => facility.facility_name).join(", ") || unavailable,
    Sports: sports.join(", ") || unavailable,
    "Hostel / Accommodation": hostel,
    Transportation: transport.join(", ") || unavailable,
    "Admission Information": admissionDetails.join(" · ") || unavailable,
  };
}

export default function InstitutionComparePage() {
  const {
    comparedSchools,
    comparedColleges,
    hydrated,
    storageError,
    limitReached,
    toggleSchool,
    toggleCollege,
    removeSchool,
    removeCollege,
    clearAllComparisons,
  } = useSearchExperience();
  const { toast } = useToast();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<InstitutionRef[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [details, setDetails] = useState<Record<string, InstitutionDetail>>({});
  const [schoolFees, setSchoolFees] = useState<Record<string, string | null>>({});
  const [detailErrors, setDetailErrors] = useState<Record<string, string>>({});
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [clearing, setClearing] = useState(false);

  const selected: InstitutionRef[] = useMemo(() => [
    ...comparedSchools.map((item) => ({ type: "school" as const, item })),
    ...comparedColleges.map((item) => ({ type: "college" as const, item })),
  ], [comparedSchools, comparedColleges]);

  useEffect(() => {
    let active = true;
    if (selected.length === 0) {
      setDetails({});
      setSchoolFees({});
      setDetailErrors({});
      setDetailsLoading(false);
      return;
    }

    setDetailsLoading(true);
    setDetailErrors({});
    void Promise.all(selected.map(async (institution) => {
      const key = keyFor(institution);
      try {
        if (institution.type === "school") {
          const [detail, summaryPage] = await Promise.all([
            schools.bySlug(institution.item.slug),
            schools.list({ search: institution.item.school_name, page_size: 100, status: true })
              .catch(() => null),
          ]);
          const summary = summaryPage?.results.find(
            (row) => row.school_id === institution.item.school_id,
          );
          return { key, detail, annualFee: summary?.annual_fee ?? null, error: null };
        }
        const detail = await colleges.bySlug(institution.item.slug);
        return { key, detail, annualFee: null, error: null };
      } catch (reason) {
        return { key, detail: null, annualFee: null, error: apiErrorMessage(reason) };
      }
    })).then((rows) => {
      if (!active) return;
      setDetails(Object.fromEntries(rows.flatMap((row) =>
        row.detail ? [[row.key, row.detail]] : [],
      )));
      setSchoolFees(Object.fromEntries(rows.flatMap((row) =>
        row.annualFee != null ? [[row.key, row.annualFee]] : [],
      )));
      setDetailErrors(Object.fromEntries(rows.flatMap((row) =>
        row.error ? [[row.key, row.error]] : [],
      )));
      setDetailsLoading(false);
    });

    return () => {
      active = false;
    };
  }, [selected]);

  useEffect(() => {
    let active = true;
    const term = query.trim();
    if (term.length < 2) {
      setResults([]);
      setSearchError(null);
      setSearching(false);
      return;
    }

    const timeout = window.setTimeout(() => {
      setSearching(true);
      setSearchError(null);
      void Promise.allSettled([
        schools.list({ search: term, page_size: 8, status: true }),
        colleges.list({ category: "ENGINEERING", search: term, page_size: 8 }),
        colleges.list({ category: "MANAGEMENT", search: term, page_size: 8 }),
      ]).then(async ([schoolResult, engineeringResult, managementResult]) => {
        if (!active) return;
        const failures: string[] = [];
        const found: InstitutionRef[] = [];
        if (schoolResult.status === "fulfilled") {
          found.push(...schoolResult.value.results.map((item) => ({ type: "school" as const, item })));
        } else {
          failures.push(apiErrorMessage(schoolResult.reason));
        }
        for (const result of [engineeringResult, managementResult]) {
          if (result.status === "fulfilled") {
            found.push(...result.value.results.map((item) => ({ type: "college" as const, item })));
          } else {
            failures.push(apiErrorMessage(result.reason));
          }
        }
        const unique = new Map(found.map((item) => [keyFor(item), item]));
        if (unique.size === 0 && failures.length) {
          setSearchError(`Institution search failed: ${failures.join(" ")}`);
          setResults([]);
        } else {
          setSearchError(failures.length ? `Some results could not be loaded. ${failures.join(" ")}` : null);
          setResults([...unique.values()]);
        }
        setSearching(false);
      });
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timeout);
    };
  }, [query]);

  function add(institution: InstitutionRef) {
    if (selected.length >= MAX_COMPARED_INSTITUTIONS) {
      toast(`Compare up to ${MAX_COMPARED_INSTITUTIONS} institutions at a time.`, "warn");
      return;
    }
    if (institution.type === "school") toggleSchool(institution.item);
    else toggleCollege(institution.item);
    toast(`${institutionName(institution)} added to comparison.`, "success");
  }

  function remove(institution: InstitutionRef) {
    if (institution.type === "school") removeSchool(institution.item.school_id);
    else removeCollege(institution.item.college_id);
  }

  function clear() {
    setClearing(true);
    clearAllComparisons();
    window.setTimeout(() => setClearing(false), 200);
  }

  if (!hydrated) {
    return <main className="at-compare-page"><p role="status">Restoring your comparison…</p></main>;
  }

  const comparisonRows = [
    "Institution Name",
    "Institution Type",
    "Location",
    "Rating",
    "Annual Fees",
    "Courses / Programmes",
    "Facilities",
    "Sports",
    "Hostel / Accommodation",
    "Transportation",
    "Admission Information",
  ];

  return (
    <main className="at-compare-page">
      <Link className="at-compare-page__back" href="/schools/">
        <ArrowLeft size={16} /> Explore institutions
      </Link>
      <header className="at-compare-hero">
        <div>
          <span className="at-compare-hero__eyebrow"><ArrowLeftRight size={16} /> Compare with ease</span>
          <h1>Compare Institutions<br />Side by Side</h1>
          <p>Make an informed choice using details published by each institution.</p>
        </div>
        <div className="at-compare-hero__actions">
          <span>{selected.length} of {MAX_COMPARED_INSTITUTIONS} selected</span>
          <button type="button" onClick={clear} disabled={!selected.length || clearing}>
            <Trash2 size={15} /> Clear all
          </button>
        </div>
      </header>

      {storageError && <p className="at-compare-alert" role="alert">{storageError}</p>}
      {limitReached && <p className="at-compare-alert" role="status">Compare up to {MAX_COMPARED_INSTITUTIONS} institutions at a time.</p>}

      <section className="at-compare-search" aria-labelledby="at-compare-search-heading">
        <div>
          <h2 id="at-compare-search-heading">Add an institution</h2>
          <p>Search published schools and colleges. Results come from the AdmissionTeam directory.</p>
        </div>
        <label>
          <Search size={18} aria-hidden="true" />
          <span className="sr-only">Search institutions to compare</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search schools and colleges"
            autoComplete="off"
          />
        </label>
        {searchError && <p className="at-compare-alert" role="alert">{searchError}</p>}
        {searching && <p className="at-compare-search__status" role="status">Searching published institutions…</p>}
        {results.length > 0 && (
          <ul className="at-compare-search__results">
            {results.map((institution) => {
              const key = keyFor(institution);
              const alreadySelected = selected.some((item) => keyFor(item) === key);
              const image = institutionImage(institution);
              return (
                <li key={key}>
                  <span className="at-compare-search__logo">
                    {image
                      ? <Image src={image} alt="" width={46} height={46} unoptimized />
                      : <GraduationCap size={21} />}
                  </span>
                  <span>
                    <strong>{institutionName(institution)}</strong>
                    <small>{institution.type === "school" ? "School" : "College"} · {institutionLocation(institution) || "Location not published"}</small>
                  </span>
                  <button
                    type="button"
                    disabled={alreadySelected || selected.length >= MAX_COMPARED_INSTITUTIONS}
                    onClick={() => add(institution)}
                  >
                    {alreadySelected ? "Added" : "Add"}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {selected.length === 0 ? (
        <section className="at-compare-empty">
          <span><Building2 size={28} /></span>
          <h2>Start your comparison</h2>
          <p>Add schools or colleges above, or shortlist institutions while browsing their directory profiles.</p>
          <div>
            <Link href="/schools/">Explore schools</Link>
            <Link href="/colleges/">Explore colleges</Link>
          </div>
        </section>
      ) : (
        <section className="at-compare-results" aria-labelledby="at-compare-results-heading">
          <div className="at-compare-results__heading">
            <div>
              <span>Published profile information</span>
              <h2 id="at-compare-results-heading">Your side-by-side comparison</h2>
            </div>
            {selected.length > 1 && <span className="at-compare-results__vs">VS</span>}
          </div>
          <div className="at-compare-institutions">
            {selected.map((institution) => {
              const key = keyFor(institution);
              const image = institutionImage(institution);
              const logo = institutionLogo(institution);
              return (
                <article className="at-compare-institution" key={key}>
                  <Link className="at-compare-institution__cover" href={institutionHref(institution)}>
                    {image
                      ? <Image src={image} alt="" fill sizes="(max-width: 700px) 90vw, 430px" unoptimized />
                      : <span><Building2 size={34} /></span>}
                  </Link>
                  <div className="at-compare-institution__identity">
                    <span className="at-compare-institution__logo">
                      {logo
                        ? <Image src={logo} alt="" width={48} height={48} unoptimized />
                        : <GraduationCap size={22} />}
                    </span>
                    <div>
                      <span>{institution.type === "school" ? "School" : "College"}</span>
                      <h3>{institutionName(institution)}</h3>
                    </div>
                    <button
                      type="button"
                      onClick={() => remove(institution)}
                      aria-label={`Remove ${institutionName(institution)} from comparison`}
                    >
                      <X size={16} />
                    </button>
                  </div>
                  <p className="at-compare-institution__location">
                    <MapPin size={14} /> {institutionLocation(institution) || "Not Available"}
                  </p>
                  <p className="at-compare-institution__rating">
                    <Star size={15} fill="currentColor" />
                    {institutionRating(institution, details[key])}
                  </p>
                  <Link className="at-compare-institution__details" href={institutionHref(institution)}>
                    View details
                  </Link>
                </article>
              );
            })}
          </div>

          <div className="at-compare-table-wrap">
            <table className="at-compare-table">
              <thead>
                <tr>
                  <th scope="col">Comparison</th>
                  {selected.map((institution) => <th scope="col" key={keyFor(institution)}>{institutionName(institution)}</th>)}
                </tr>
              </thead>
              <tbody>
                {comparisonRows.map((label) => (
                  <tr key={label}>
                    <th scope="row">{label}</th>
                    {selected.map((institution) => {
                      const key = keyFor(institution);
                      const values = valuesFor(institution, details[key], schoolFees[key]);
                      const hasListData = label === "Institution Name"
                        || label === "Institution Type"
                        || label === "Location"
                        || label === "Rating"
                        || (institution.type === "school" && label === "Annual Fees");
                      return (
                        <td key={key}>
                          {detailsLoading && !details[key] && !hasListData
                            ? "Loading…"
                            : detailErrors[key]
                            ? label === "Institution Name" || label === "Location" || label === "Rating" || label === "Institution Type"
                              ? values[label]
                              : "Not Available"
                            : values[label]}
                          {detailErrors[key] && label === "Courses / Programmes" && (
                            <span className="at-compare-table__error"> Profile details unavailable.</span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
