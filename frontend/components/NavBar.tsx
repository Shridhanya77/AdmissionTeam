"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";
import {
  ArrowRight,
  BookOpen,
  ChevronDown,
  GraduationCap,
  Headset,
  LayoutDashboard,
  ListPlus,
  Mail,
  Megaphone,
  Menu,
  School,
  Search,
  UserPlus,
  X,
} from "lucide-react";
import { useAuth, dashboardPathForRole } from "@/lib/auth";
import { requestSearchPalette } from "@/lib/search-palette";
import { geography, type CityListItem } from "@/lib/api";
import { placeListingPath, schoolDirectoryPath } from "@/lib/school-urls";
import { collegeDirectoryPath } from "@/lib/college-urls";
import { toSeoSlug } from "@/lib/seo-slugs";
import { useCmsConfig } from "@/components/CmsConfigProvider";

type MenuKey = "explore" | "institutions" | "counselling";

/** Popular destinations shown in the Explore mega menu (order defines display order). */
const POPULAR_CITY_NAMES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
  "Kolkata",
  "Pune",
  "Ahmedabad",
];

const COLLEGE_DIRECTORY_LINKS = [
  { label: "Engineering colleges", href: collegeDirectoryPath("ENGINEERING") },
  { label: "Management colleges", href: collegeDirectoryPath("MANAGEMENT") },
];

/** Module-level cache so popular cities are only resolved once per session. */
let popularCityCache: CityListItem[] | null = null;

function countrySlugFor(city: CityListItem): string {
  if (city.country_slug) return city.country_slug;
  if ((city.country_code ?? "").toUpperCase() === "IN" || city.country_name.toLowerCase() === "india") {
    return "india";
  }
  return toSeoSlug(city.country_name || "india");
}

