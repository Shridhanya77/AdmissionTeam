"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import {
  ArrowRight,
  BadgeCheck,
  ChevronLeft,
  ChevronRight,
  CircleUserRound,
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
} from "lucide-react";
import CounsellingSection from "@/components/home/CounsellingSection";
import DiscoverySections from "@/components/home/DiscoverySections";
import CityInstitutionExplorer from "@/components/home/CityInstitutionExplorer";
import FeaturedInstitutionGallery from "@/components/home/FeaturedInstitutionGallery";
import { reviews, type ReviewListItem } from "@/lib/api";
import {
  apiErrorMessage,
  fetchAllPages,
  geography,
  searchApi,
  schools,
  type CityListItem,
  type SearchLocationSuggestion,
  type SearchSchoolSuggestion,
  type SchoolFAQListItem,
  type StateListItem,
} from "@/lib/api";
import { placeListingPath, schoolDirectoryFilteredPath, schoolDirectoryPath, schoolListPath, schoolSearchPath } from "@/lib/school-urls";
import { collegeCityPath, collegeDirectoryPath } from "@/lib/college-urls";
import { mergeCityDirectoryRows, type CityDirectoryCard } from "@/lib/city-directory";
import { toSeoSlug } from "@/lib/seo-slugs";
import LocationSelectionModal from "@/components/home/LocationSelectionModal";
import type { LocationCategory } from "@/lib/location-preferences";
import SchoolFaqList from "@/components/SchoolFaqList";
import HomepageBanners from "@/components/home/HomepageBanners";
import { useCmsText, useSectionEnabled } from "@/components/contact/CategoryContact";
import ReadMore from "@/components/ReadMore";
import { useCmsConfig } from "@/components/CmsConfigProvider";
import type { CmsSectionStyle } from "@/lib/cms";

type Scope = "schools" | "colleges" | "both";
type Category = "" | "BOARDING_SCHOOL" | "MANAGEMENT_COLLEGE" | "ENGINEERING_COLLEGE";
const HOME_FAQ_FALLBACKS: SchoolFAQListItem[] = [
  {
    faq_id: "home-faq-boarding-schools",
    question: "How can I find the right boarding school?",
    answer: "Browse boarding schools by location, education board, classes, and published facilities. Open a school profile to review the details available to families.",
    category: "FINDING",
  },
  {
    faq_id: "home-faq-engineering-colleges",
    question: "How can I compare engineering colleges?",
    answer: "Explore engineering colleges by location and course, then compare published admissions, fee, and institution details before contacting a college.",
    category: "FINDING",
  },
  {
    faq_id: "home-faq-management-colleges",
    question: "How can I explore management colleges?",
    answer: "Use the management college directory to browse by location and course, and review each college's published profile and admissions information.",
    category: "FINDING",
  },
  {
    faq_id: "home-faq-compare",
    question: "Can I compare schools and colleges on AdmissionTeam?",
    answer: "Yes. Add published profiles to compare available locations, courses or classes, fees, facilities, and admission information side by side.",
    category: "FINDING",
  },
  {
    faq_id: "home-faq-published-information",
    question: "Are fees and admission details guaranteed to be current?",
    answer: "AdmissionTeam displays information supplied or published by institutions. Confirm current fees, eligibility, and deadlines with the school or college before applying.",
    category: "FEES",
  },
  {
    faq_id: "home-faq-counselling",
    question: "What kind of guidance can I request?",
    answer: "Request admission counselling, course-selection guidance, or help choosing a college. Choose the relevant institution category and location when you submit your request.",
    category: "GENERAL",
  },
];

function normalizeHomeFaqBrand(item: SchoolFAQListItem): SchoolFAQListItem {
  const normalize = (text: string) => text.replace(/\b(?:BoardingEdu|Campus Bells)\b/gi, "AdmissionTeam");
  return {
    ...item,
    question: normalize(item.question),
    answer: normalize(item.answer),
  };
}

