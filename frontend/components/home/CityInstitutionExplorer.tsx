"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  apiErrorMessage,
  colleges,
  schools,
  type CollegeListItem,
  type SchoolListItem,
} from "@/lib/api";
import { schoolCoverImageUrl } from "@/lib/school-media";
import { schoolListPath } from "@/lib/school-urls";
import { collegeDirectoryPath, collegeProfilePath } from "@/lib/college-urls";

type InstitutionType = "schools" | "colleges";
type Ranking = "top-rated" | "popular" | "top-choice";
type ExplorerItem = {
  id: string;
  name: string;
  href: string;
  logo: string;
  cover: string;
  location: string;
  description: string;
  rating: number | null;
  reviews: number;
  shortlistCount: number;
  popularScore: number;
  kind: InstitutionType;
};

const RANKINGS: { value: Ranking; label: string; caption: string }[] = [
  { value: "top-rated", label: "Top Rated", caption: "Published user ratings and reviews" },
  { value: "popular", label: "Popular", caption: "Recent views, search clicks, saves, and enquiries" },
  { value: "top-choice", label: "Top Choice", caption: "Most currently shortlisted" },
];

function toSchoolItem(school: SchoolListItem): ExplorerItem {
  const rating = Number(school.average_rating);
  return {
    id: school.school_id,
    name: school.school_name,
    href: schoolListPath(school),
    logo: school.school_logo_url || "",
    cover: schoolCoverImageUrl(school),
    location: [school.city_name, school.state_name].filter(Boolean).join(", "),
    description: school.board_name || school.school_type_name || "Boarding school",
    rating: Number.isFinite(rating) && rating > 0 ? rating : null,
    reviews: school.review_count || 0,
    shortlistCount: school.shortlist_count || 0,
    popularScore: 0,
    kind: "schools",
  };
}

function collegePath(college: CollegeListItem) {
  return collegeProfilePath(college.slug);
}

function toCollegeItem(college: CollegeListItem): ExplorerItem {
  const rating = Number(college.average_rating);
  return {
    id: college.college_id,
    name: college.college_name,
    href: collegePath(college),
    logo: college.logo_url || "",
    cover: college.cover_image_url || "",
    location: [college.city_name, college.state_name].filter(Boolean).join(", "),
    description: college.categories.join(" · "),
    rating: Number.isFinite(rating) && rating > 0 ? rating : null,
    reviews: college.review_count || 0,
    shortlistCount: college.shortlist_count || 0,
    popularScore: college.popular_score || 0,
    kind: "colleges",
  };
}

function ExplorerLogo({ item, className }: { item: ExplorerItem; className: string }) {
  return (
    <span className={className}>
      {item.logo
        ? <Image src={item.logo} alt="" width={64} height={64} unoptimized />
        : <span aria-hidden="true">{item.name.slice(0, 1)}</span>}
    </span>
  );
}

function ExplorerCover({ item, className }: { item: ExplorerItem; className: string }) {
  return (
    <span className={className}>
      {item.cover
        ? <Image src={item.cover} alt="" fill sizes="(max-width: 760px) 100vw, 36vw" unoptimized />
        : <span className="ed-city-explorer__cover-fallback" aria-hidden="true" />}
    </span>
  );
}

function RankingMetric({ item, ranking }: { item: ExplorerItem; ranking: Ranking }) {
  if (ranking === "top-rated" && item.rating !== null) {
    return <><strong>★ {item.rating.toFixed(1)}</strong><small>{item.reviews} review{item.reviews === 1 ? "" : "s"}</small></>;
  }
  if (ranking === "top-choice") {
    return <><strong>{item.shortlistCount.toLocaleString("en-IN")}</strong><small>shortlists</small></>;
  }
  return <><strong>{item.popularScore > 0 ? item.popularScore.toLocaleString("en-IN") : "Trending"}</strong><small>popular</small></>;
}

function recordClick(item: ExplorerItem, ranking: Ranking) {
  if (item.kind === "schools") {
    schools.trackEngagement(item.id, "LISTING_CLICK")
      .catch((reason: unknown) => console.error("Could not record this school directory click.", reason));
  } else {
    colleges.trackEngagement(
      item.id,
      ranking === "popular" ? "SEARCH_RESULT_CLICK" : "LISTING_CLICK",
    ).catch((reason: unknown) => console.error("Could not record this college directory click.", reason));
  }
}