function usePopularCities(active: boolean): CityListItem[] {
  const [cities, setCities] = useState<CityListItem[]>(popularCityCache ?? []);

  useEffect(() => {
    if (!active || popularCityCache) return;
    let cancelled = false;
    const load = async () => {
      const results = await Promise.all(
        POPULAR_CITY_NAMES.map((name) =>
          geography
            .searchCities(name)
            .then((page) =>
              page.results.find(
                (city) => city.status && city.city_name.toLowerCase() === name.toLowerCase(),
              ) ?? null,
            )
            .catch(() => null),
        ),
      );
      if (cancelled) return;
      const found = results.filter((city): city is CityListItem => Boolean(city));
      if (found.length) {
        popularCityCache = found;
        setCities(found);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [active]);

  return cities;
}

function citySchoolHref(city: CityListItem): string {
  return placeListingPath({
    countrySlug: countrySlugFor(city),
    stateSlug: city.state_slug || toSeoSlug(city.state_name),
    citySlug: city.slug,
  });
}

function cityCollegeHref(city: CityListItem): string {
  return collegeDirectoryPath("ENGINEERING", {
    state: toSeoSlug(city.state_slug || city.state_name),
    city: toSeoSlug(city.slug || city.city_name),
  });
}

export default function NavBar(): JSX.Element {
  const pathname = usePathname() ?? "/";
  const cms = useCmsConfig();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openMenu, setOpenMenu] = useState<MenuKey | null>(null);
  const [mobileSection, setMobileSection] = useState<MenuKey | null>(null);
  const headerRef = useRef<HTMLElement>(null);

  const exploreActive = openMenu === "explore";
  const popularCities = usePopularCities(exploreActive);

  const isInstitutionAdmin =
    user?.role === "SCHOOL_ADMIN" || user?.role === "STAFF_ADMIN" || user?.role === "SUPER_ADMIN";

  const exploreActiveLink = pathname.startsWith("/states") || pathname.startsWith("/cities") ||
    pathname.startsWith("/schools") || pathname.startsWith("/boarding-schools") ||
    pathname.startsWith("/colleges") || pathname.startsWith("/engineering-colleges") ||
    pathname.startsWith("/management-colleges");
  const institutionsActive = pathname.startsWith("/signup/school") || pathname.startsWith("/dashboard/school");
  const counsellingActive = pathname.startsWith("/counselling");

  function openSearch() {
    setMobileOpen(false);
    setOpenMenu(null);
    requestSearchPalette();
  }

  useEffect(() => {
    function dismissMenu(event: PointerEvent) {
      if (event.target instanceof Node && !headerRef.current?.contains(event.target)) {
        setOpenMenu(null);
      }
    }

    function closeOnEscape(event: globalThis.KeyboardEvent) {
      if (event.key === "Escape") {
        setOpenMenu(null);
        setMobileOpen(false);
      }
    }

    document.addEventListener("pointerdown", dismissMenu);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", dismissMenu);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, []);

  useEffect(() => {
    setOpenMenu(null);
    setMobileOpen(false);
  }, [pathname]);

  const menuHandlers = (key: MenuKey) => ({
    onKeyDown: (event: ReactKeyboardEvent<HTMLDivElement>) => {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        const menu = event.currentTarget;
        setOpenMenu(key);
        window.requestAnimationFrame(() => {
          menu.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
        });
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        const menu = event.currentTarget;
        setOpenMenu(key);
        window.requestAnimationFrame(() => {
          const items = menu.querySelectorAll<HTMLElement>('[role="menuitem"]');
          items.item(items.length - 1)?.focus();
        });
      }
    },
  });

  const cityList = useMemo(() => popularCities, [popularCities]);

  return (
    <header ref={headerRef} className="site-header site-header--sticky site-header--admission">
      <Link href="/" className="brand at-brand" aria-label="AdmissionTeam.com home">
        <Image
          className="brand__image at-brand__image"
          src={
            typeof cms?.branding.header_logo === "string" && cms.branding.header_logo
              ? cms.branding.header_logo
              : typeof cms?.branding.logo === "string" && cms.branding.logo
                ? cms.branding.logo
                : "/branding/admissionteam-logo.png"
          }
          alt={
            typeof cms?.branding.brand_name === "string"
              ? `${cms.branding.brand_name} — logo`
              : "AdmissionTeam — Discover, Compare, Get Admitted"
          }
          width={2146}
          height={733}
          unoptimized
          priority
        />
      </Link>

      <nav className="site-header__nav" aria-label="Primary">
        {/* ---------------- Explore ---------------- */}
        <div className="at-nav__menu" {...menuHandlers("explore")}>
          <button
            className={`at-nav__button${exploreActiveLink ? " is-active" : ""}`}
            type="button"
            aria-expanded={openMenu === "explore"}
            aria-haspopup="true"
            onClick={() => setOpenMenu((current) => current === "explore" ? null : "explore")}
          >
            Explore
            <ChevronDown size={14} aria-hidden />
          </button>
          {openMenu === "explore" && (
            <div className="at-nav__panel at-mega at-mega--explore" role="menu">
              <div className="at-explore__grid">
                <section className="at-explore__col">
                  <h3 className="at-explore__title">
                    <School size={16} aria-hidden /> Schools
                  </h3>
                  <p className="at-explore__label">Popular cities</p>
                  <ul className="at-explore__list">
                    {cityList.length === 0 && (
                      <li className="at-explore__muted">Resolving cities…</li>
                    )}
                    {cityList.map((city) => (
                      <li key={`school-${city.city_id}`}>
                        <Link href={citySchoolHref(city)} role="menuitem" onClick={() => setOpenMenu(null)}>
                          Boarding schools in {city.city_name}
                        </Link>
                      </li>
                    ))}
                  </ul>
                  <Link
                    className="at-explore__cta"
                    href={schoolDirectoryPath()}
                    role="menuitem"
                    onClick={() => setOpenMenu(null)}
                  >
                    Search All Schools <ArrowRight size={14} aria-hidden />
                  </Link>
                </section>

                <section className="at-explore__col">
                  <h3 className="at-explore__title">
                    <GraduationCap size={16} aria-hidden /> Colleges
                  </h3>
                  <p className="at-explore__label">Popular cities</p>
                  <ul className="at-explore__list">
                    {cityList.length === 0 && (
                      <li className="at-explore__muted">Resolving cities…</li>
                    )}
                    {cityList.map((city) => (
                      <li key={`college-${city.city_id}`}>
                        <Link href={cityCollegeHref(city)} role="menuitem" onClick={() => setOpenMenu(null)}>
                          Engineering colleges in {city.city_name}
                        </Link>
                      </li>
                    ))}
                  </ul>
                  <div className="at-explore__ctas">
                    <Link href={collegeDirectoryPath("ENGINEERING")} role="menuitem" onClick={() => setOpenMenu(null)}>
                      Search Engineering Colleges
                    </Link>
                    <Link href={collegeDirectoryPath("MANAGEMENT")} role="menuitem" onClick={() => setOpenMenu(null)}>
                      Search Management Colleges
                    </Link>
                    <Link href="/colleges/" role="menuitem" onClick={() => setOpenMenu(null)}>
                      Explore All Colleges
                    </Link>
                  </div>
                </section>

                <section className="at-explore__col">
                  <h3 className="at-explore__title">
                    <BookOpen size={16} aria-hidden /> College directories
                  </h3>
                  <ul className="at-explore__list">
                    {COLLEGE_DIRECTORY_LINKS.map((course) => (
                      <li key={course.label}>
                        <Link href={course.href} role="menuitem" onClick={() => setOpenMenu(null)}>
                          {course.label}
                        </Link>
                      </li>
                    ))}
                  </ul>
                  <Link
                    className="at-explore__cta"
                    href="/colleges/"
                    role="menuitem"
                    onClick={() => setOpenMenu(null)}
                  >
                    Browse all colleges <ArrowRight size={14} aria-hidden />
                  </Link>
                </section>
              </div>
              <div className="at-explore__foot">
                <Link href="/cities/" role="menuitem" onClick={() => setOpenMenu(null)}>
                  View All Cities <ArrowRight size={14} aria-hidden />
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* ---------------- For Institutions ---------------- */}
        <div className="at-nav__menu" {...menuHandlers("institutions")}>
          <button
            className={`at-nav__button${institutionsActive ? " is-active" : ""}`}
            type="button"
            aria-expanded={openMenu === "institutions"}
            aria-haspopup="true"
            onClick={() => setOpenMenu((current) => current === "institutions" ? null : "institutions")}
          >
            For Institutions
            <ChevronDown size={14} aria-hidden />
          </button>
          {openMenu === "institutions" && (
            <div className="at-nav__panel at-mega at-mega--inst" role="menu">
              <div className="at-inst__grid">
                <section className="at-inst__col">
                  <h3 className="at-explore__title">
                    <School size={16} aria-hidden /> For Schools
                  </h3>
                  <ul className="at-explore__list">
                    <li><Link href="/signup/school/" role="menuitem" onClick={() => setOpenMenu(null)}>List Your Boarding School</Link></li>
                    <li><Link href="/signup/school/" role="menuitem" onClick={() => setOpenMenu(null)}>School Registration</Link></li>
                    {isInstitutionAdmin && (
                      <>
                        <li><Link href="/dashboard/school/" role="menuitem" onClick={() => setOpenMenu(null)}>School Dashboard</Link></li>
                        <li><Link href="/dashboard/school/profile/" role="menuitem" onClick={() => setOpenMenu(null)}>Manage School Profile</Link></li>
                        <li><Link href="/dashboard/school/enquiries/" role="menuitem" onClick={() => setOpenMenu(null)}>Manage Enquiries</Link></li>
                      </>
                    )}
                  </ul>
                </section>

                <section className="at-inst__col">
                  <h3 className="at-explore__title">
                    <GraduationCap size={16} aria-hidden /> For Colleges
                  </h3>
                  <ul className="at-explore__list">
                    <li><Link href="/signup/school/?type=ENGINEERING_COLLEGE" role="menuitem" onClick={() => setOpenMenu(null)}>List Your Engineering College</Link></li>
                    <li><Link href="/signup/school/?type=MANAGEMENT_COLLEGE" role="menuitem" onClick={() => setOpenMenu(null)}>List Your Management College</Link></li>
                    <li><Link href="/signup/school/" role="menuitem" onClick={() => setOpenMenu(null)}>College Registration</Link></li>
                    {isInstitutionAdmin && (
                      <>
                        <li><Link href="/dashboard/school/" role="menuitem" onClick={() => setOpenMenu(null)}>College Dashboard</Link></li>
                        <li><Link href="/dashboard/school/profile/" role="menuitem" onClick={() => setOpenMenu(null)}>Manage College Profile</Link></li>
                        <li><Link href="/dashboard/school/enquiries/" role="menuitem" onClick={() => setOpenMenu(null)}>Manage Admissions and Enquiries</Link></li>
                      </>
                    )}
                  </ul>
                </section>

                <section className="at-inst__col">
                  <h3 className="at-explore__title">
                    <Headset size={16} aria-hidden /> Institution Support
                  </h3>
                  <ul className="at-explore__list">
                    <li><Link href="/contact/" role="menuitem" onClick={() => setOpenMenu(null)}><Megaphone size={14} aria-hidden /> Advertise With Us</Link></li>
                    <li><Link href="/contact/" role="menuitem" onClick={() => setOpenMenu(null)}>Featured Institution Promotion</Link></li>
                    <li><Link href="/contact/" role="menuitem" onClick={() => setOpenMenu(null)}><Mail size={14} aria-hidden /> Contact AdmissionTeam</Link></li>
                  </ul>
                  {!user && (
                    <Link className="at-explore__cta" href="/signup/school/" role="menuitem" onClick={() => setOpenMenu(null)}>
                      <ListPlus size={14} aria-hidden /> Get listed <ArrowRight size={14} aria-hidden />
                    </Link>
                  )}
                </section>
              </div>
            </div>
          )}
        </div>

        {/* ---------------- Counselling ---------------- */}
        <div className="at-nav__menu" {...menuHandlers("counselling")}>
          <button
            className={`at-nav__button${counsellingActive ? " is-active" : ""}`}
            type="button"
            aria-expanded={openMenu === "counselling"}
            aria-haspopup="true"
            onClick={() => setOpenMenu((current) => current === "counselling" ? null : "counselling")}
          >
            Counselling
            <ChevronDown size={14} aria-hidden />
          </button>
          {openMenu === "counselling" && (
            <div className="at-nav__panel at-counsel-menu" role="menu">
              <Link href="/counselling/?topic=engineering" role="menuitem" onClick={() => setOpenMenu(null)}>Engineering Admission Counselling</Link>
              <Link href="/counselling/?topic=management" role="menuitem" onClick={() => setOpenMenu(null)}>Management Admission Counselling</Link>
              <Link href="/counselling/?topic=course-selection" role="menuitem" onClick={() => setOpenMenu(null)}>Course Selection Guidance</Link>
              <Link href="/counselling/?topic=college-selection" role="menuitem" onClick={() => setOpenMenu(null)}>College Selection Assistance</Link>
              <Link href="/counselling/?topic=enquiry" role="menuitem" onClick={() => setOpenMenu(null)}>Admission Enquiry</Link>
              <Link className="at-counsel-menu__cta" href="/counselling/" role="menuitem" onClick={() => setOpenMenu(null)}>
                Request Counselling <ArrowRight size={14} aria-hidden />
              </Link>
            </div>
          )}
        </div>
      </nav>

      <div className="site-header__actions">
        <button className="site-header__search" type="button" aria-label="Search" onClick={openSearch}>
          <Search size={16} aria-hidden />
        </button>
        {user ? (
          <>
            <Link className="header-login" href={dashboardPathForRole(user.role)}>
              Dashboard
            </Link>
            <button className="header-login" type="button" onClick={logout}>
              Log out
            </button>
          </>
        ) : (
          <>
            <Link className="header-login" href="/login/">
              Login
            </Link>
            <Link className="header-action header-action--primary" href="/signup/">
              Sign Up
            </Link>
          </>
        )}
      </div>

      <button
        className="mobile-menu-toggle"
        type="button"
        aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
        aria-expanded={mobileOpen}
        onClick={() => setMobileOpen((open) => !open)}
      >
        {mobileOpen ? <X size={22} aria-hidden /> : <Menu size={22} aria-hidden />}
      </button>

      {mobileOpen && (
        <>
          <button
            className="mobile-navigation__backdrop"
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setMobileOpen(false)}
          />
          <nav className="mobile-navigation" aria-label="Mobile primary">
            <button
              className="mobile-navigation__group"
              type="button"
              aria-expanded={mobileSection === "explore"}
              onClick={() => setMobileSection((current) => (current === "explore" ? null : "explore"))}
            >
              Explore <ChevronDown size={16} aria-hidden />
            </button>
            {mobileSection === "explore" && (
              <div className="mobile-navigation__sub">
                {cityList.map((city) => (
                  <Link key={`m-school-${city.city_id}`} href={citySchoolHref(city)} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                    Boarding schools in {city.city_name}
                  </Link>
                ))}
                {COLLEGE_DIRECTORY_LINKS.map((course) => (
                  <Link key={`m-${course.label}`} href={course.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                    {course.label}
                  </Link>
                ))}
                <Link href={schoolDirectoryPath()} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                  Search All Schools
                </Link>
                <Link href="/colleges/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                  Explore All Colleges
                </Link>
                <Link href="/cities/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                  View All Cities
                </Link>
              </div>
            )}

            <button
              className="mobile-navigation__group"
              type="button"
              aria-expanded={mobileSection === "institutions"}
              onClick={() => setMobileSection((current) => (current === "institutions" ? null : "institutions"))}
            >
              For Institutions <ChevronDown size={16} aria-hidden />
            </button>
            {mobileSection === "institutions" && (
              <div className="mobile-navigation__sub">
                <Link href="/signup/school/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>List Your Institution</Link>
                <Link href="/signup/school/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>School Registration</Link>
                <Link href="/signup/school/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>College Registration</Link>
                <Link href="/contact/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>Advertise With Us</Link>
                {isInstitutionAdmin && (
                  <Link href="/dashboard/school/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                    <LayoutDashboard size={14} aria-hidden /> Institution Dashboard
                  </Link>
                )}
              </div>
            )}

            <Link className="mobile-navigation__link" href="/counselling/" onClick={() => setMobileOpen(false)}>
              Counselling
            </Link>

            <button className="mobile-navigation__link" type="button" onClick={openSearch}>
              <Search size={16} aria-hidden /> Search
            </button>
            {user ? (
              <>
                <Link
                  className="mobile-navigation__link"
                  href={dashboardPathForRole(user.role)}
                  onClick={() => setMobileOpen(false)}
                >
                  Dashboard
                </Link>
                <button
                  className="mobile-navigation__logout"
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    void logout();
                  }}
                >
                  Log out
                </button>
              </>
            ) : (
              <>
                <Link className="mobile-navigation__link" href="/login/" onClick={() => setMobileOpen(false)}>
                  <UserPlus size={16} aria-hidden /> Login
                </Link>
                <Link className="mobile-navigation__link" href="/signup/" onClick={() => setMobileOpen(false)}>
                  Sign Up
                </Link>
              </>
            )}
          </nav>
        </>
      )}
    </header>
  );
}