function countrySlugFor(countryCode?: string, countryName?: string) {
  if ((countryCode ?? "").toUpperCase() === "IN" || (countryName ?? "").toLowerCase() === "india") {
    return "india";
  }
  return toSeoSlug(countryName || "india");
}

function listingPath(
  category: Category,
  scope: Scope,
  params: URLSearchParams,
  states: StateListItem[],
  cities: CityListItem[],
) {
  const filters: Record<string, string> = {};
  const query = params.get("q");
  if (query) filters[category === "ENGINEERING_COLLEGE" || category === "MANAGEMENT_COLLEGE" ? "search" : "q"] = query;
  const state = states.find((item) => item.state_id === params.get("state"));
  const city = cities.find((item) => item.city_id === params.get("city"));
  if (state) filters.state = state.slug || toSeoSlug(state.state_name);
  if (city) filters.city = city.slug || toSeoSlug(city.city_name);
  if (category === "BOARDING_SCHOOL" || (scope === "schools" && !category)) {
    return schoolDirectoryFilteredPath(filters);
  }
  if (category === "ENGINEERING_COLLEGE") return collegeDirectoryPath("ENGINEERING", filters);
  if (category === "MANAGEMENT_COLLEGE") return collegeDirectoryPath("MANAGEMENT", filters);
  return "";
}

export default function AdmissionHome() {
  const showHero = useSectionEnabled("homepage-hero");
  const showBanners = useSectionEnabled("homepage-banners");
  const showCategories = useSectionEnabled("homepage-categories");
  const showTrust = useSectionEnabled("homepage-trust");
  const showPlaces = useSectionEnabled("homepage-places");
  const showDiscovery = useSectionEnabled("homepage-discovery");
  const showCompare = useSectionEnabled("homepage-compare");
  const showCounselling = useSectionEnabled("homepage-counselling");
  const showReviews = useSectionEnabled("homepage-reviews");
  const showFaqs = useSectionEnabled("homepage-faqs");
  const showGuide = useSectionEnabled("homepage-guide");
  const [locationPickerOpen, setLocationPickerOpen] = useState(false);
  const [locationCategory, setLocationCategory] = useState<LocationCategory>("BOARDING_SCHOOL");
  const openLocationPicker = (category: LocationCategory) => {
    setLocationCategory(category);
    setLocationPickerOpen(true);
  };

  return (
    <main className="ed-home">
      {showHero && <HeroSearch
        locationPickerOpen={locationPickerOpen}
        onOpenLocationPicker={openLocationPicker}
      />}
      {showBanners && <HomepageBanners />}
      {showCategories && <CategoryRibbon onOpenLocationPicker={openLocationPicker} />}
      <LocationSelectionModal
        open={locationPickerOpen}
        initialCategory={locationCategory}
        onClose={() => setLocationPickerOpen(false)}
      />
      {showTrust && <TrustSection />}
      {showDiscovery && <FeaturedInstitutionGallery />}
      {showPlaces && <PlacesSection />}
      {showPlaces && <CityInstitutionExplorer />}
      {showDiscovery && <DiscoverySections showFeatured={false} />}
      {showCompare && <ComparePromo />}
      {showCompare && <QuickActionStrip />}
      {showCounselling && <section className="ed-counsel" aria-label="Admission counselling">
        <div className="ed-wrap">
          <CounsellingSection />
        </div>
      </section>}
      {showReviews && <ReviewStrip />}
      {showGuide && <HomeSeoGuide />}
      {showFaqs && <ManagedHomeFAQs />}
    </main>
  );
}

function HomeSeoGuide() {
  const heading = useCmsText("homepage-seo-heading", "How to use AdmissionTeam");
  const intro = useCmsText(
    "homepage-seo-intro",
    "AdmissionTeam helps families compare published boarding schools, engineering colleges, and management colleges.",
  );
  const body = useCmsText(
    "homepage-seo-body",
    "Start with a category, then narrow by state, city, board, or course. Each listing shows institutions that have a published profile.",
  );
  return (
    <section className="at-seo-guide" aria-labelledby="home-seo-guide-heading">
      <p className="at-kicker">Guide</p>
      <h2 id="home-seo-guide-heading">{heading}</h2>
      <p>{intro}</p>
      <ReadMore text={body} title={heading} limit={220} />
    </section>
  );
}

