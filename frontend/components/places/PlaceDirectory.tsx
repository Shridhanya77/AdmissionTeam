"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiErrorMessage, fetchAllPages, geography, schools } from "@/lib/api";
import type { CityListItem, SchoolListItem, StateListItem } from "@/lib/api";
import { schoolDirectoryFilteredPath, schoolListPath } from "@/lib/school-urls";
import { toSeoSlug } from "@/lib/seo-slugs";
import { collegeDirectoryPath } from "@/lib/college-urls";
import ListingGuide from "@/components/ListingGuide";

function PlaceHero({
  kicker,
  title,
  intro,
  crumbs,
  showGuide = false,
}: {
  kicker: string;
  title: string;
  intro: string;
  crumbs: { href?: string; label: string }[];
  showGuide?: boolean;
}) {
  return (
    <header className="at-listing__hero is-plain">
      <div className="at-listing__shade">
        <nav className="at-crumbs" aria-label="Breadcrumb">
          {crumbs.map((crumb, index) => (
            <span key={`${crumb.label}-${index}`}>
              {index > 0 && <span aria-hidden="true">/</span>}
              {crumb.href ? <Link href={crumb.href}>{crumb.label}</Link> : crumb.label}
            </span>
          ))}
        </nav>
        <p className="at-kicker">{kicker}</p>
        <h1>{title}</h1>
        <p>{intro}</p>
        {showGuide && (
          <ListingGuide
            placement="hero"
            tone="on-dark"
            title={title}
            subject="schools and colleges"
            place={title}
          />
        )}
      </div>
    </header>
  );
}

function CategoryLinks({
  countrySlug,
  stateSlug,
  citySlug,
}: {
  countrySlug?: string;
  stateSlug?: string;
  citySlug?: string;
}) {
  const filters = { country: countrySlug, state: stateSlug, city: citySlug };
  return (
    <nav className="at-listing__categories" aria-label="Institution categories">
      <Link href={schoolDirectoryFilteredPath(filters)}>Schools</Link>
      <Link href={collegeDirectoryPath("MANAGEMENT", filters)}>Management colleges</Link>
      <Link href={collegeDirectoryPath("ENGINEERING", filters)}>Engineering colleges</Link>
    </nav>
  );
}

