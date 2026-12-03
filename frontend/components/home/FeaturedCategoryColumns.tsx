"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  apiErrorMessage,
  colleges,
  schools,
  type CollegeListItem,
  type SchoolListItem,
} from "@/lib/api";
import { degreeTypesForCategory } from "@/lib/college-constants";
import { schoolCoverImageUrl } from "@/lib/school-media";
import { placeListingPath, schoolListPath } from "@/lib/school-urls";

type Category = "BOARDING_SCHOOL" | "ENGINEERING_COLLEGE" | "MANAGEMENT_COLLEGE";
type Mode = "listed" | "rated" | "reviewed";

type Props = {
  category: Category;
  title: string;
  intro: string;
  viewAllHref: string;
  viewAllLabel?: string;
  headingId: string;
};

type DiscoverInstitution = {
  id: string;
  name: string;
  href: string;
  cityId: string;
  city: string;
  state: string;
  countrySlug: string;
  stateSlug: string;
  citySlug: string;
  logo: string;
  photo: string;
  categoryLabel: string;
  rating: number | null;
  reviewCount: number;
  featured: boolean;
  verified: boolean;
};

type CityColumn = {
  city: string;
  href: string;
  items: DiscoverInstitution[];
};

function schoolItem(school: SchoolListItem): DiscoverInstitution {
  const rating = Number(school.average_rating);
  return {
    id: school.school_id,
    name: school.school_name,
    href: schoolListPath(school),
    cityId: school.city_id,
    city: school.city_name?.trim() || "Location not published",
    state: school.state_name || "",
    countrySlug: school.country_slug,
    stateSlug: school.state_slug,
    citySlug: school.city_slug,
    logo: school.school_logo_url || "",
    photo: schoolCoverImageUrl(school),
    categoryLabel: school.institution_category_display || school.school_type_name || school.board_name || "",
    rating: Number.isFinite(rating) && rating > 0 ? rating : null,
    reviewCount: school.review_count || 0,
    featured: school.is_featured,
    verified: /verified/i.test(school.verification_status),
  };
}

function collegeItem(college: CollegeListItem): DiscoverInstitution {
  const rating = Number(college.average_rating);
  const href = college.categories.includes("ENGINEERING") && college.categories.includes("MANAGEMENT")
    ? `/colleges/${college.slug}/`
    : college.categories.includes("MANAGEMENT")
      ? `/management-colleges/${college.slug}/`
      : `/engineering-colleges/${college.slug}/`;
  return {
    id: college.college_id,
    name: college.college_name,
    href,
    cityId: college.city_id,
    city: college.city_name?.trim() || "Location not published",
    state: college.state_name || "",
    countrySlug: "",
    stateSlug: "",
    citySlug: "",
    logo: college.logo_url || "",
    photo: college.cover_image_url || "",
    categoryLabel: college.categories.join(" · "),
    rating: Number.isFinite(rating) && rating > 0 ? rating : null,
    reviewCount: college.review_count || 0,
    featured: false,
    verified: /verified/i.test(college.verification_status),
  };
}