function ManagedHomeFAQs() {
  const faqDescription = useCmsText(
    "homepage-faq-description",
    "Answers about boarding schools, engineering colleges, management colleges, and getting started.",
  );
  const faqEyebrow = useCmsText("homepage-faq-kicker", "FAQ");
  const faqHeading = useCmsText("homepage-faq-heading", "Questions parents search for");
  const [items, setItems] = useState<SchoolFAQListItem[]>(HOME_FAQ_FALLBACKS);

  useEffect(() => {
    let active = true;
    schools.faqs({ page_scope: "HOME", institution_type: "ALL" })
      .then((rows) => {
        if (active && rows.length) {
          const unique = new Set<string>();
          const combined = [...HOME_FAQ_FALLBACKS, ...rows.map(normalizeHomeFaqBrand)]
            .filter((item) => {
              const key = item.question.trim().toLowerCase();
              if (unique.has(key)) return false;
              unique.add(key);
              return true;
            });
          setItems(combined.slice(0, 8));
        }
      })
      .catch((reason: unknown) => {
        console.error("Could not load homepage FAQs.", reason);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <SchoolFaqList
      variant="home"
      schoolName="schools and colleges"
      city="India"
      items={items}
      description={faqDescription}
      eyebrow={faqEyebrow}
      heading={faqHeading}
      contactEmail="contact@admissionteam.com"
    />
  );
}

function HeroHeading({ id }: { id: string }) {
  const heading = useCmsText(
    "homepage-heading",
    "Find the Right School or College for a Brighter Future",
  );
  const accent = "Brighter Future";
  const index = heading.lastIndexOf(accent);
  return (
    <h1 id={id} className="line-clamp-3">
      {index >= 0 ? (
        <>
          {heading.slice(0, index)}
          <span>{accent}</span>
        </>
      ) : heading}
    </h1>
  );
}

function HeroSearch({
  locationPickerOpen,
  onOpenLocationPicker,
}: {
  locationPickerOpen: boolean;
  onOpenLocationPicker: (category: LocationCategory) => void;
}) {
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
  const heroVideoRef = useRef<HTMLVideoElement>(null);
  const lead = useCmsText(
    "homepage-lead",
    "Explore top Boarding Schools, Management Colleges and Engineering Colleges across India.",
  );
  const searchPlaceholder = useCmsText(
    "homepage-search-placeholder",
    "Search by State, City or Institution Name...",
  );
  const searchButton = useCmsText("homepage-search-button", "Search");
  const heroEyebrow = useCmsText("homepage-hero-eyebrow", "Find your next step");
  const cms = useCmsConfig();
  const heroStyle = cms?.section_styles?.find((item) => item.key === "homepage-hero");
  const heroImage = typeof cms?.branding.hero_image === "string" && cms.branding.hero_image
    ? cms.branding.hero_image
    : "/branding/hero-campus.jpg";
  const heroVideoUrl = typeof cms?.branding.hero_video === "string" && cms.branding.hero_video
    ? cms.branding.hero_video
    : "/branding/admissionteam-home-hero.mp4";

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
      if (motionPreference.matches) heroVideoRef.current?.pause();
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
    const direct = listingPath(category, scope, params, states, cities);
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
  const locationCategory: LocationCategory =
    category === "ENGINEERING_COLLEGE"
      ? "ENGINEERING_COLLEGE"
      : category === "MANAGEMENT_COLLEGE"
        ? "MANAGEMENT_COLLEGE"
        : "BOARDING_SCHOOL";

  return (
    <section className="ed-hero" id="hero-search" aria-labelledby={`${routerId}-heading`} style={heroStyleVars(heroStyle)}>
      <Image
        className="ed-hero__photo"
        src={heroImage}
        alt=""
        fill
        priority
        sizes="100vw"
        aria-hidden="true"
        unoptimized={heroImage.startsWith("http")}
      />
      <video
        ref={heroVideoRef}
        className="ed-hero__video"
        autoPlay
        muted
        loop
        playsInline
        preload="metadata"
        poster={heroImage}
        aria-hidden="true"
        tabIndex={-1}
      >
        <source src={heroVideoUrl} type="video/mp4" />
      </video>
      <div className="ed-hero__shade" />
      <div className="ed-hero__copy">
        <p className="ed-kicker">{heroEyebrow}</p>
        <HeroHeading id={`${routerId}-heading`} />
        <p className="ed-hero__lead line-clamp-3">{lead}</p>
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
          <div className="ed-search__field">
            <button
              className="ed-search__location-trigger"
              type="button"
              aria-label="Select your location"
              aria-haspopup="dialog"
              aria-expanded={locationPickerOpen}
              aria-controls="ed-location-picker"
              onClick={() => onOpenLocationPicker(locationCategory)}
            >
              <MapPin size={16} aria-hidden="true" />
            </button>
            <label className="sr-only" htmlFor={`${routerId}-location-search`}>
              State, city, or institution name
            </label>
            <input
              id={`${routerId}-location-search`}
              role="combobox"
              aria-haspopup="listbox"
              value={query}
              placeholder={searchPlaceholder}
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
          </div>
          <label className="ed-search__category">
            <span className="sr-only">Category</span>
            <select
              value={category}
              onChange={(event) => {
                const nextCategory = event.target.value as Category;
                setCategory(nextCategory);
                onOpenLocationPicker(
                  nextCategory === "ENGINEERING_COLLEGE"
                    ? "ENGINEERING_COLLEGE"
                    : nextCategory === "MANAGEMENT_COLLEGE"
                      ? "MANAGEMENT_COLLEGE"
                      : "BOARDING_SCHOOL",
                );
              }}
            >
              {options.map((option) => (
                <option key={option.label} value={option.value}>{option.label}</option>
              ))}
            </select>
          </label>
          <button className="ed-search__submit" type="submit">
            <Search size={16} aria-hidden /> {searchButton}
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

function heroStyleVars(style: CmsSectionStyle | undefined): CSSProperties {
  if (!style) return {};
  const vars: Record<string, string> = {};
  if (style.heading_color) vars["--hero-heading"] = style.heading_color;
  if (style.text_color) vars["--hero-text"] = style.text_color;
  if (style.button_background) vars["--hero-button-bg"] = style.button_background;
  if (style.button_text) vars["--hero-button-text"] = style.button_text;
  if (style.button_hover_background) vars["--hero-button-hover-bg"] = style.button_hover_background;
  if (style.button_hover_text) vars["--hero-button-hover-text"] = style.button_hover_text;
  if (style.overlay_color) vars["--hero-shade"] = style.overlay_color;
  if (style.background_color) vars.backgroundColor = style.background_color;
  return vars as CSSProperties;
}

const CATEGORY_CARDS = [
  { key: "boarding", category: "BOARDING_SCHOOL", image: "/branding/category-boarding.jpg", alt: "Boarding school campus illustration, not a listed institution.", title: "Boarding Schools", line: "Nurturing excellence, building character", cta: "Explore schools", icon: School },
  { key: "management", category: "MANAGEMENT_COLLEGE", image: "/branding/category-management.jpg", alt: "Management college campus illustration, not a listed institution.", title: "Management Colleges", line: "Shape your career with the best", cta: "Explore colleges", icon: Landmark },
  { key: "engineering", category: "ENGINEERING_COLLEGE", image: "/branding/category-engineering.jpg", alt: "Engineering college campus illustration, not a listed institution.", title: "Engineering Colleges", line: "Innovate, learn, and excel", cta: "Explore colleges", icon: Cog },
] as const;

function CategoryRibbon({
  onOpenLocationPicker,
}: {
  onOpenLocationPicker: (category: LocationCategory) => void;
}) {
  const cms = useCmsConfig();
  const heading = useCmsText("homepage-category-heading", "Explore schools and colleges");
  const cardCopy = {
    boarding: {
      title: useCmsText("home-card-boarding-title", "Boarding Schools"),
      line: useCmsText("home-card-boarding-line", "Nurturing excellence, building character"),
      cta: useCmsText("home-card-boarding-cta", "Explore schools"),
    },
    management: {
      title: useCmsText("home-card-management-title", "Management Colleges"),
      line: useCmsText("home-card-management-line", "Shape your career with the best"),
      cta: useCmsText("home-card-management-cta", "Explore colleges"),
    },
    engineering: {
      title: useCmsText("home-card-engineering-title", "Engineering Colleges"),
      line: useCmsText("home-card-engineering-line", "Innovate, learn, and excel"),
      cta: useCmsText("home-card-engineering-cta", "Explore colleges"),
    },
  };
  return (
    <section className="ed-ribbon" aria-label="Institution categories">
      <div className="ed-wrap">
        <h2>{heading}</h2>
      </div>
      <div className="ed-wrap ed-ribbon__track">
        {CATEGORY_CARDS.filter((card) =>
          !cms?.categories || cms.categories.some((item) => item.category === card.category),
        ).map((card) => {
          const category = cms?.categories?.find((item) => item.category === card.category && item.is_active);
          const titleKey = `home-card-${card.key}-title`;
          const lineKey = `home-card-${card.key}-line`;
          const ctaKey = `home-card-${card.key}-cta`;
          const title = cms?.content?.find((field) => field.key === titleKey)?.value || category?.display_name || cardCopy[card.key].title;
          const line = cms?.content?.find((field) => field.key === lineKey)?.value || category?.subtitle || cardCopy[card.key].line;
          const cta = cms?.content?.find((field) => field.key === ctaKey)?.value || category?.cta_text || cardCopy[card.key].cta;
          return (
            <button
              type="button"
              className="ed-catcard"
              aria-haspopup="dialog"
              aria-controls="ed-location-picker"
              onClick={() => category?.cta_url
                ? window.location.assign(category.cta_url)
                : onOpenLocationPicker(card.category)}
              key={card.key}
            >
              <span className="ed-catcard__media">
                <Image src={category?.banner || card.image} alt={category?.display_name || card.alt} fill sizes="180px" unoptimized={Boolean(category?.banner?.startsWith("http"))} />
              </span>
              <span className="ed-catcard__body">
                <span className="ed-catcard__icon"><card.icon size={18} aria-hidden /></span>
                <strong>{title}</strong>
                <span>{line}</span>
                <span className="ed-catcard__action">{cta} <ArrowRight size={14} aria-hidden /></span>
              </span>
            </button>
          );
        })}
      </div>
    </section>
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
  const kicker = useCmsText("homepage-places-kicker", "Find your place");
  const heading = useCmsText("homepage-places-heading", "Explore top cities and states");
  const allCities = useCmsText("homepage-places-link", "All cities");
  const rail = useRef<HTMLDivElement>(null);
  const [cities, setCities] = useState<CityDirectoryCard[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    geography
      .cities()
      .then((page) => fetchAllPages(page, 1000))
      .then((rows) => {
        if (cancelled) return;
        setCities(mergeCityDirectoryRows(rows));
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
            <p className="ed-kicker">{kicker}</p>
            <h2 id="cities-heading">{heading}</h2>
          </div>
          <Link className="ed-cities__all" href="/cities/">{allCities} <ArrowRight size={16} aria-hidden /></Link>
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
              {cities.map((entry, index) => {
                const schoolCity = entry.schoolCity;
                const collegeCity = entry.collegeCity;
                const boardingSchoolsPath = placeListingPath({
                  countrySlug: schoolCity.country_slug || countrySlugFor(schoolCity.country_code, schoolCity.country_name),
                  stateSlug: schoolCity.state_slug || toSeoSlug(schoolCity.state_name),
                  citySlug: schoolCity.slug,
                  category: "residential-school",
                });
                const collegesPath = collegeCityPath(
                  collegeCity.state_slug || toSeoSlug(collegeCity.state_name),
                  collegeCity.slug || toSeoSlug(collegeCity.city_name),
                );
                return (
                  <article
                    key={entry.key}
                    className="ed-citycard"
                    style={{ ["--city-accent" as string]: CITY_GRADIENTS[index % CITY_GRADIENTS.length] }}
                  >
                    <div className="ed-citycard__copy">
                      <h3>{entry.cityName}</h3>
                      <span>{entry.stateName.toUpperCase()}</span>
                    </div>
                    <div className="ed-citycard__skyline" aria-hidden>
                      <CITY_SKYLINE />
                    </div>
                    <div className="ed-citycard__counts">
                      <Link
                        className="ed-citycard__count"
                        href={boardingSchoolsPath}
                        aria-label={`Browse ${entry.boardingSchools} boarding schools in ${entry.cityName}`}
                      >
                        {entry.boardingSchools} boarding schools
                      </Link>
                      <Link
                        className="ed-citycard__college-total"
                        href={collegesPath}
                        aria-label={`Browse ${entry.colleges} colleges in ${entry.cityName}`}
                      >
                        {entry.colleges} colleges
                      </Link>
                    </div>
                  </article>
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

function QuickActionStrip() {
  const actions = [
    { icon: Search, title: "Explore", detail: "Browse schools and colleges.", href: "/schools/" },
    { icon: Scale, title: "Compare", detail: "Review your shortlisted options.", href: "/compare/" },
    { icon: Headset, title: "Get guidance", detail: "Talk with an AdmissionTeam counsellor.", href: "#counselling" },
  ];
  return (
    <section className="ed-wrap ed-quick-actions" aria-label="Quick ways to use AdmissionTeam">
      {actions.map(({ icon: Icon, title, detail, href }) => (
        <Link className="ed-quick-actions__item" href={href} key={title}>
          <span className="ed-quick-actions__icon" aria-hidden="true"><Icon size={18} /></span>
          <span className="ed-quick-actions__copy">
            <strong>{title}</strong>
            <span>{detail}</span>
          </span>
          <ArrowRight className="ed-quick-actions__arrow" size={17} aria-hidden="true" />
        </Link>
      ))}
    </section>
  );
}

function TrustSection() {
  const heading = useCmsText("homepage-trust-heading", "A clearer way to choose");
  const items = [
    { icon: ShieldCheck, title: "Trusted directory", text: "Published institution records" },
    { icon: BadgeCheck, title: "Verified institutions", text: "Authentic published information" },
    { icon: Scale, title: "Compare and choose", text: "With the details on file" },
    { icon: Headset, title: "Counselling support", text: "When you want a next step" },
    { icon: LineChart, title: "A clearer shortlist", text: "Built from real profiles" },
  ];
  return (
    <section className="ed-trust" aria-label="How AdmissionTeam helps">
      <div className="ed-wrap"><h2>{heading}</h2></div>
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
  const kicker = useCmsText("homepage-compare-kicker", "Compare and shortlist");
  const heading = useCmsText("homepage-compare-heading", "Keep the institutions you are seriously considering.");
  const description = useCmsText("homepage-compare-description", "Add published profiles to a shortlist, then compare the details those records actually contain.");
  const compareLabel = useCmsText("homepage-compare-primary-cta", "Compare institutions");
  const shortlistLabel = useCmsText("homepage-compare-secondary-cta", "View shortlist");
  return (
    <section className="ed-wrap ed-compare" aria-labelledby="compare-promo">
      <div>
        <p className="ed-kicker">{kicker}</p>
        <h2 id="compare-promo">{heading}</h2>
        <p>{description}</p>
        <div className="ed-hero__actions">
          <Link href="/compare/">{compareLabel}</Link>
          <Link href="/compare/?source=shortlist">{shortlistLabel}</Link>
        </div>
      </div>
    </section>
  );
}

function ReviewStrip() {
  const kicker = useCmsText("homepage-reviews-kicker", "Reviews");
  const heading = useCmsText("homepage-reviews-heading", "What families have published.");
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
      <p className="ed-kicker">{kicker}</p>
      <h2 id="reviews-heading">{heading}</h2>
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

