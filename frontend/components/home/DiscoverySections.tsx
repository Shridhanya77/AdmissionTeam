"use client";

import Image from "next/image";
import Link from "next/link";
import {
  ArrowRight,
  Award,
  Building2,
  Cog,
  Landmark,
  MapPin,
  Star,
} from "lucide-react";
import { useEffect, useState } from "react";
import BlogNewsletter from "@/components/blogs/BlogNewsletter";
import {
  apiErrorMessage,
  colleges,
  schools,
  type CollegeDirectoryCourse,
  type CollegeListItem,
  type SchoolListItem,
} from "@/lib/api";
import { schoolCoverImageUrl } from "@/lib/school-media";
import { schoolDirectoryPath, schoolListPath } from "@/lib/school-urls";

type StreamCard = {
  category: "ENGINEERING" | "MANAGEMENT";
  course: CollegeDirectoryCourse;
};

type SpotlightInstitution = {
  id: string;
  name: string;
  href: string;
  cover: string;
  city: string;
  state: string;
  category: string;
  rating: number | null;
  reviewCount: number;
  featured: boolean;
  unoptimizedImage: boolean;
};

function collegeSpotlightPath(college: CollegeListItem): string {
  if (college.categories.includes("ENGINEERING") && college.categories.includes("MANAGEMENT")) {
    return `/colleges/${college.slug}/`;
  }
  return college.categories.includes("MANAGEMENT")
    ? `/management-colleges/${college.slug}/`
    : `/engineering-colleges/${college.slug}/`;
}

function streamCards(
  engineering: CollegeDirectoryCourse[],
  management: CollegeDirectoryCourse[],
): StreamCard[] {
  const unique = new Map<string, StreamCard>();
  const candidates: StreamCard[] = [
    ...engineering.map((course) => ({ category: "ENGINEERING" as const, course })),
    ...management.map((course) => ({ category: "MANAGEMENT" as const, course })),
  ];

  candidates.forEach((candidate) => {
    if (candidate.course.college_count <= 0) return;
    const key = candidate.course.degree_type.toLocaleLowerCase();
    const current = unique.get(key);
    if (!current || candidate.course.college_count > current.course.college_count) {
      unique.set(key, candidate);
    }
  });

  return [...unique.values()]
    .sort((left, right) =>
      right.course.college_count - left.course.college_count ||
      left.course.degree_type_display.localeCompare(right.course.degree_type_display),
    )
    .slice(0, 8);
}

function ExploreByStream() {
  const [cards, setCards] = useState<StreamCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      colleges.directoryFacets("ENGINEERING"),
      colleges.directoryFacets("MANAGEMENT"),
    ])
      .then(([engineering, management]) => {
        if (!cancelled) {
          setCards(streamCards(engineering.courses, management.courses));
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
  }, []);

  return (
    <section className="ed-wrap ed-streams" aria-labelledby="streams-heading">
      <header className="ed-streams__header">
        <div>
          <p className="ed-kicker">Explore</p>
          <h2 id="streams-heading">Find institutions by stream</h2>
        </div>
        <Link className="ed-streams__all" href="/colleges/">
          Browse all streams <ArrowRight size={16} aria-hidden />
        </Link>
      </header>

      {loading && <p className="ed-streams__status" role="status">Loading published study paths…</p>}
      {error && <p className="ed-streams__status" role="alert">{error}</p>}
      {!loading && !error && cards.length === 0 && (
        <p className="ed-streams__status">Published study paths will appear here when available.</p>
      )}

      {cards.length > 0 && (
        <div className="ed-streams__grid">
          {cards.map(({ category, course }) => {
            const Icon = category === "ENGINEERING" ? Cog : Landmark;
            const categoryLabel = category === "ENGINEERING" ? "Engineering" : "Management";
            const title = course.degree_type_display.split("(")[0]?.trim() || course.degree_type_display;
            const specializations = [...course.specializations]
              .sort((left, right) => right.college_count - left.college_count)
              .slice(0, 3);

            return (
              <Link
                className="ed-stream-card"
                href={`/${category === "ENGINEERING" ? "engineering" : "management"}-colleges/?course=${encodeURIComponent(course.degree_type)}`}
                key={`${category}-${course.degree_type}`}
              >
                <span className="ed-stream-card__icon"><Icon size={20} aria-hidden /></span>
                <span className="ed-stream-card__count">
                  {course.college_count.toLocaleString("en-IN")} colleges
                </span>
                <span className="ed-stream-card__category">{categoryLabel}</span>
                <strong>{title}</strong>
                <span className="ed-stream-card__description">
                  Explore {course.degree_type_display} programs and published institutions.
                </span>
                {specializations.length > 0 && (
                  <span className="ed-stream-card__tags" aria-label="Popular specializations">
                    {specializations.map((specialization) => (
                      <span key={specialization.name}>{specialization.name}</span>
                    ))}
                  </span>
                )}
                <span className="ed-stream-card__link">
                  Explore colleges <span aria-hidden>→</span>
                </span>
                <Icon className="ed-stream-card__watermark" size={92} aria-hidden />
              </Link>
            );
          })}
        </div>
      )}
    </section>
  );
}

