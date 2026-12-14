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
import {
  apiErrorMessage,
  fetchAllPages,
  geography,
  type CityListItem,
  type StateListItem,
} from "@/lib/api";
import { schoolDirectoryPath, schoolStateDirectoryPath } from "@/lib/school-urls";
import { collegeDirectoryPath } from "@/lib/college-urls";
import { toSeoSlug } from "@/lib/seo-slugs";
import { useCmsConfig } from "@/components/CmsConfigProvider";
import { ContactStrip } from "@/components/contact/CategoryContact";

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
let popularStateCache: StateListItem[] | null = null;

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

function usePopularStates(active: boolean): { states: StateListItem[]; error: string } {
  const [states, setStates] = useState<StateListItem[]>(popularStateCache ?? []);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!active || popularStateCache) return;
    let cancelled = false;
    void (async () => {
      try {
        const rows = await fetchAllPages(await geography.states());
        const populated = rows
          .filter((state) =>
            state.status &&
            state.country_code.toUpperCase() === "IN" &&
            (state.schools_count ?? 0) > 0,
          )
          .sort((a, b) =>
            (b.boarding_schools_count ?? 0) - (a.boarding_schools_count ?? 0) ||
            (b.schools_count ?? 0) - (a.schools_count ?? 0) ||
            a.state_name.localeCompare(b.state_name),
          )
          .slice(0, 8);
        if (cancelled) return;
        popularStateCache = populated;
        setStates(populated);
        if (populated.length === 0) setError("No states with published schools are available.");
      } catch (cause) {
        if (!cancelled) setError(apiErrorMessage(cause));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [active]);

  return { states, error };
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
  const mobileExploreActive = mobileOpen && mobileSection === "explore";
  const popularCities = usePopularCities(exploreActive);
  const { states: popularStates, error: popularStatesError } = usePopularStates(
    exploreActive || mobileExploreActive,
  );

  const isInstitutionAdmin =
    user?.role === "SCHOOL_ADMIN" || user?.role === "STAFF_ADMIN" || user?.role === "SUPER_ADMIN";

  const exploreActiveLink = pathname.startsWith("/states") || pathname.startsWith("/cities") ||
    pathname.startsWith("/schools") || pathname.startsWith("/boarding-schools") ||
    pathname.startsWith("/india") || pathname.startsWith("/colleges") || pathname.startsWith("/engineering-colleges") ||
    pathname.startsWith("/management-colleges");
  const institutionsActive = pathname.startsWith("/signup/school") || pathname.startsWith("/dashboard/school");
  const counsellingActive = pathname.startsWith("/counselling");
  const navItem = (key: string, label: string, href: string) => {
    const item = cms?.menus?.flatMap((menu) => menu.items).find((entry) => entry.item_key === key);
    if (!item) return { label, href, hidden: false, external: false };
    return {
      label: item.label || label,
      href: item.url || href,
      hidden: item.enabled === false,
      external: Boolean(item.external),
    };
  };
  const exploreNav = navItem("nav-explore", "Explore", "/schools/");
  const institutionsNav = navItem("nav-institutions", "For Institutions", "/signup/school/");
  const counsellingNav = navItem("nav-counselling", "Counselling", "/counselling/");
  const loginNav = navItem("nav-login", "Login", "/login/");
  const signupNav = navItem("nav-signup", "Sign Up", "/signup/");
  const searchSchoolsNav = navItem("nav-explore-schools", "Search All Schools", schoolDirectoryPath());
  const searchEngineeringNav = navItem("nav-explore-engineering", "Search Engineering Colleges", collegeDirectoryPath("ENGINEERING"));
  const searchManagementNav = navItem("nav-explore-management", "Search Management Colleges", collegeDirectoryPath("MANAGEMENT"));
  const allCollegesNav = navItem("nav-explore-colleges", "Explore All Colleges", "/colleges/");
  const directoriesNav = navItem("nav-explore-directories", "College directories", "/colleges/");
  const directoryEngineeringNav = navItem("nav-directory-engineering", "Engineering colleges", collegeDirectoryPath("ENGINEERING"));
  const directoryManagementNav = navItem("nav-directory-management", "Management colleges", collegeDirectoryPath("MANAGEMENT"));
  const browseCollegesNav = navItem("nav-browse-colleges", "Browse all colleges", "/colleges/");
  const citiesNav = navItem("nav-all-cities", "View All Cities", "/cities/");
  const listSchoolNav = navItem("nav-list-school", "List Your Boarding School", "/signup/school/");
  const schoolRegistrationNav = navItem("nav-school-registration", "School Registration", "/signup/school/");
  const listEngineeringNav = navItem("nav-list-engineering", "List Your Engineering College", "/signup/school/?type=ENGINEERING_COLLEGE");
  const listManagementNav = navItem("nav-list-management", "List Your Management College", "/signup/school/?type=MANAGEMENT_COLLEGE");
  const collegeRegistrationNav = navItem("nav-college-registration", "College Registration", "/signup/school/");
  const advertiseNav = navItem("nav-advertise", "Advertise With Us", "/contact/");
  const featuredNav = navItem("nav-featured", "Featured Institution Promotion", "/contact/");
  const contactTeamNav = navItem("nav-contact-team", "Contact AdmissionTeam", "/contact/");
  const getListedNav = navItem("nav-get-listed", "Get listed", "/signup/school/");
  const counselEngineeringNav = navItem("nav-counsel-engineering", "Engineering Admission Counselling", "/counselling/?topic=engineering");
  const counselManagementNav = navItem("nav-counsel-management", "Management Admission Counselling", "/counselling/?topic=management");
  const counselCourseNav = navItem("nav-counsel-course", "Course Selection Guidance", "/counselling/?topic=course-selection");
  const counselCollegeNav = navItem("nav-counsel-college", "College Selection Assistance", "/counselling/?topic=college-selection");
  const counselEnquiryNav = navItem("nav-counsel-enquiry", "Admission Enquiry", "/counselling/?topic=enquiry");
  const counselRequestNav = navItem("nav-counsel-request", "Request Counselling", "/counselling/");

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
            typeof cms?.branding.logo_alt === "string" && cms.branding.logo_alt
              ? cms.branding.logo_alt
              : typeof cms?.branding.brand_name === "string"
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
            {exploreNav.label}
            <ChevronDown size={14} aria-hidden />
          </button>
          {openMenu === "explore" && (
            <div className="at-nav__panel at-mega at-mega--explore" role="menu">
              <div className="at-explore__grid">
                <section className="at-explore__col">
                  <h3 className="at-explore__title">
                    <School size={16} aria-hidden /> Schools
                  </h3>
                  <p className="at-explore__label">Popular states</p>
                  <ul className="at-explore__list">
                    {popularStates.length === 0 && (
                      <li className="at-explore__muted">
                        {popularStatesError || "Resolving states…"}
                      </li>
                    )}
                    {popularStates.map((state) => (
                      <li key={`school-${state.state_id}`}>
                        <Link
                          href={schoolStateDirectoryPath(state.slug || toSeoSlug(state.state_name))}
                          role="menuitem"
                          onClick={() => setOpenMenu(null)}
                        >
                          Schools in {state.state_name}
                        </Link>
                      </li>
                    ))}
                  </ul>
                  {!searchSchoolsNav.hidden && <Link
                    className="at-explore__cta"
                    href={searchSchoolsNav.href}
                    role="menuitem"
                    onClick={() => setOpenMenu(null)}
                  >
                    {searchSchoolsNav.label} <ArrowRight size={14} aria-hidden />
                  </Link>}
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
                    {!searchEngineeringNav.hidden && <Link href={searchEngineeringNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{searchEngineeringNav.label}</Link>}
                    {!searchManagementNav.hidden && <Link href={searchManagementNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{searchManagementNav.label}</Link>}
                    {!allCollegesNav.hidden && <Link href={allCollegesNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{allCollegesNav.label}</Link>}
                  </div>
                </section>

                <section className="at-explore__col">
                  <h3 className="at-explore__title">
                    <BookOpen size={16} aria-hidden /> {directoriesNav.label}
                  </h3>
                  <ul className="at-explore__list">
                    {!directoryEngineeringNav.hidden && <li><Link href={directoryEngineeringNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{directoryEngineeringNav.label}</Link></li>}
                    {!directoryManagementNav.hidden && <li><Link href={directoryManagementNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{directoryManagementNav.label}</Link></li>}
                  </ul>
                  {!browseCollegesNav.hidden && <Link
                    className="at-explore__cta"
                    href={browseCollegesNav.href}
                    role="menuitem"
                    onClick={() => setOpenMenu(null)}
                  >
                    {browseCollegesNav.label} <ArrowRight size={14} aria-hidden />
                  </Link>}
                </section>
              </div>
              <div className="at-explore__foot">
                {!citiesNav.hidden && <Link href={citiesNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>
                  {citiesNav.label} <ArrowRight size={14} aria-hidden />
                </Link>}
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
            {institutionsNav.label}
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
                    {!listSchoolNav.hidden && <li><Link href={listSchoolNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{listSchoolNav.label}</Link></li>}
                    {!schoolRegistrationNav.hidden && <li><Link href={schoolRegistrationNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{schoolRegistrationNav.label}</Link></li>}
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
                    {!listEngineeringNav.hidden && <li><Link href={listEngineeringNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{listEngineeringNav.label}</Link></li>}
                    {!listManagementNav.hidden && <li><Link href={listManagementNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{listManagementNav.label}</Link></li>}
                    {!collegeRegistrationNav.hidden && <li><Link href={collegeRegistrationNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{collegeRegistrationNav.label}</Link></li>}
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
                    {!advertiseNav.hidden && <li><Link href={advertiseNav.href} role="menuitem" onClick={() => setOpenMenu(null)}><Megaphone size={14} aria-hidden /> {advertiseNav.label}</Link></li>}
                    {!featuredNav.hidden && <li><Link href={featuredNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{featuredNav.label}</Link></li>}
                    {!contactTeamNav.hidden && <li><Link href={contactTeamNav.href} role="menuitem" onClick={() => setOpenMenu(null)}><Mail size={14} aria-hidden /> {contactTeamNav.label}</Link></li>}
                  </ul>
                  {!user && (
                    <Link className="at-explore__cta" href={getListedNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>
                      <ListPlus size={14} aria-hidden /> {getListedNav.label} <ArrowRight size={14} aria-hidden />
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
            {counsellingNav.label}
            <ChevronDown size={14} aria-hidden />
          </button>
          {openMenu === "counselling" && (
            <div className="at-nav__panel at-counsel-menu" role="menu">
              {!counselEngineeringNav.hidden && <Link href={counselEngineeringNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{counselEngineeringNav.label}</Link>}
              {!counselManagementNav.hidden && <Link href={counselManagementNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{counselManagementNav.label}</Link>}
              {!counselCourseNav.hidden && <Link href={counselCourseNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{counselCourseNav.label}</Link>}
              {!counselCollegeNav.hidden && <Link href={counselCollegeNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{counselCollegeNav.label}</Link>}
              {!counselEnquiryNav.hidden && <Link href={counselEnquiryNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>{counselEnquiryNav.label}</Link>}
              {!counselRequestNav.hidden && <Link className="at-counsel-menu__cta" href={counselRequestNav.href} role="menuitem" onClick={() => setOpenMenu(null)}>
                {counselRequestNav.label} <ArrowRight size={14} aria-hidden />
              </Link>}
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
            {!loginNav.hidden && <Link className="header-login" href={loginNav.href}>
              {loginNav.label}
            </Link>}
            {!signupNav.hidden && <Link className="header-action header-action--primary" href={signupNav.href}>
              {signupNav.label}
            </Link>}
          </>
        )}
        <ContactStrip />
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
              {exploreNav.label} <ChevronDown size={16} aria-hidden />
            </button>
            {mobileSection === "explore" && (
              <div className="mobile-navigation__sub">
                {popularStates.length === 0 && (
                  <p className="mobile-navigation__link">
                    {popularStatesError || "Resolving states…"}
                  </p>
                )}
                {popularStates.map((state) => (
                  <Link
                    key={`m-school-${state.state_id}`}
                    href={schoolStateDirectoryPath(state.slug || toSeoSlug(state.state_name))}
                    className="mobile-navigation__link"
                    onClick={() => setMobileOpen(false)}
                  >
                    Schools in {state.state_name}
                  </Link>
                ))}
                {COLLEGE_DIRECTORY_LINKS.map((course) => (
                  <Link key={`m-${course.label}`} href={course.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                    {course.label}
                  </Link>
                ))}
                {!searchSchoolsNav.hidden && <Link href={searchSchoolsNav.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                  {searchSchoolsNav.label}
                </Link>}
                {!allCollegesNav.hidden && <Link href={allCollegesNav.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                  {allCollegesNav.label}
                </Link>}
                {!citiesNav.hidden && <Link href={citiesNav.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                  {citiesNav.label}
                </Link>}
              </div>
            )}

            <button
              className="mobile-navigation__group"
              type="button"
              aria-expanded={mobileSection === "institutions"}
              onClick={() => setMobileSection((current) => (current === "institutions" ? null : "institutions"))}
            >
              {institutionsNav.label} <ChevronDown size={16} aria-hidden />
            </button>
            {mobileSection === "institutions" && (
              <div className="mobile-navigation__sub">
                {!listSchoolNav.hidden && <Link href={listSchoolNav.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>{listSchoolNav.label}</Link>}
                {!schoolRegistrationNav.hidden && <Link href={schoolRegistrationNav.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>{schoolRegistrationNav.label}</Link>}
                {!collegeRegistrationNav.hidden && <Link href={collegeRegistrationNav.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>{collegeRegistrationNav.label}</Link>}
                {!advertiseNav.hidden && <Link href={advertiseNav.href} className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>{advertiseNav.label}</Link>}
                {isInstitutionAdmin && (
                  <Link href="/dashboard/school/" className="mobile-navigation__link" onClick={() => setMobileOpen(false)}>
                    <LayoutDashboard size={14} aria-hidden /> Institution Dashboard
                  </Link>
                )}
              </div>
            )}

            {!counsellingNav.hidden && <Link className="mobile-navigation__link" href={counsellingNav.href} onClick={() => setMobileOpen(false)}>
              {counsellingNav.label}
            </Link>}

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
                {!loginNav.hidden && <Link className="mobile-navigation__link" href={loginNav.href} onClick={() => setMobileOpen(false)}>
                  <UserPlus size={16} aria-hidden /> {loginNav.label}
                </Link>}
                {!signupNav.hidden && <Link className="mobile-navigation__link" href={signupNav.href} onClick={() => setMobileOpen(false)}>
                  {signupNav.label}
                </Link>}
              </>
            )}
          </nav>
        </>
      )}
    </header>
  );
}
