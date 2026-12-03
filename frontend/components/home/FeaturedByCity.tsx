"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiErrorMessage, fetchAllPages, geography, schools, type CityListItem, type SchoolListItem } from "@/lib/api";
import { placeListingPath, schoolDirectoryPath, schoolListPath } from "@/lib/school-urls";
import { toSeoSlug } from "@/lib/seo-slugs";

type Column = {
  city: CityListItem;
  schools: SchoolListItem[];
};

function countrySlug(city: CityListItem) {
  if ((city.country_code ?? "").toUpperCase() === "IN" || city.country_name.toLowerCase() === "india") return "india";
  return city.country_slug || toSeoSlug(city.country_name || "india");
}

export default function FeaturedByCity({ embedded = false }: { embedded?: boolean }) {
  const [columns, setColumns] = useState<Column[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    geography.cities()
      .then((page) => fetchAllPages(page, 1000))
      .then(async (cities) => {
        const ranked = cities
          .filter((city) => city.status && (city.schools_count ?? 0) > 0)
          .sort((left, right) => (right.schools_count ?? 0) - (left.schools_count ?? 0) || left.city_name.localeCompare(right.city_name))
          .slice(0, 4);
        const chosen = ranked.length > 0
          ? ranked
          : cities.filter((city) => city.status).slice(0, 4);
        const pages = await Promise.all(chosen.map((city) =>
          schools.list({ city: city.city_id, status: true, page_size: 5, ordering: "school_name" }).catch(() => ({ results: [] as SchoolListItem[] })),
        ));
        if (cancelled) return;
        setColumns(chosen.map((city, index) => ({ city, schools: pages[index]?.results ?? [] })).filter((column) => column.schools.length > 0));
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
    <section className={embedded ? "ed-cities ed-cities--embedded" : "ed-featured ed-cities"} aria-labelledby={embedded ? undefined : "featured-heading"}>
      <div className={embedded ? undefined : "ed-wrap"}>
        {!embedded && (
          <div className="ed-section-head">
            <div>
              <p className="ed-kicker">Directory</p>
              <h2 id="featured-heading">Find institutions by city</h2>
              <p>Names below are published directory records. The order is alphabetical within each city, not a score.</p>
            </div>
            <Link className="ed-cities__all" href={schoolDirectoryPath()}>View all institutions</Link>
          </div>
        )}
        {loading && <p className="ed-note">Loading published institutions…</p>}
        {error && <p className="ed-empty" role="alert">{error}</p>}
        {!loading && !error && columns.length === 0 && (
          <p className="ed-empty">Published institutions will appear here when the directory has city records.</p>
        )}
        <div className="ed-cities__grid">
          {columns.map((column) => (
            <article key={column.city.city_id}>
              <header>
                <h3>{column.city.city_name}</h3>
                <Link href={placeListingPath({
                  countrySlug: countrySlug(column.city),
                  stateSlug: column.city.state_slug || toSeoSlug(column.city.state_name),
                  citySlug: column.city.slug,
                })}>
                  See all
                </Link>
              </header>
              <ol>
                {column.schools.map((school, index) => (
                  <li key={school.school_id}>
                    <span>{index + 1}</span>
                    <Link href={schoolListPath(school)}>
                      <strong>{school.school_name}</strong>
                      <small>{[school.board_name, school.institution_category_display || school.school_type_name].filter(Boolean).join(" · ") || school.state_name}</small>
                    </Link>
                  </li>
                ))}
              </ol>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