function FeaturedSpotlight() {
  const [items, setItems] = useState<SpotlightInstitution[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      schools.list({
        institution_category: "BOARDING_SCHOOL",
        status: true,
        page_size: 3,
        ordering: "-is_featured",
      }),
      colleges.list({ category: "MANAGEMENT", page_size: 3, ordering: "-average_rating" }),
      colleges.list({ category: "ENGINEERING", page_size: 3, ordering: "-average_rating" }),
    ])
      .then(([boarding, management, engineering]) => {
        if (cancelled) return;
        const merged: SpotlightInstitution[] = [
          ...boarding.results.map((school: SchoolListItem) => ({
            id: `school:${school.school_id}`,
            name: school.school_name,
            href: schoolListPath(school),
            cover: schoolCoverImageUrl(school),
            city: school.city_name,
            state: school.state_name,
            category: school.institution_category_display || "Boarding school",
            rating: Number(school.average_rating) > 0 ? Number(school.average_rating) : null,
            reviewCount: school.review_count,
            featured: school.is_featured,
            unoptimizedImage: false,
          })),
          ...management.results.map((college: CollegeListItem) => ({
            id: `college:${college.college_id}`,
            name: college.college_name,
            href: collegeSpotlightPath(college),
            cover: college.cover_image_url || college.logo_url,
            city: college.city_name,
            state: college.state_name,
            category: college.categories.includes("MANAGEMENT") ? "Management" : "Engineering",
            rating: Number(college.average_rating) > 0 ? Number(college.average_rating) : null,
            reviewCount: college.review_count,
            featured: false,
            unoptimizedImage: true,
          })),
          ...engineering.results.map((college: CollegeListItem) => ({
            id: `college:${college.college_id}`,
            name: college.college_name,
            href: collegeSpotlightPath(college),
            cover: college.cover_image_url || college.logo_url,
            city: college.city_name,
            state: college.state_name,
            category: college.categories.includes("ENGINEERING") ? "Engineering" : "Management",
            rating: Number(college.average_rating) > 0 ? Number(college.average_rating) : null,
            reviewCount: college.review_count,
            featured: false,
            unoptimizedImage: true,
          })),
        ];
        const unique = new Map<string, SpotlightInstitution>();
        merged.forEach((institution) => unique.set(institution.id, institution));
        setItems([...unique.values()].slice(0, 6));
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
  }, []);

  return (
    <section className="ed-featured-wrap" aria-labelledby="featured-institutions">
      <div className="ed-featured">
        <header className="ed-featured__header">
          <div>
            <p className="ed-featured__eyebrow"><Award size={14} aria-hidden /> Spotlight</p>
            <h2 id="featured-institutions">Featured institutions</h2>
          </div>
          <Link className="ed-featured__all" href={schoolDirectoryPath()}>
            View all <ArrowRight size={15} aria-hidden />
          </Link>
        </header>

        {loading && <p className="ed-featured__status" role="status">Loading published institutions…</p>}
        {error && <p className="ed-featured__status" role="alert">{error}</p>}
        {!loading && !error && items.length === 0 && (
          <p className="ed-featured__status">No published institutions to show yet.</p>
        )}

        {items.length > 0 && (
          <div className="ed-featured__grid">
            {items.slice(0, 1).map((institution) => (
              <FeaturedCard key={institution.id} institution={institution} size="lead" />
            ))}
            {items.slice(1, 3).map((institution) => (
              <FeaturedCard key={institution.id} institution={institution} size="side" />
            ))}
            {items.slice(3, 6).map((institution) => (
              <FeaturedCard key={institution.id} institution={institution} size="bottom" />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function FeaturedCard({
  institution,
  size,
}: {
  institution: SpotlightInstitution;
  size: "lead" | "side" | "bottom";
}) {
  const place = [institution.city, institution.state].filter(Boolean).join(", ");
  const badge = institution.rating != null
    ? "Top rated"
    : institution.reviewCount > 0
      ? "Reviewed"
      : institution.featured
        ? "Featured"
        : null;

  return (
    <Link
      className={`ed-featured-card ed-featured-card--${size}`}
      href={institution.href}
    >
      <span className="ed-featured-card__photo">
        {institution.cover ? (
          <Image
            src={institution.cover}
            alt=""
            fill
            sizes={size === "lead" ? "(max-width: 760px) 100vw, 45vw" : "(max-width: 760px) 100vw, 25vw"}
            unoptimized={institution.unoptimizedImage}
          />
        ) : (
          <span className="ed-featured-card__fallback" aria-hidden><Building2 size={22} /></span>
        )}
        {badge && <em>{badge}</em>}
      </span>
      <span className="ed-featured-card__copy">
        <small>{institution.category}</small>
        <strong>{institution.name}</strong>
        {place && <span className="ed-featured-card__place"><MapPin size={13} aria-hidden />{place}</span>}
        {institution.rating != null && (
          <span className="ed-featured-card__rating">
            <Star size={13} aria-hidden /> {institution.rating.toFixed(1)}
            {institution.reviewCount > 0 && ` · ${institution.reviewCount} reviews`}
          </span>
        )}
        {size === "lead" && (
          <span className="ed-featured-card__action">View institution <ArrowRight size={15} aria-hidden /></span>
        )}
      </span>
    </Link>
  );
}

export default function DiscoverySections({
  showNewsletter = true,
}: {
  showNewsletter?: boolean;
}) {
  return (
    <div className="ed-discovery-sections">
      <ExploreByStream />
      <FeaturedSpotlight />
      {showNewsletter && <BlogNewsletter variant="spotlight" />}
    </div>
  );
}
