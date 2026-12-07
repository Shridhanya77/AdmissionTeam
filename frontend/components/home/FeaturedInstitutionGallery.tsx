"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  apiErrorMessage,
  colleges,
  schools,
  type CollegeListItem,
  type SchoolListItem,
} from "@/lib/api";
import { schoolCoverImageUrl } from "@/lib/school-media";
import { schoolListPath } from "@/lib/school-urls";
import { collegeProfilePath } from "@/lib/college-urls";

type GalleryInstitution = {
  id: string;
  name: string;
  href: string;
  logo: string;
  cover: string;
  location: string;
  category: string;
  kind: "school" | "college";
};

type GalleryRow = {
  label: string;
  items: GalleryInstitution[];
};

function schoolPath(school: SchoolListItem) {
  return schoolListPath(school);
}

function collegePath(college: CollegeListItem) {
  return collegeProfilePath(college.slug);
}

function toSchool(school: SchoolListItem): GalleryInstitution {
  return {
    id: school.school_id,
    name: school.school_name,
    href: schoolPath(school),
    logo: school.school_logo_url || "",
    cover: schoolCoverImageUrl(school),
    location: [school.city_name, school.state_name].filter(Boolean).join(", "),
    category: school.board_name || school.school_type_name || "Boarding school",
    kind: "school",
  };
}

function toCollege(college: CollegeListItem): GalleryInstitution {
  return {
    id: college.college_id,
    name: college.college_name,
    href: collegePath(college),
    logo: college.logo_url || "",
    cover: college.cover_image_url || "",
    location: [college.city_name, college.state_name].filter(Boolean).join(", "),
    category: college.categories.join(" · "),
    kind: "college",
  };
}

function recordListingClick(institution: GalleryInstitution) {
  const request = institution.kind === "school"
    ? schools.trackEngagement(institution.id, "LISTING_CLICK")
    : colleges.trackEngagement(institution.id, "LISTING_CLICK");
  request.catch((reason: unknown) => {
    console.error("Could not record this featured institution click.", reason);
  });
}

