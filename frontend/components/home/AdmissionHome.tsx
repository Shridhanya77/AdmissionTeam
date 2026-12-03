"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import {
  ArrowRight,
  Award,
  BadgeCheck,
  Building2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Cog,
  GraduationCap,
  Headset,
  Landmark,
  LayoutGrid,
  LineChart,
  MapPin,
  Scale,
  School,
  Search,
  ShieldCheck,
  Star,
  Target,
  Timer,
} from "lucide-react";
import CounsellingSection from "@/components/home/CounsellingSection";
import FeaturedCategoryColumns from "@/components/home/FeaturedCategoryColumns";
import { reviews, type ReviewListItem } from "@/lib/api";
import {
  apiErrorMessage,
  colleges,
  fetchAllPages,
  geography,
  schools,
  searchApi,
  type CityListItem,
  type CollegeProgram,
  type SchoolListItem,
  type SearchLocationSuggestion,
  type SearchSchoolSuggestion,
  type StateListItem,
} from "@/lib/api";
import { schoolCoverImageUrl } from "@/lib/school-media";
import { placeListingPath, schoolDirectoryPath, schoolListPath, schoolSearchPath } from "@/lib/school-urls";
import { toSeoSlug } from "@/lib/seo-slugs";

type Scope = "schools" | "colleges" | "both";
type Category = "" | "BOARDING_SCHOOL" | "MANAGEMENT_COLLEGE" | "ENGINEERING_COLLEGE";

function countrySlugFor(countryCode?: string, countryName?: string) {
  if ((countryCode ?? "").toUpperCase() === "IN" || (countryName ?? "").toLowerCase() === "india") {
    return "india";
  }
  return toSeoSlug(countryName || "india");
}

function cityDirectoryCount(city: CityListItem) {
  return (city.boarding_schools_count ?? city.schools_count ?? 0) + (city.colleges_count ?? 0);
}

function listingPath(category: Category, scope: Scope, params: URLSearchParams) {
  const query = params.toString();
  const withQuery = (path: string) => (query ? `${path}?${query}` : path);
  if (category === "BOARDING_SCHOOL" || (scope === "schools" && !category)) return withQuery("/boarding-schools/");
  if (category === "ENGINEERING_COLLEGE") return withQuery("/engineering-colleges/");
  if (category === "MANAGEMENT_COLLEGE") return withQuery("/management-colleges/");
  return "";
}

export default function AdmissionHome() {
  return (
    <main className="ed-home">
      <HeroSearch />
      <CategoryRibbon />
      <TrustSection />
      <DiscoverSection />
      <PlacesSection />
      <ProgrammesSection />
      <FeaturedSpotlight />
      <ComparePromo />
      <WhySection />
      <section className="ed-counsel" aria-label="Admission counselling">
        <div className="ed-wrap">
          <CounsellingSection />
        </div>
      </section>
      <ReviewStrip />
    </main>
  );
}

const DISCOVERY_CATEGORIES = [
  { value: "BOARDING_SCHOOL", label: "Boarding Schools", href: "/boarding-schools/" },
  { value: "ENGINEERING_COLLEGE", label: "Engineering Colleges", href: "/engineering-colleges/" },
  { value: "MANAGEMENT_COLLEGE", label: "Management Colleges", href: "/management-colleges/" },
] as const;