export default function CityInstitutionExplorer() {
  const [institutionType, setInstitutionType] = useState<InstitutionType>("schools");
  const [ranking, setRanking] = useState<Ranking>("top-rated");
  const [rows, setRows] = useState<ExplorerItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    const request = institutionType === "schools"
      ? ranking === "popular"
        ? schools.popular({
            institution_category: "BOARDING_SCHOOL",
            status: true,
            page_size: 12,
          }).then((items) => items.map(toSchoolItem))
        : schools.list({
            institution_category: "BOARDING_SCHOOL",
            status: true,
            page_size: 12,
            ordering: ranking === "top-rated" ? "-average_rating" : "-shortlist_count",
          }).then((page) => page.results.map(toSchoolItem))
      : Promise.all(
          (["ENGINEERING", "MANAGEMENT"] as const).map((category) =>
            colleges.list({
              category,
              page_size: 12,
              ordering: ranking === "top-rated"
                ? "-average_rating"
                : ranking === "popular"
                  ? "-popular_score"
                  : "-shortlist_count",
            }),
          ),
        ).then((pages) => pages
          .flatMap((page) => page.results.map(toCollegeItem))
          .sort((left, right) => ranking === "top-rated"
            ? (right.rating ?? 0) - (left.rating ?? 0)
            : ranking === "popular"
              ? right.popularScore - left.popularScore
              : right.shortlistCount - left.shortlistCount));

    request
      .then((items) => {
        if (!cancelled) {
          setRows(ranking === "top-rated" ? items.filter((item) => item.reviews > 0) : items);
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
  }, [institutionType, ranking]);

  const heading = institutionType === "schools" ? "Boarding schools across India" : "Colleges across India";
  const categoryHref = institutionType === "schools" ? "/schools/" : collegeDirectoryPath();
  const rankingLabel = RANKINGS.find((item) => item.value === ranking)?.label ?? "Top Rated";
  const spotlight = rows[0];
  const sideItems = rows.slice(1, 3);
  const lowerItems = rows.slice(3, 6);

  return (
    <section className="ed-wrap ed-city-explorer" aria-labelledby="city-explorer-heading">
      <header className="ed-city-explorer__head">
        <div>
          <p className="ed-kicker">Spotlight · {rankingLabel}</p>
          <h2 id="city-explorer-heading">{heading}</h2>
          <p>Discover institutions by category and ranking, then explore their published profiles.</p>
        </div>
        <Link className="ed-text-link" href={categoryHref}>
          Browse directory <span aria-hidden="true">→</span>
        </Link>
      </header>

      <div className="ed-city-explorer__switch" role="group" aria-label="Choose schools or colleges">
        <button
          type="button"
          aria-pressed={institutionType === "schools"}
          className={institutionType === "schools" ? "is-active" : ""}
          onClick={() => setInstitutionType("schools")}
        >
          Boarding schools
        </button>
        <button
          type="button"
          aria-pressed={institutionType === "colleges"}
          className={institutionType === "colleges" ? "is-active" : ""}
          onClick={() => setInstitutionType("colleges")}
        >
          Colleges
        </button>
      </div>

      <div className="ed-city-explorer__rankings" role="group" aria-label="Rank institutions">
        {RANKINGS.map((item) => (
          <button
            key={item.value}
            type="button"
            className={ranking === item.value ? "is-active" : ""}
            aria-pressed={ranking === item.value}
            onClick={() => setRanking(item.value)}
          >
            <strong>{item.label}</strong>
            <span>{item.caption}</span>
          </button>
        ))}
      </div>

      {loading && <p className="ed-note" role="status">Finding published institutions…</p>}
      {error && <p className="ed-empty" role="alert">{error}</p>}
      {!loading && !error && rows.length === 0 && (
        <p className="ed-empty">
          {ranking === "top-rated"
            ? "No published reviews are available for this selection yet."
            : "No published institutions are available for this selection yet."}
        </p>
      )}
      {!loading && !error && rows.length > 0 && (
        <div className={`ed-city-explorer__showcase${sideItems.length ? "" : " ed-city-explorer__showcase--single"}`} aria-label={`${rankingLabel} ${institutionType}`}>
          {spotlight && (
            <Link
              className="ed-city-explorer__spotlight"
              href={spotlight.href}
              onClick={() => recordClick(spotlight, ranking)}
            >
              <ExplorerCover item={spotlight} className="ed-city-explorer__spotlight-cover" />
              <span className="ed-city-explorer__spotlight-copy">
                <span className="ed-city-explorer__spotlight-logo"><ExplorerLogo item={spotlight} className="ed-city-explorer__logo" /></span>
                <small className="ed-city-explorer__eyebrow">{spotlight.description}</small>
                <strong>{spotlight.name}</strong>
                <span>{spotlight.location || "Across India"}</span>
                <span className="ed-city-explorer__spotlight-metric"><RankingMetric item={spotlight} ranking={ranking} /></span>
                <span className="ed-city-explorer__view-link">View institution <span aria-hidden="true">→</span></span>
              </span>
            </Link>
          )}
          {sideItems.length > 0 && (
            <div className="ed-city-explorer__side">
              {sideItems.map((item, index) => (
                <Link
                  key={item.id}
                  className="ed-city-explorer__side-card"
                  href={item.href}
                  onClick={() => recordClick(item, ranking)}
                >
                  <ExplorerCover item={item} className="ed-city-explorer__side-cover" />
                  <ExplorerLogo item={item} className="ed-city-explorer__side-logo" />
                  <span className="ed-city-explorer__side-copy">
                    <small>{String(index + 2).padStart(2, "0")} · {item.description}</small>
                    <strong>{item.name}</strong>
                    <span>{item.location || "Across India"}</span>
                  </span>
                  <span className="ed-city-explorer__side-metric"><RankingMetric item={item} ranking={ranking} /></span>
                </Link>
              ))}
            </div>
          )}
          {lowerItems.length > 0 && (
            <div className="ed-city-explorer__lower">
              {lowerItems.map((item, index) => (
                <Link
                  key={item.id}
                  className="ed-city-explorer__lower-card"
                  href={item.href}
                  onClick={() => recordClick(item, ranking)}
                >
                  <ExplorerCover item={item} className="ed-city-explorer__lower-cover" />
                  <span className="ed-city-explorer__lower-copy">
                    <small>{String(index + 4).padStart(2, "0")} · {item.description}</small>
                    <strong>{item.name}</strong>
                    <span>{item.location || "Across India"}</span>
                  </span>
                  <span className="ed-city-explorer__lower-metric"><RankingMetric item={item} ranking={ranking} /></span>
                </Link>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