export default function FeaturedInstitutionGallery() {
  const [rows, setRows] = useState<GalleryRow[]>([]);
  const [activeId, setActiveId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pausedRows, setPausedRows] = useState<Record<string, boolean>>({});
  const rowRefs = useRef<Array<HTMLDivElement | null>>([]);

  useEffect(() => {
    let cancelled = false;
    async function loadRows() {
      try {
        const [featuredSchoolPage, engineeringPage, managementPage] = await Promise.all([
          schools.list({
            institution_category: "BOARDING_SCHOOL",
            is_featured: true,
            status: true,
            page_size: 18,
            ordering: "-shortlist_count",
          }),
          colleges.list({ category: "ENGINEERING", page_size: 18, ordering: "-average_rating" }),
          colleges.list({ category: "MANAGEMENT", page_size: 18, ordering: "-average_rating" }),
        ]);
        let boardingSchools = featuredSchoolPage.results;
        if (!boardingSchools.length) {
          const fallbackPage = await schools.list({
            institution_category: "BOARDING_SCHOOL",
            status: true,
            page_size: 18,
            ordering: "-average_rating",
          });
          boardingSchools = fallbackPage.results;
        }
        const nextRows = [
          { label: "Boarding schools", items: boardingSchools.map(toSchool) },
          { label: "Engineering colleges", items: engineeringPage.results.map(toCollege) },
          { label: "Management colleges", items: managementPage.results.map(toCollege) },
        ];
        if (!cancelled) {
          setRows(nextRows);
          setActiveId(nextRows.flatMap((row) => row.items)[0]?.id || "");
        }
      } catch (reason: unknown) {
        if (!cancelled) setError(apiErrorMessage(reason));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void loadRows();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = window.setInterval(() => {
      rowRefs.current.forEach((row, index) => {
        if (
          !row
          || row.scrollWidth <= row.clientWidth + 8
          || pausedRows[rows[index]?.label ?? ""]
        ) return;
        const atEnd = row.scrollLeft + row.clientWidth >= row.scrollWidth - 8;
        row.scrollBy({
          left: atEnd ? -row.scrollLeft : Math.max(120, row.clientWidth * 0.55),
          behavior: "smooth",
        });
      });
    }, 2800);
    return () => window.clearInterval(timer);
  }, [pausedRows, rows]);

  const activeInstitution = useMemo(
    () => rows.flatMap((row) => row.items).find((institution) => institution.id === activeId) ?? null,
    [activeId, rows],
  );

  return (
    <section className="ed-wrap ed-featured-gallery" aria-labelledby="featured-gallery-heading">
      <header className="ed-featured-gallery__heading">
        <div>
          <p className="ed-kicker">Featured institutions</p>
          <h2 id="featured-gallery-heading">Find a place to grow</h2>
          <p>Explore boarding schools and colleges across India. Focus or hover over a logo to preview its campus.</p>
        </div>
      </header>
      {loading && <p className="ed-note" role="status">Loading featured institutions…</p>}
      {error && <p className="ed-empty" role="alert">{error}</p>}
      {!loading && !error && rows.length > 0 && (
        <div className="ed-featured-gallery__layout">
          <div className="ed-featured-gallery__rows">
            {rows.map((row, rowIndex) => (
              <section className="ed-featured-gallery__row" key={row.label} aria-label={row.label}>
                <h3>{row.label}</h3>
                {row.items.length ? (
                  <div
                    className="ed-featured-gallery__logos"
                    ref={(node) => { rowRefs.current[rowIndex] = node; }}
                    onMouseEnter={() => setPausedRows((current) => ({ ...current, [row.label]: true }))}
                    onMouseLeave={() => setPausedRows((current) => ({ ...current, [row.label]: false }))}
                    onTouchStart={() => setPausedRows((current) => ({ ...current, [row.label]: true }))}
                    onTouchEnd={() => setPausedRows((current) => ({ ...current, [row.label]: false }))}
                    onFocusCapture={() => setPausedRows((current) => ({ ...current, [row.label]: true }))}
                    onBlurCapture={(event) => {
                      if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
                        setPausedRows((current) => ({ ...current, [row.label]: false }));
                      }
                    }}
                  >
                    {row.items.map((institution) => (
                      <Link
                        key={institution.id}
                        className={`ed-featured-gallery__item${activeId === institution.id ? " is-active" : ""}`}
                        href={institution.href}
                        title={institution.name}
                        aria-label={`View ${institution.name}`}
                        onMouseEnter={() => setActiveId(institution.id)}
                        onFocus={() => setActiveId(institution.id)}
                        onClick={() => recordListingClick(institution)}
                      >
                        <span className="ed-featured-gallery__logo">
                          {institution.logo
                            ? <Image src={institution.logo} alt="" width={64} height={64} unoptimized />
                            : <span aria-hidden="true">{institution.name.slice(0, 1)}</span>}
                        </span>
                        <span className="ed-featured-gallery__name">{institution.name}</span>
                      </Link>
                    ))}
                  </div>
                ) : (
                  <p className="ed-featured-gallery__empty">No published listings are available yet.</p>
                )}
              </section>
            ))}
          </div>
          <aside className="ed-featured-gallery__preview" aria-live="polite">
            {activeInstitution?.cover && (
              <Image
                className="ed-featured-gallery__cover"
                src={activeInstitution.cover}
                alt=""
                fill
                sizes="(max-width: 760px) 100vw, 40vw"
                unoptimized
              />
            )}
            <div className="ed-featured-gallery__preview-copy">
              <span>{activeInstitution?.category || "Featured institution"}</span>
              <h3>{activeInstitution?.name || "Explore published institutions"}</h3>
              <p>{activeInstitution?.location || "Find schools and colleges across India"}</p>
              {activeInstitution && (
                <Link
                  href={activeInstitution.href}
                  onClick={() => recordListingClick(activeInstitution)}
                >
                  View profile
                </Link>
              )}
            </div>
          </aside>
        </div>
      )}
    </section>
  );
}