function DiscoverSection() {
  const [category, setCategory] = useState<(typeof DISCOVERY_CATEGORIES)[number]["value"]>(
    "BOARDING_SCHOOL",
  );
  const selected = DISCOVERY_CATEGORIES.find((item) => item.value === category) ?? DISCOVERY_CATEGORIES[0];
  const content = category === "BOARDING_SCHOOL"
    ? {
        title: "Discover the Best Boarding Schools",
        intro: "Explore boarding schools across India and find the right environment for your educational journey.",
      }
    : category === "ENGINEERING_COLLEGE"
      ? {
          title: "Explore Top Engineering Colleges in India",
          intro: "Compare engineering colleges, courses, and published details to build a shortlist that fits your goals.",
        }
      : {
          title: "Explore Top Management Colleges in India",
          intro: "Discover MBA, PGDM, and BBA programmes published by management colleges across the directory.",
        };

  return (
    <div className="ed-discovery">
      <div className="ed-wrap ed-discovery__selector">
        <p className="ed-kicker">Explore institutions</p>
        <div className="ed-discovery__tabs" role="tablist" aria-label="Choose an institution category">
          {DISCOVERY_CATEGORIES.map((item) => (
            <button
              key={item.value}
              id={`discovery-tab-${item.value}`}
              type="button"
              role="tab"
              aria-selected={category === item.value}
              aria-controls="discovery-results"
              className={category === item.value ? "is-active" : ""}
              onClick={() => setCategory(item.value)}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>
      <div id="discovery-results" role="tabpanel" aria-labelledby={`discovery-tab-${category}`}>
        <FeaturedCategoryColumns
          key={category}
          category={category}
          headingId="featured-institutions"
          title={content.title}
          intro={content.intro}
          viewAllHref={selected.href}
          viewAllLabel={category === "BOARDING_SCHOOL" ? "View all schools" : "View all colleges"}
        />
      </div>
    </div>
  );
}

function HeroSearch() {
  const routerId = useId();
  const [scope, setScope] = useState<Scope>("both");
  const [category, setCategory] = useState<Category>("");
  const [query, setQuery] = useState("");
  const [stateId] = useState("");
  const [cityId] = useState("");
  const [states, setStates] = useState<StateListItem[]>([]);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [placesError, setPlacesError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [schoolsFound, setSchoolsFound] = useState<SearchSchoolSuggestion[]>([]);
  const [placesFound, setPlacesFound] = useState<SearchLocationSuggestion[]>([]);
  const [active, setActive] = useState(0);
  const request = useRef(0);
  const heroVideo = useRef<HTMLVideoElement>(null);

  const options = useMemo(() => {
    if (scope === "schools") return [{ value: "BOARDING_SCHOOL", label: "Boarding Schools" }];
    if (scope === "colleges") {
      return [
        { value: "", label: "All college categories" },
        { value: "MANAGEMENT_COLLEGE", label: "Management Colleges" },
        { value: "ENGINEERING_COLLEGE", label: "Engineering Colleges" },
      ];
    }
    return [
      { value: "", label: "All categories" },
      { value: "BOARDING_SCHOOL", label: "Boarding Schools" },
      { value: "MANAGEMENT_COLLEGE", label: "Management Colleges" },
      { value: "ENGINEERING_COLLEGE", label: "Engineering Colleges" },
    ];
  }, [scope]);

  useEffect(() => {
    if (!options.some((option) => option.value === category)) {
      setCategory((options[0]?.value ?? "") as Category);
    }
  }, [category, options]);

  useEffect(() => {
    const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const pauseForReducedMotion = () => {
      if (motionPreference.matches) heroVideo.current?.pause();
    };
    pauseForReducedMotion();
    motionPreference.addEventListener("change", pauseForReducedMotion);
    return () => motionPreference.removeEventListener("change", pauseForReducedMotion);
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      geography.states().then((page) => fetchAllPages(page, 500)),
      geography.cities().then((page) => fetchAllPages(page, 1000)),
    ])
      .then(([stateRows, cityRows]) => {
        if (cancelled) return;
        setStates(stateRows.filter((state) => state.status).sort((left, right) => left.state_name.localeCompare(right.state_name)));
        setCities(cityRows.filter((city) => city.status).sort((left, right) => left.city_name.localeCompare(right.city_name)));
      })
      .catch((reason: unknown) => {
        if (!cancelled) setPlacesError(apiErrorMessage(reason));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const text = query.trim();
    if (text.length < 2) {
      setSchoolsFound([]);
      setPlacesFound([]);
      setError(null);
      setLoading(false);
      return;
    }
    const current = ++request.current;
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError(null);
      searchApi.suggest(text, 6)
        .then((result) => {
          if (current !== request.current) return;
          setSchoolsFound(result.schools);
          setPlacesFound(result.locations);
          setActive(0);
          setOpen(true);
        })
        .catch((reason: unknown) => {
          if (current !== request.current) return;
          setSchoolsFound([]);
          setPlacesFound([]);
          setError(apiErrorMessage(reason));
        })
        .finally(() => {
          if (current === request.current) setLoading(false);
        });
    }, 250);
    return () => window.clearTimeout(timer);
  }, [query]);

  const suggestions = [
    ...placesFound.map((place) => ({ kind: "place" as const, place })),
    ...schoolsFound.map((school) => ({ kind: "school" as const, school })),
  ];

  function goToPlace(place: SearchLocationSuggestion) {
    if (category === "MANAGEMENT_COLLEGE" || category === "ENGINEERING_COLLEGE" || scope === "colleges") {
      const label = category === "ENGINEERING_COLLEGE" ? "engineering college" : category === "MANAGEMENT_COLLEGE" ? "management college" : "college";
      window.location.assign(schoolSearchPath(`${place.name} ${label}`));
      return;
    }
    const boarding = category === "BOARDING_SCHOOL" || scope === "schools";
    window.location.assign(placeListingPath({
      countrySlug: place.country_slug || "india",
      stateSlug: place.kind === "state" ? place.slug : place.state_slug,
      citySlug: place.kind === "city" ? place.slug : place.kind === "locality" ? place.city_slug : null,
      locationSlug: place.kind === "locality" ? place.location_slug || place.slug : null,
      category: boarding ? "residential-school" : null,
    }));
  }

  function goToSchool(school: SearchSchoolSuggestion) {
    window.location.assign(schoolListPath({
      country_slug: school.country_slug,
      state_slug: school.state_slug,
      city_slug: school.city_slug,
      location_slug: school.location_slug,
      slug: school.slug,
      school_name: school.school_name,
      school_types_detail: [],
    }));
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const chosen = suggestions[active];
    if (open && query.trim().length >= 2 && chosen) {
      if (chosen.kind === "place") goToPlace(chosen.place);
      else goToSchool(chosen.school);
      return;
    }
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    if (stateId) params.set("state", stateId);
    if (cityId) params.set("city", cityId);
    const direct = listingPath(category, scope, params);
    if (direct) {
      window.location.assign(direct);
      return;
    }
    if (query.trim()) {
      window.location.assign(schoolSearchPath(query.trim()));
      return;
    }
    const state = states.find((item) => item.state_id === stateId);
    const city = cities.find((item) => item.city_id === cityId);
    if (state) {
      window.location.assign(placeListingPath({
        countrySlug: countrySlugFor(state.country_code, state.country_name),
        stateSlug: state.slug,
        citySlug: city?.slug,
      }));
      return;
    }
    window.location.assign(schoolDirectoryPath());
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (!open || suggestions.length === 0) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((index) => (index + 1) % suggestions.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => (index - 1 + suggestions.length) % suggestions.length);
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  const tabIcon = { schools: School, colleges: GraduationCap, both: LayoutGrid } as const;

  return (
    <section className="ed-hero" id="hero-search" aria-labelledby={`${routerId}-heading`}>
      <Image
        className="ed-hero__photo"
        src="/branding/hero-campus.jpg"
        alt=""
        fill
        priority
        sizes="100vw"
        aria-hidden="true"
      />
      <video
        ref={heroVideo}
        className="ed-hero__video"
        autoPlay
        muted
        loop
        playsInline
        preload="metadata"
        poster="/branding/hero-campus.jpg"
        aria-hidden="true"
        tabIndex={-1}
      >
        <source src="/branding/admissionteam-home-hero.mp4" type="video/mp4" />
      </video>
      <div className="ed-hero__shade" />
      <div className="ed-hero__copy">
        <h1 id={`${routerId}-heading`}>
          Find the Right School or College for a <span>Brighter Future</span>
        </h1>
        <p className="ed-hero__lead">
          Explore top Boarding Schools, Management Colleges and Engineering Colleges across India.
        </p>
        <form className="ed-search ed-search--hero" role="search" onSubmit={onSubmit}>
        <div className="ed-search__tabs" role="tablist" aria-label="Search scope">
          {(["schools", "colleges", "both"] as Scope[]).map((item) => {
            const Icon = tabIcon[item];
            return (
              <button
                key={item}
                type="button"
                role="tab"
                aria-selected={scope === item}
                className={scope === item ? "is-active" : undefined}
                onClick={() => setScope(item)}
              >
                <Icon size={15} aria-hidden />
                {item === "both" ? "Both" : item === "schools" ? "Schools" : "Colleges"}
              </button>
            );
          })}
        </div>
        <div className="ed-search__row">
          <label className="ed-search__field">
            <MapPin size={16} aria-hidden />
            <span className="sr-only">State, city, or institution name</span>
            <input
              value={query}
              placeholder="Search by State, City or Institution Name..."
              aria-autocomplete="list"
              aria-controls={`${routerId}-suggestions`}
              aria-expanded={open && suggestions.length > 0}
              onChange={(event) => {
                setQuery(event.target.value);
                setOpen(true);
              }}
              onFocus={() => setOpen(true)}
              onKeyDown={onKeyDown}
            />
          </label>
          <label className="ed-search__category">
            <span className="sr-only">Category</span>
            <select value={category} onChange={(event) => setCategory(event.target.value as Category)}>
              {options.map((option) => (
                <option key={option.label} value={option.value}>{option.label}</option>
              ))}
            </select>
          </label>
          <button className="ed-search__submit" type="submit">
            <Search size={16} aria-hidden /> Search
          </button>
        </div>
        {placesError && <p className="ed-search__status is-error" role="alert">{placesError}</p>}
        {loading && <p className="ed-search__status">Searching the directory…</p>}
        {error && <p className="ed-search__status is-error" role="alert">{error}</p>}
        {!loading && !error && open && query.trim().length >= 2 && suggestions.length === 0 && (
          <p className="ed-search__status">No matching states, cities, or institutions for this search.</p>
        )}
        {open && suggestions.length > 0 && (
          <div className="ed-suggest" id={`${routerId}-suggestions`} role="listbox">
            {suggestions.map((item, index) => (
              <button
                type="button"
                role="option"
                aria-selected={index === active}
                className={index === active ? "is-active" : undefined}
                key={item.kind === "place" ? `${item.place.kind}-${item.place.slug}` : item.school.school_id}
                onMouseEnter={() => setActive(index)}
                onClick={() => item.kind === "place" ? goToPlace(item.place) : goToSchool(item.school)}
              >
                <span>
                  {item.kind === "place" ? item.place.name : item.school.school_name}
                  <small>
                    {item.kind === "place"
                      ? `${item.place.kind}${typeof item.place.schools_count === "number" ? ` · ${item.place.schools_count} listed` : ""}`
                      : [item.school.city_name, item.school.state_name].filter(Boolean).join(", ")}
                  </small>
                </span>
              </button>
            ))}
          </div>
        )}
        </form>
      </div>
    </section>
  );
}

const CATEGORY_CARDS = [
  { key: "boarding", image: "/branding/category-boarding.jpg", alt: "Boarding school campus illustration, not a listed institution.", title: "Boarding Schools", line: "Nurturing excellence, building character", cta: "Explore schools", href: "/boarding-schools/", icon: School },
  { key: "management", image: "/branding/category-management.jpg", alt: "Management college campus illustration, not a listed institution.", title: "Management Colleges", line: "Shape your career with the best", cta: "Explore colleges", href: "/management-colleges/", icon: Landmark },
  { key: "engineering", image: "/branding/category-engineering.jpg", alt: "Engineering college campus illustration, not a listed institution.", title: "Engineering Colleges", line: "Innovate, learn, and excel", cta: "Explore colleges", href: "/engineering-colleges/", icon: Cog },
];

function CategoryRibbon() {
  return (
    <section className="ed-ribbon" aria-label="Institution categories">
      <div className="ed-wrap ed-ribbon__track">
        {CATEGORY_CARDS.map((card) => (
          <Link className="ed-catcard" href={card.href} key={card.key}>
            <div className="ed-catcard__media">
              <Image src={card.image} alt={card.alt} fill sizes="180px" />
            </div>
            <div className="ed-catcard__body">
              <span className="ed-catcard__icon"><card.icon size={18} aria-hidden /></span>
              <strong>{card.title}</strong>
              <span>{card.line}</span>
              <em>{card.cta} <ArrowRight size={14} aria-hidden /></em>
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}

function FeaturedSpotlight() {
  const rail = useRef<HTMLDivElement>(null);
  const [items, setItems] = useState<SchoolListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      schools.list({ institution_category: "BOARDING_SCHOOL", status: true, page_size: 6, ordering: "-is_featured" }),
      schools.list({ institution_category: "MANAGEMENT_COLLEGE", status: true, page_size: 4, ordering: "-is_featured" }),
      schools.list({ institution_category: "ENGINEERING_COLLEGE", status: true, page_size: 4, ordering: "-is_featured" }),
    ])
      .then((pages) => {
        if (cancelled) return;
        const merged = pages.flatMap((page) => page.results);
        const unique = new Map<string, SchoolListItem>();
        merged.forEach((school) => unique.set(school.school_id, school));
        setItems([...unique.values()].slice(0, 9));
      })
      .catch(() => {
        if (!cancelled) setItems([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function scroll(direction: -1 | 1) {
    const node = rail.current;
    if (!node) return;
    node.scrollBy({ left: direction * 280, behavior: "smooth" });
  }

  return (
    <section className="ed-wrap ed-spotlight" aria-labelledby="featured-institutions">
      <div>
        <h2 id="featured-institutions">Featured Institutions</h2>
        <p>Discover published schools and colleges from the directory.</p>
        <Link href={schoolDirectoryPath()}>View all institutions <ArrowRight size={14} aria-hidden /></Link>
      </div>
      <div className="ed-spotlight__rail-wrap">
        <div className="ed-spotlight__controls">
          <button type="button" onClick={() => scroll(-1)} aria-label="Show previous institutions">
            <ChevronLeft size={18} aria-hidden />
          </button>
          <button type="button" onClick={() => scroll(1)} aria-label="Show more institutions">
            <ChevronRight size={18} aria-hidden />
          </button>
        </div>
        <div className="ed-spotlight__rail" ref={rail}>
          {loading && <p className="ed-spotlight__status">Loading published institutions…</p>}
          {!loading && items.length === 0 && <p className="ed-spotlight__status">No published institutions to show yet.</p>}
          {items.map((school) => {
            const cover = schoolCoverImageUrl(school);
            const rating = school.review_count > 0 && Number(school.average_rating) > 0
              ? Number(school.average_rating)
              : null;
            const badge = rating != null ? "Top rated" : school.review_count > 0 ? "Reviewed" : school.is_featured ? "Featured" : null;
            const place = [school.city_name, school.state_name].filter(Boolean).join(", ");
            return (
              <Link
                className="ed-spot"
                key={school.school_id}
                href={schoolListPath(school)}
              >
                <span className="ed-spot__photo">
                  {cover ? (
                    <Image src={cover} alt="" width={520} height={320} />
                  ) : (
                    <span className="ed-spot__fallback" aria-hidden><Building2 size={22} /></span>
                  )}
                  {badge && <em>{badge}</em>}
                </span>
                <strong>{school.school_name}</strong>
                {place && <small><MapPin size={12} aria-hidden /> {place}</small>}
                {rating != null && (
                  <span className="ed-spot__rating">
                    <Star size={12} aria-hidden /> {rating.toFixed(1)} ({school.review_count} review{school.review_count === 1 ? "" : "s"})
                  </span>
                )}
              </Link>
            );
          })}
        </div>
      </div>
    </section>
  );
}

type ProgrammeChip = {
  name: string;
  count: number;
  href: string;
};

function ProgrammesSection() {
  const [engineering, setEngineering] = useState<ProgrammeChip[]>([]);
  const [management, setManagement] = useState<ProgrammeChip[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [engPage, mgmtPage] = await Promise.all([
          colleges.programs({ category: "ENGINEERING", page_size: 100 }),
          colleges.programs({ category: "MANAGEMENT", page_size: 100 }),
        ]);
        const [engineeringPrograms, managementPrograms] = await Promise.all([
          fetchAllPages(engPage, 100),
          fetchAllPages(mgmtPage, 100),
        ]);
        if (cancelled) return;
        setEngineering(programmeChips(engineeringPrograms, "ENGINEERING"));
        setManagement(programmeChips(managementPrograms, "MANAGEMENT"));
      } catch (reason: unknown) {
        if (!cancelled) setError(apiErrorMessage(reason));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section className="ed-wrap ed-programmes" aria-labelledby="programmes-heading">
      <div className="ed-section-head">
        <div>
          <p className="ed-kicker">Courses</p>
          <h2 id="programmes-heading">Explore engineering and management courses.</h2>
          <p>Course names are taken from published college records. A course appears only when at least one published institution includes it.</p>
        </div>
      </div>
      {loading && <p className="ed-note">Reading published programmes…</p>}
      {error && <p className="ed-empty" role="alert">{error}</p>}
      {!loading && !error && engineering.length === 0 && management.length === 0 && (
        <p className="ed-empty">No programmes are published on the sampled college records yet.</p>
      )}
      <div className="ed-programmes__grid">
        <ProgrammeColumn title="Engineering" items={engineering} href="/engineering-colleges/" />
        <ProgrammeColumn title="Management" items={management} href="/management-colleges/" />
      </div>
    </section>
  );
}

function programmeChips(programs: CollegeProgram[], category: "ENGINEERING" | "MANAGEMENT"): ProgrammeChip[] {
  const institutionsByProgram = new Map<string, Set<string>>();
  programs.forEach((program) => {
    const name = program.program_name?.trim();
    if (!name || !program.institution) return;
    const institutions = institutionsByProgram.get(name) ?? new Set<string>();
    institutions.add(program.institution);
    institutionsByProgram.set(name, institutions);
  });
  const base = category === "ENGINEERING" ? "/engineering-colleges/" : "/management-colleges/";
  return [...institutionsByProgram.entries()]
    .map(([name, institutions]) => [name, institutions.size] as const)
    .sort((left, right) => right[1] - left[1] || left[0].localeCompare(right[0]))
    .slice(0, 8)
    .map(([name, count]) => ({
      name,
      count,
      href: `${base}?course=${encodeURIComponent(name)}`,
    }));
}

function ProgrammeColumn({ title, items, href }: { title: string; items: ProgrammeChip[]; href: string }) {
  return (
    <article>
      <header>
        <h3>{title}</h3>
        <Link href={href}>View colleges</Link>
      </header>
      {items.length === 0 ? (
        <p>No published programme names in this sample.</p>
      ) : (
        <ul>
          {items.map((item) => (
            <li key={item.name}>
              <Link href={item.href}>
                <span>{item.name}</span>
                <small>{item.count} {item.count === 1 ? "college" : "colleges"}</small>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}

const CITY_GRADIENTS = [
  "linear-gradient(135deg, #173F35 0%, #2a6b59 100%)",
  "linear-gradient(135deg, #102E27 0%, #3a4a5c 100%)",
  "linear-gradient(135deg, #1f3b6e 0%, #2c5299 100%)",
  "linear-gradient(135deg, #C6A15B 0%, #a8843a 100%)",
  "linear-gradient(135deg, #A65B45 0%, #7d4436 100%)",
  "linear-gradient(135deg, #173F35 0%, #1f5a6b 100%)",
];

function CITY_SKYLINE() {
  return (
    <svg viewBox="0 0 400 120" preserveAspectRatio="xMidYMax slice" width="100%" height="100%">
      <g fill="currentColor">
        <rect x="0" y="80" width="28" height="40" />
        <rect x="30" y="60" width="22" height="60" />
        <rect x="54" y="90" width="18" height="30" />
        <rect x="74" y="50" width="30" height="70" />
        <polygon points="89,38 74,50 104,50" />
        <rect x="106" y="72" width="20" height="48" />
        <rect x="128" y="55" width="26" height="65" />
        <rect x="156" y="82" width="16" height="38" />
        <rect x="174" y="42" width="34" height="78" />
        <polygon points="191,28 174,42 208,42" />
        <rect x="210" y="68" width="22" height="52" />
        <rect x="234" y="88" width="18" height="32" />
        <rect x="254" y="48" width="30" height="72" />
        <polygon points="269,34 254,48 284,48" />
        <rect x="286" y="74" width="20" height="46" />
        <rect x="308" y="58" width="26" height="62" />
        <rect x="336" y="86" width="18" height="34" />
        <rect x="356" y="52" width="28" height="68" />
        <polygon points="370,38 356,52 384,52" />
        <rect x="386" y="78" width="14" height="42" />
      </g>
    </svg>
  );
}

function PlacesSection() {
  const rail = useRef<HTMLDivElement>(null);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    geography
      .cities()
      .then((page) => fetchAllPages(page, 1000))
      .then((rows) => {
        if (cancelled) return;
        setCities(
          rows
            .filter((city) => city.status && cityDirectoryCount(city) > 0)
            .sort((left, right) => cityDirectoryCount(right) - cityDirectoryCount(left)),
        );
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

  function scroll(direction: -1 | 1) {
    const node = rail.current;
    if (!node) return;
    const amount = Math.max(node.clientWidth * 0.8, 280);
    node.scrollBy({ left: direction * amount, behavior: "smooth" });
  }

  return (
    <section className="ed-cities" id="cities" aria-labelledby="cities-heading">
      <div className="ed-wrap">
        <div className="ed-cities__head">
          <div>
            <p className="ed-kicker">Cities</p>
            <h2 id="cities-heading">Explore by city</h2>
          </div>
          <Link className="ed-cities__all" href="/cities/">All cities <ArrowRight size={16} aria-hidden /></Link>
        </div>

        {loading && <p className="ed-note">Loading cities…</p>}
        {error && <p className="ed-empty" role="alert">{error}</p>}
        {!loading && !error && cities.length === 0 && (
          <p className="ed-empty">No cities are published in the directory yet.</p>
        )}

        {!loading && !error && cities.length > 0 && (
          <div className="ed-cities__viewport">
            <button
              type="button"
              className="ed-cities__arrow ed-cities__arrow--prev"
              aria-label="Show previous cities"
              onClick={() => scroll(-1)}
            >
              <ChevronLeft size={22} aria-hidden />
            </button>
            <div className="ed-cities__rail" ref={rail}>
              {cities.map((city, index) => {
                const countText = [
                  `${city.boarding_schools_count ?? city.schools_count ?? 0} boarding schools`,
                  `${city.colleges_count ?? 0} colleges`,
                ].join(" · ");
                return (
                  <Link
                    key={city.city_id}
                    className="ed-citycard"
                    style={{ ["--city-accent" as string]: CITY_GRADIENTS[index % CITY_GRADIENTS.length] }}
                    href={placeListingPath({
                      countrySlug: city.country_slug || countrySlugFor(city.country_code, city.country_name),
                      stateSlug: city.state_slug || toSeoSlug(city.state_name),
                      citySlug: city.slug,
                    })}
                  >
                    <div className="ed-citycard__copy">
                      <h3>{city.city_name}</h3>
                      <span>{city.state_name.toUpperCase()}</span>
                    </div>
                    <div className="ed-citycard__skyline" aria-hidden>
                      <CITY_SKYLINE />
                    </div>
                    <p className="ed-citycard__count">{countText}</p>
                  </Link>
                );
              })}
            </div>
            <button
              type="button"
              className="ed-cities__arrow ed-cities__arrow--next"
              aria-label="Show more cities"
              onClick={() => scroll(1)}
            >
              <ChevronRight size={22} aria-hidden />
            </button>
          </div>
        )}
      </div>
    </section>
  );
}

function WhySection() {
  const steps = [
    { label: "Register", active: true },
    { label: "Select Course", active: false },
    { label: "Fill Application", active: false },
    { label: "Upload Documents", active: false },
    { label: "Make Payment", active: false },
    { label: "Admission Confirmed", active: false },
  ];

  const points = [
    {
      icon: Target,
      title: "Get Your Career Match",
      text: "Take our free career compass personality quiz and get top career options tailored for you.",
    },
    {
      icon: ClipboardList,
      title: "Apply With One Form",
      text: "One platform to apply to 2000+ esteemed colleges and schools across India.",
    },
    {
      icon: Building2,
      title: "Track applications in one place",
      text: "Apply to and manage all college applications through your personal dashboard.",
    },
    {
      icon: Headset,
      title: "Talk to Admission Experts",
      text: "Get free personalised expert guidance on colleges, courses, and admissions.",
    },
    {
      icon: Timer,
      title: "Easy Apply in 5 mins",
      text: "Fill your college applications in 5 minutes or less with our streamlined process.",
    },
    {
      icon: Award,
      title: "Get Exciting Rewards",
      text: "Win amazing rewards and cash-backs while applying to your dream institutions.",
    },
  ];

  return (
    <section className="ed-why" aria-labelledby="why-heading">
      <div className="ed-wrap">
        <div className="ed-why__header">
          <p className="ed-kicker ed-kicker--light">Why AdmissionTeam</p>
          <h2 id="why-heading">Choosing the right college can be confusing</h2>
          <p className="ed-why__subtitle">
            We&apos;re here to guide you at every step of your college journey.
          </p>
        </div>

        <ol className="ed-why__steps" aria-label="Admission journey steps">
          {steps.map((step, index) => (
            <li
              key={step.label}
              className={`ed-why__step ${step.active ? "is-active" : ""}`}
            >
              <span className="ed-why__step-marker" aria-hidden="true">
                {step.active ? (
                  <BadgeCheck size={18} />
                ) : (
                  <span className="ed-why__step-num">{index + 1}</span>
                )}
              </span>
              <span className="ed-why__step-label">{step.label}</span>
            </li>
          ))}
        </ol>

        <div className="ed-why__grid">
          {points.map((point) => {
            const Icon = point.icon;
            return (
              <article key={point.title}>
                <div className="ed-why__card-body">
                  <div>
                    <h3>{point.title}</h3>
                    <p>{point.text}</p>
                  </div>
                  <span className="ed-why__card-icon" aria-hidden="true">
                    <Icon size={28} />
                  </span>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}

function TrustSection() {
  const items = [
    { icon: ShieldCheck, title: "Trusted directory", text: "Published institution records" },
    { icon: BadgeCheck, title: "Verified institutions", text: "Authentic published information" },
    { icon: Scale, title: "Compare and choose", text: "With the details on file" },
    { icon: Headset, title: "Counselling support", text: "When you want a next step" },
    { icon: LineChart, title: "A clearer shortlist", text: "Built from real profiles" },
  ];
  return (
    <section className="ed-trust" aria-label="How AdmissionTeam helps">
      <div className="ed-wrap ed-trust__row">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <article key={item.title}>
              <Icon size={22} aria-hidden />
              <div>
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

function ComparePromo() {
  return (
    <section className="ed-wrap ed-compare" aria-labelledby="compare-promo">
      <div>
        <p className="ed-kicker">Compare and shortlist</p>
        <h2 id="compare-promo">Keep the institutions you are seriously considering.</h2>
        <p>Add published profiles to a shortlist, then compare the details those records actually contain.</p>
        <div className="ed-hero__actions">
          <Link href="/compare/">Compare institutions</Link>
          <Link href="/compare/?source=shortlist">View shortlist</Link>
        </div>
      </div>
    </section>
  );
}

function ReviewStrip() {
  const [items, setItems] = useState<ReviewListItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    reviews.latest()
      .then((page) => {
        if (cancelled) return;
        setItems(page.results.filter((review) => review.status === "APPROVED" && review.body?.trim()).slice(0, 3));
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(apiErrorMessage(reason));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error || items.length === 0) return null;

  return (
    <section className="ed-wrap ed-reviews" aria-labelledby="reviews-heading">
      <p className="ed-kicker">Reviews</p>
      <h2 id="reviews-heading">What families have published.</h2>
      <div className="ed-reviews__grid">
        {items.map((review) => (
          <blockquote key={review.review_id}>
            <p>{review.body}</p>
            <footer>
              {review.author_name || "Parent"}
              {review.school_name ? ` · ${review.school_name}` : ""}
              {Number.isFinite(review.rating) ? ` · ${review.rating}/5` : ""}
            </footer>
          </blockquote>
        ))}
      </div>
    </section>
  );
}