export default function FeaturedCategoryColumns({
  category,
  title,
  intro,
  viewAllHref,
  viewAllLabel = "View all",
  headingId,
}: Props) {
  const isBoarding = category === "BOARDING_SCHOOL";
  const collegeCategory = category === "ENGINEERING_COLLEGE" ? "ENGINEERING" : "MANAGEMENT";
  const courseOptions = useMemo(
    () => (isBoarding
      ? []
      : degreeTypesForCategory(category === "ENGINEERING_COLLEGE" ? "ENGINEERING_COLLEGE" : "MANAGEMENT_COLLEGE")),
    [category, isBoarding],
  );
  const [mode, setMode] = useState<Mode>("listed");
  const [course, setCourse] = useState("");
  const [rows, setRows] = useState<DiscoverInstitution[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    const request = isBoarding
      ? schools.list({
          institution_category: "BOARDING_SCHOOL",
          status: true,
          is_featured: mode === "listed" ? true : undefined,
          page_size: 48,
          ordering: mode === "rated" ? "-average_rating" : mode === "reviewed" ? "-review_count" : "-is_featured",
        }).then((page) => page.results.map(schoolItem))
      : colleges.list({
          category: collegeCategory,
          course: course || undefined,
          page_size: 48,
          ordering: mode === "rated" ? "-average_rating" : mode === "reviewed" ? "-review_count" : "-created_at",
        }).then((page) => page.results.map(collegeItem));

    request
      .then((items) => {
        if (!cancelled) {
          setRows(mode === "reviewed" ? items.filter((item) => item.reviewCount > 0) : items);
        }
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(apiErrorMessage(reason));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [category, collegeCategory, course, isBoarding, mode]);

  const columns = useMemo<CityColumn[]>(() => {
    const groups = new Map<string, { sample: DiscoverInstitution; items: DiscoverInstitution[] }>();
    rows.forEach((institution) => {
      const key = institution.cityId || institution.city;
      const group = groups.get(key) ?? { sample: institution, items: [] };
      if (group.items.length < 5) group.items.push(institution);
      groups.set(key, group);
    });
    return [...groups.entries()]
      .sort((left, right) => right[1].items.length - left[1].items.length || left[1].sample.city.localeCompare(right[1].sample.city))
      .slice(0, 4)
      .map(([, group]) => ({
        city: group.sample.city,
        items: group.items,
        href: isBoarding
          ? placeListingPath({
              countrySlug: group.sample.countrySlug,
              stateSlug: group.sample.stateSlug,
              citySlug: group.sample.citySlug,
              category: "residential-school",
            })
          : `${category === "ENGINEERING_COLLEGE" ? "/engineering-colleges/" : "/management-colleges/"}?city=${encodeURIComponent(group.sample.cityId)}`,
      }));
  }, [category, isBoarding, rows]);

  const tabs: { value: Mode; label: string }[] = [
    { value: "listed", label: isBoarding ? "Featured" : "Recently Added" },
    { value: "rated", label: "Top Ranked" },
    { value: "reviewed", label: "Most Reviewed" },
  ];

  return (
    <section className="ed-wrap ed-citycols" id={headingId} aria-labelledby={`${headingId}-title`}>
      <div className="ed-section-head">
        <div>
          <h2 id={`${headingId}-title`}>{title}</h2>
          <p>{intro}</p>
        </div>
        <Link className="ed-text-link" href={viewAllHref}>{viewAllLabel}</Link>
      </div>

      <div className="ed-citycols__controls">
        <div className="ed-citycols__modes" role="group" aria-label="Sort institutions">
          {tabs.map((tab) => (
            <button
              key={tab.value}
              type="button"
              className={mode === tab.value ? "is-active" : ""}
              aria-pressed={mode === tab.value}
              onClick={() => setMode(tab.value)}
            >
              {tab.label}
            </button>
          ))}
        </div>
        {!isBoarding && (
          <label className="ed-citycols__course-select">
            Course
            <select value={course} onChange={(event) => setCourse(event.target.value)}>
              <option value="">All courses</option>
              {courseOptions.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          </label>
        )}
      </div>

      {isBoarding && mode === "listed" && (
        <div className="ed-featured-intro">
          <h3>Our featured boarding schools</h3>
          <p>Published schools currently highlighted in the AdmissionTeam directory.</p>
        </div>
      )}
      {loading && <p className="ed-note">Loading published institutions…</p>}
      {error && <p className="ed-empty" role="alert">{error}</p>}
      {!loading && !error && rows.length === 0 && (
        <p className="ed-empty">
          {mode === "listed" && isBoarding
            ? "No boarding schools are featured at the moment."
            : mode === "reviewed"
              ? "No published reviews are available for this category yet."
              : "Published institutions in this category will appear here when available."}
        </p>
      )}

      {!loading && !error && rows.length > 0 && isBoarding && mode === "listed" ? (
        <div className="ed-partner-grid" aria-label="Featured boarding schools">
          {rows.slice(0, 8).map((institution) => (
            <Link className="ed-partner-card" href={institution.href} key={institution.id}>
              <span className="ed-partner-card__logo">
                {institution.logo
                  ? <Image src={institution.logo} alt="" width={58} height={58} unoptimized />
                  : <span aria-hidden="true">{institution.name.slice(0, 1)}</span>}
              </span>
              <strong>{institution.name}</strong>
              <small>{[institution.city, institution.state].filter(Boolean).join(", ")}</small>
              <span className="ed-partner-card__badge">Featured</span>
            </Link>
          ))}
        </div>
      ) : !loading && !error && rows.length > 0 && mode === "reviewed" ? (
        <div className="ed-review-rankings" aria-label="Most reviewed institutions">
          {rows.slice(0, 12).map((institution, index) => (
            <Link className="ed-review-ranking" href={institution.href} key={institution.id}>
              <span className="ed-review-ranking__rank">{String(index + 1).padStart(2, "0")}</span>
              <span className="ed-review-ranking__logo">
                {institution.logo
                  ? <Image src={institution.logo} alt="" width={54} height={54} unoptimized />
                  : <span aria-hidden="true">{institution.name.slice(0, 1)}</span>}
              </span>
              <span className="ed-review-ranking__identity">
                <strong>{institution.name}</strong>
                <small>{[institution.city, institution.state].filter(Boolean).join(", ")}</small>
                {institution.categoryLabel && <small>{institution.categoryLabel}</small>}
              </span>
              <span className="ed-review-ranking__score">
                {institution.rating != null && <strong><span aria-hidden="true">★</span> {institution.rating.toFixed(1)}</strong>}
                <small>{institution.reviewCount} reviews</small>
              </span>
              <span className="ed-review-ranking__arrow" aria-hidden="true">→</span>
            </Link>
          ))}
        </div>
      ) : !loading && !error && rows.length > 0 ? (
        <div className="ed-citycols__grid">
          {columns.map((column) => (
            <article key={column.city}>
              <header className="ed-citycols__col-head">
                <h3>{column.city}</h3>
                <Link className="ed-citycols__seeall" href={column.href}>See all</Link>
              </header>
              <ul>
                {column.items.map((institution, index) => (
                  <li key={institution.id}>
                    <Link href={institution.href}>
                      <span className="ed-citycols__rank" aria-label={`Rank ${index + 1}`}>{index + 1}</span>
                      {institution.photo
                        ? <Image src={institution.photo} alt="" width={54} height={54} unoptimized />
                        : <span className="ed-citycols__mark" aria-hidden>{institution.name.slice(0, 1)}</span>}
                      <span>
                        <strong>{institution.name}</strong>
                        <small>{[institution.city, institution.state].filter(Boolean).join(", ")}</small>
                        {institution.categoryLabel && <small>{institution.categoryLabel}</small>}
                        {institution.rating != null && (
                          <small>★ {institution.rating.toFixed(1)} · {institution.reviewCount} reviews</small>
                        )}
                        {institution.verified && <em>Verified</em>}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      ) : null}
    </section>
  );
}