export function StateIndex() {
  const [states, setStates] = useState<StateListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    geography.states()
      .then((page) => fetchAllPages(page, 500))
      .then((items) => {
        if (!cancelled) setStates(items.filter((state) => state.status).sort((a, b) => a.state_name.localeCompare(b.state_name)));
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
    <main className="at-listing">
      <PlaceHero
        kicker="Locations"
        title="States and union territories"
        intro="Places published from an official geography source. Institution counts are omitted until verified institutions are linked to a place."
        crumbs={[{ href: "/", label: "Home" }, { label: "States" }]}
      />
      {loading && <p className="at-note">Loading states…</p>}
      {error && <p className="at-empty" role="alert">{error}</p>}
      {!loading && !error && states.length === 0 && (
        <p className="at-empty">No states are published in the directory yet.</p>
      )}
      <div className="at-places__grid">
        {states.map((state) => (
          <Link className="at-place" key={state.state_id} href={`/states/${state.slug}/`}>
            <strong>{state.state_name}</strong>
            <span>{state.country_name}</span>
          </Link>
        ))}
      </div>
    </main>
  );
}

export function CityIndex() {
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [query, setQuery] = useState("");
  const [visible, setVisible] = useState(48);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    geography.cities()
      .then((page) => fetchAllPages(page, 1000))
      .then((items) => {
        if (!cancelled) setCities(items.filter((city) => city.status).sort((a, b) => a.city_name.localeCompare(b.city_name)));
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

  const needle = query.trim().toLowerCase();
  const matches = needle
    ? cities.filter((city) => `${city.city_name} ${city.state_name}`.toLowerCase().includes(needle))
    : cities;
  const shown = matches.slice(0, visible);

  return (
    <main className="at-listing">
      <PlaceHero
        kicker="Locations"
        title="Cities and towns"
        intro="Cities published from an official geography source. A city is listed even when no institution has been verified there yet."
        crumbs={[{ href: "/", label: "Home" }, { label: "Cities" }]}
      />
      <form className="at-listing__search" onSubmit={(event) => event.preventDefault()}>
        <input
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setVisible(48);
          }}
          type="search"
          placeholder="Search a city or state"
          aria-label="Search cities"
        />
      </form>
      {loading && <p className="at-note">Loading cities…</p>}
      {error && <p className="at-empty" role="alert">{error}</p>}
      {!loading && !error && matches.length === 0 && (
        <p className="at-empty">{cities.length === 0 ? "No cities are published in the directory yet." : "No published city matches that search."}</p>
      )}
      {!loading && matches.length > 0 && (
        <p className="at-note">Showing {shown.length} of {matches.length} published cities.</p>
      )}
      <div className="at-places__grid">
        {shown.map((city) => (
          <Link className="at-place" key={city.city_id} href={`/cities/${city.slug}/`}>
            <strong>{city.city_name}</strong>
            <span>{city.state_name}</span>
          </Link>
        ))}
      </div>
      {shown.length < matches.length && (
        <button className="at-listing__drawer" type="button" style={{ display: "inline-flex", marginTop: 16 }} onClick={() => setVisible((count) => count + 48)}>
          Show more cities
        </button>
      )}
    </main>
  );
}

export function StateDetail({ slug }: { slug: string }) {
  const [state, setState] = useState<StateListItem | null>(null);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [cityQuery, setCityQuery] = useState("");
  const [rows, setRows] = useState<SchoolListItem[]>([]);
  const [missing, setMissing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    geography.states()
      .then((page) => fetchAllPages(page, 500))
      .then(async (items) => {
        const match = items.find((item) => item.status && toSeoSlug(item.slug) === toSeoSlug(slug));
        if (!match) {
          if (!cancelled) setMissing(true);
          return;
        }
        const [cityPage, schoolPage] = await Promise.all([
          geography.citiesOf(match.state_id).then((page) => fetchAllPages(page, 500)),
          schools.list({ state: match.state_id, status: true, ordering: "school_name", page_size: 24 }),
        ]);
        if (cancelled) return;
        setState(match);
        setCities(cityPage.filter((city) => city.status));
        setRows(schoolPage.results);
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
  }, [slug]);

  if (missing) {
    return (
      <main className="at-listing">
        <PlaceHero
          kicker="State"
          title="State not found"
          intro="This state is not in the published directory."
          crumbs={[{ href: "/", label: "Home" }, { href: "/states/", label: "States" }]}
        />
        <Link href="/states/">Back to states</Link>
      </main>
    );
  }

  const filteredCities = cities.filter((city) => city.city_name.toLowerCase().includes(cityQuery.trim().toLowerCase()));
  const cityEmpty = cities.length === 0
    ? "No cities are published for this state yet."
    : "No city in this state matches that search.";

  return (
    <main className="at-listing">
      <PlaceHero
        kicker="State"
        title={state?.state_name || "State"}
        intro="Cities and verified institutions for this state. Missing institutions stay blank."
        showGuide
        crumbs={[
          { href: "/", label: "Home" },
          { href: "/states/", label: "States" },
          { label: state?.state_name || "State" },
        ]}
      />
      {state && (
        <CategoryLinks
          countrySlug={toSeoSlug(state.country_name)}
          stateSlug={toSeoSlug(state.slug || state.state_name)}
        />
      )}
      <form className="at-listing__search" onSubmit={(event) => event.preventDefault()}>
        <input
          value={cityQuery}
          onChange={(event) => setCityQuery(event.target.value)}
          type="search"
          placeholder="Search cities in this state"
          aria-label="Search cities in this state"
        />
      </form>
      {loading && <p className="at-note">Loading this state…</p>}
      {error && <p className="at-empty" role="alert">{error}</p>}
      {!loading && !error && filteredCities.length === 0 && <p className="at-empty">{cityEmpty}</p>}
      <div className="at-places__grid">
        {filteredCities.map((city) => (
          <Link className="at-place" key={city.city_id} href={`/cities/${city.slug}/`}>
            <strong>{city.city_name}</strong>
            <span>View city</span>
          </Link>
        ))}
      </div>
      {!loading && !error && rows.length === 0 && (
        <p className="at-empty">No verified institutions are published in this state yet.</p>
      )}
      <div className="at-listing__grid">
        {rows.map((school) => (
          <article className="at-place" key={school.school_id}>
            <h2>{school.school_name}</h2>
            <p>{school.city_name}</p>
            <Link href={schoolListPath(school)}>View details</Link>
          </article>
        ))}
      </div>
    </main>
  );
}

export function CityDetail({ slug }: { slug: string }) {
  const [matches, setMatches] = useState<CityListItem[]>([]);
  const [rows, setRows] = useState<SchoolListItem[]>([]);
  const [missing, setMissing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    geography.cities()
      .then((page) => fetchAllPages(page, 1000))
      .then(async (items) => {
        const found = items.filter((item) => item.status && toSeoSlug(item.slug) === toSeoSlug(slug));
        if (!found.length) {
          if (!cancelled) setMissing(true);
          return;
        }
        const pages = await Promise.all(
          found.map((city) => schools.list({ city: city.city_id, status: true, ordering: "school_name", page_size: 24 })),
        );
        if (cancelled) return;
        setMatches(found);
        setRows(pages.flatMap((page) => page.results));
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
  }, [slug]);

  if (missing) {
    return (
      <main className="at-listing">
        <PlaceHero
          kicker="City"
          title="City not found"
          intro="This city is not in the published directory."
          crumbs={[{ href: "/", label: "Home" }, { href: "/cities/", label: "Cities" }]}
        />
        <Link href="/cities/">Back to cities</Link>
      </main>
    );
  }

  const title = matches[0]?.city_name || "City";
  return (
    <main className="at-listing">
      <PlaceHero
        kicker="City"
        title={title}
        intro={matches.map((city) => city.state_name).filter(Boolean).join(" · ") || "Verified institutions for this city."}
        showGuide
        crumbs={[{ href: "/", label: "Home" }, { href: "/cities/", label: "Cities" }, { label: title }]}
      />
      {matches[0] && (
        <CategoryLinks
          countrySlug={matches[0].country_slug || toSeoSlug(matches[0].country_name)}
          stateSlug={toSeoSlug(matches[0].state_slug || matches[0].state_name)}
          citySlug={toSeoSlug(matches[0].slug || matches[0].city_name)}
        />
      )}
      {loading && <p className="at-note">Loading this city…</p>}
      {error && <p className="at-empty" role="alert">{error}</p>}
      {!loading && !error && rows.length === 0 && (
        <p className="at-empty">No verified institutions are published in this city yet.</p>
      )}
      <div className="at-listing__grid">
        {rows.map((school) => (
          <article className="at-place" key={school.school_id}>
            <h2>{school.school_name}</h2>
            <p>{[school.city_name, school.state_name].filter(Boolean).join(", ")}</p>
            <Link href={schoolListPath(school)}>View details</Link>
          </article>
        ))}
      </div>
    </main>
  );
}
