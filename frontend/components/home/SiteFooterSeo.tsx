"use client";

import { useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ChevronDown, Mail, MapPin } from "lucide-react";
import CallbackRequestModal from "@/components/contact/CallbackRequestModal";
import type {
  BoardListItem,
  CityListItem,
  CollegeDirectoryCourse,
  StateListItem,
} from "@/lib/api";
import { boardListingPath, schoolDirectoryFilteredPath } from "@/lib/school-urls";
import { collegeDirectoryPath } from "@/lib/college-urls";
import { toSeoSlug } from "@/lib/seo-slugs";
import { SITE_EMAIL, SITE_NAME } from "@/lib/site";
import { useCmsConfig } from "@/components/CmsConfigProvider";
import { useCmsText } from "@/components/contact/CategoryContact";

type Props = {
  cities?: CityListItem[];
  states?: StateListItem[];
  boards?: BoardListItem[];
  engineeringCourses?: CollegeDirectoryCourse[];
  managementCourses?: CollegeDirectoryCourse[];
  dataError?: string | null;
  showCallbackDock?: boolean;
};

function uniqueBy<T>(items: T[], keyOf: (item: T) => string): T[] {
  const seen = new Set<string>();
  const output: T[] = [];
  for (const item of items) {
    const key = keyOf(item);
    if (seen.has(key)) continue;
    seen.add(key);
    output.push(item);
  }
  return output;
}

function cityCount(city: CityListItem) {
  return (city.boarding_schools_count ?? 0)
    + (city.engineering_colleges_count ?? 0)
    + (city.management_colleges_count ?? 0);
}

function directoryPath(category: "boarding" | "engineering" | "management", stateSlug?: string, citySlug?: string) {
  const filters = { state: stateSlug, city: citySlug };
  return category === "boarding"
    ? schoolDirectoryFilteredPath(filters)
    : collegeDirectoryPath(category === "engineering" ? "ENGINEERING" : "MANAGEMENT", filters);
}

export default function SiteFooterSeo({
  cities = [],
  states = [],
  boards = [],
  engineeringCourses = [],
  managementCourses = [],
  dataError,
  showCallbackDock = true,
}: Props) {
  const cms = useCmsConfig();
  const supportEmail = [
    cms?.settings.default_contact_email,
    cms?.settings.support_email,
  ].find((value): value is string => typeof value === "string" && Boolean(value.trim())) || SITE_EMAIL;
  const supportPhone = typeof cms?.settings.support_phone === "string" ? cms.settings.support_phone : "";
  const contactAddress = typeof cms?.settings.contact_address === "string" && cms.settings.contact_address
    ? cms.settings.contact_address
    : typeof cms?.settings.default_country === "string" ? cms.settings.default_country : "India";
  const exploreHeading = useCmsText("footer-explore-heading", "Explore");
  const coursesHeading = useCmsText("footer-courses-heading", "Colleges by course");
  const institutionsHeading = useCmsText("footer-institutions-heading", "For institutions");
  const helpHeading = useCmsText("footer-help-heading", "Help & resources");
  const callbackLabel = useCmsText("footer-callback", "Request a Callback");
  const [callbackOpen, setCallbackOpen] = useState(false);
  const [openPanels, setOpenPanels] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!showCallbackDock) setCallbackOpen(false);
  }, [showCallbackDock]);

  const togglePanel = (key: string) =>
    setOpenPanels((prev) => ({ ...prev, [key]: !prev[key] }));
  const uniqueCities = useMemo(() => uniqueBy(cities, (city) => city.city_id), [cities]);

  const popularCities = useMemo(
    () =>
      uniqueCities
        .filter((city) => cityCount(city) > 0)
        .sort((left, right) => cityCount(right) - cityCount(left) || left.city_name.localeCompare(right.city_name))
        .slice(0, 6),
    [uniqueCities],
  );

  const popularSchoolStates = useMemo(
    () => uniqueBy(states, (state) => state.state_id)
      .filter((state) => state.status && (state.boarding_schools_count ?? 0) > 0)
      .sort((left, right) =>
        (right.boarding_schools_count ?? 0) - (left.boarding_schools_count ?? 0)
        || left.state_name.localeCompare(right.state_name))
      .slice(0, 8),
    [states],
  );

  const popularCollegeStates = useMemo(
    () => uniqueBy(states, (state) => state.state_id)
      .filter((state) =>
        state.status
        && ((state.engineering_colleges_count ?? 0) + (state.management_colleges_count ?? 0)) > 0)
      .sort((left, right) =>
        ((right.engineering_colleges_count ?? 0) + (right.management_colleges_count ?? 0))
          - ((left.engineering_colleges_count ?? 0) + (left.management_colleges_count ?? 0))
        || left.state_name.localeCompare(right.state_name))
      .slice(0, 8),
    [states],
  );

  const topBoards = useMemo(
    () =>
      uniqueBy(boards, (board) => board.board_id)
        .filter((board) => board.status)
        .sort((left, right) => left.board_name.localeCompare(right.board_name)),
    [boards],
  ).slice(0, 8);

  const panels = [
    {
      key: "institutions",
      title: "Explore institutions",
      accent: "#C6A15B",
      content: (
        <div className="footer-accordion__sub">
          <ul className="footer-flat-list footer-flat-list--boards">
            <li><Link href="/schools/">Schools</Link></li>
            <li><Link href={collegeDirectoryPath("ENGINEERING")}>Engineering colleges</Link></li>
            <li><Link href={collegeDirectoryPath("MANAGEMENT")}>Management colleges</Link></li>
          </ul>
        </div>
      ),
    },
    {
      key: "boards",
      title: "Browse by Board",
      accent: "#17456b",
      content: (
        <div className="footer-accordion__sub">
          <ul className="footer-flat-list footer-flat-list--boards">
            {topBoards.map((board) => (
              <li key={board.board_id}>
                <Link href={boardListingPath(board.slug)}>{board.board_name}</Link>
              </li>
            ))}
          </ul>
        </div>
      ),
    },
    {
      key: "courses",
      title: "Browse by courses",
      accent: "#17456b",
      content: (
        <div className="footer-accordion__sub footer-courses">
          {[
            { label: "Engineering", path: "engineering" as const, courses: engineeringCourses },
            { label: "Management", path: "management" as const, courses: managementCourses },
          ].map((group) => (
            <section key={group.path}>
              <h3>{group.label}</h3>
              {group.courses.slice(0, 4).map((course) => (
                <div className="footer-course" key={course.degree_type}>
                  <Link href={collegeDirectoryPath(
                    group.path === "engineering" ? "ENGINEERING" : "MANAGEMENT",
                    { course: course.degree_type },
                  )}>
                    {course.degree_type_display}
                    <small>{course.college_count.toLocaleString("en-IN")} colleges</small>
                  </Link>
                </div>
              ))}
            </section>
          ))}
        </div>
      ),
    },
    {
      key: "schools-by-state",
      title: "Explore schools by states",
      accent: "#C6A15B",
      content: (
        <div className="footer-accordion__sub footer-locations">
          <ul className="footer-flat-list footer-flat-list--boards">
            {popularSchoolStates.map((state) => (
              <li key={state.state_id}>
                <Link href={directoryPath("boarding", toSeoSlug(state.slug || state.state_name))}>
                  {state.state_name}
                  <small>{(state.boarding_schools_count ?? 0).toLocaleString("en-IN")} schools</small>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ),
    },
    {
      key: "colleges-by-state",
      title: "Explore colleges by states",
      accent: "#C6A15B",
      content: (
        <div className="footer-accordion__sub footer-locations">
          <ul className="footer-flat-list footer-flat-list--boards">
            {popularCollegeStates.map((state) => (
              <li key={state.state_id}>
                <strong>{state.state_name}</strong>
                <div className="footer-location-links">
                  {(state.engineering_colleges_count ?? 0) > 0 && (
                    <Link href={directoryPath("engineering", toSeoSlug(state.slug || state.state_name))}>
                      Engineering · {(state.engineering_colleges_count ?? 0).toLocaleString("en-IN")}
                    </Link>
                  )}
                  {(state.management_colleges_count ?? 0) > 0 && (
                    <Link href={directoryPath("management", toSeoSlug(state.slug || state.state_name))}>
                      Management · {(state.management_colleges_count ?? 0).toLocaleString("en-IN")}
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      ),
    },
    {
      key: "locations",
      title: "Popular cities",
      accent: "#e8650f",
      content: (
        <div className="footer-accordion__sub footer-locations">
          <section>
            <h3>Cities</h3>
            <ul className="footer-flat-list">
              {popularCities.map((city) => (
                <li key={city.city_id}>
                  <strong>{city.city_name}</strong>
                  <div className="footer-location-links">
                    {(city.boarding_schools_count ?? 0) > 0 && (
                      <Link href={directoryPath("boarding", toSeoSlug(city.state_slug || city.state_name), toSeoSlug(city.slug || city.city_name))}>Schools</Link>
                    )}
                    {(city.engineering_colleges_count ?? 0) > 0 && (
                      <Link href={directoryPath("engineering", toSeoSlug(city.state_slug || city.state_name), toSeoSlug(city.slug || city.city_name))}>Engineering</Link>
                    )}
                    {(city.management_colleges_count ?? 0) > 0 && (
                      <Link href={directoryPath("management", toSeoSlug(city.state_slug || city.state_name), toSeoSlug(city.slug || city.city_name))}>Management</Link>
                    )}
                    <small>{cityCount(city).toLocaleString("en-IN")} listings</small>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </div>
      ),
    },
  ];

  return (
    <footer className="seo-footer seo-footer--directory" id="sitemap">
      {dataError && <p className="seo-footer__error" role="status">{dataError}</p>}

      {/* Brand strip */}
      <div className="footer-brand-strip">
        <div className="footer-brand-strip__inner">
          <div className="footer-brand">
            <Image
              src={
                typeof cms?.branding.footer_logo === "string" && cms.branding.footer_logo
                    ? cms.branding.footer_logo
                    : typeof cms?.footer.logo === "string" && cms.footer.logo
                      ? cms.footer.logo
                    : "/branding/admissionteam-logo.png"
              }
              alt={
                typeof cms?.branding.brand_name === "string"
                  ? `${cms.branding.brand_name} — logo`
                  : "AdmissionTeam — Discover, Compare, Get Admitted"
              }
              className="footer-brand__logo"
              width={2146}
              height={733}
              sizes="220px"
              style={{ width: "220px", height: "auto" }}
              unoptimized
            />
            <p className="footer-brand__tagline">
              {typeof cms?.footer.company_description === "string" && cms.footer.company_description
                ? cms.footer.company_description
                : typeof cms?.branding.brand_tagline === "string" && cms.branding.brand_tagline
                ? cms.branding.brand_tagline
                : "Helping learners discover schools and colleges across India"}
            </p>
          </div>
          <div className="footer-contact">
            <a href={`mailto:${supportEmail}`} className="footer-contact__item">
              <Mail size={16} />
              <span>{supportEmail}</span>
            </a>
            {supportPhone ? <a href={`tel:${supportPhone.replace(/[^\d+]/g, "")}`} className="footer-contact__item">{supportPhone}</a> : null}
            <div className="footer-contact__item">
              <MapPin size={16} />
            <span>{contactAddress}</span>
            </div>
          </div>
        </div>
      </div>

      <nav className="footer-quick-links" aria-label="Popular AdmissionTeam destinations">
        <section>
          <h2>{exploreHeading}</h2>
          <ul>
            <li><Link href="/schools/">Schools</Link></li>
            <li><Link href={collegeDirectoryPath("ENGINEERING")}>Engineering colleges</Link></li>
            <li><Link href={collegeDirectoryPath("MANAGEMENT")}>Management colleges</Link></li>
          </ul>
        </section>
        <section>
          <h2>{coursesHeading}</h2>
          <ul>
            <li><Link href={collegeDirectoryPath("ENGINEERING")}>Engineering colleges</Link></li>
            <li><Link href={collegeDirectoryPath("MANAGEMENT")}>Management colleges</Link></li>
          </ul>
        </section>
        <section>
          <h2>{institutionsHeading}</h2>
          <ul>
            <li><Link href="/signup/school/">Register your institution</Link></li>
            <li><Link href="/login/?next=%2Fdashboard%2Fschool%2F">Institution login</Link></li>
            <li><Link href="/contact/">Contact AdmissionTeam</Link></li>
          </ul>
        </section>
        <section>
          <h2>{helpHeading}</h2>
          <ul>
            <li><Link href="/about/">About us</Link></li>
            <li><Link href="/counselling/">Admission counselling</Link></li>
            <li><Link href="/guides/">Guides</Link></li>
            <li><Link href="/reviews/">Reviews</Link></li>
          </ul>
        </section>
      </nav>

      <nav className="footer-directory" aria-label="Education directories and popular searches">
        <div className="footer-directory__grid">
          {panels.map((panel) => {
            const isOpen = openPanels[panel.key];
            return (
              <section key={panel.key} className="footer-accordion">
                <button
                  type="button"
                  className="footer-accordion__toggle"
                  onClick={() => togglePanel(panel.key)}
                  aria-expanded={isOpen}
                  style={{ borderColor: panel.accent }}
                >
                  <span className="footer-accordion__title">{panel.title}</span>
                  <ChevronDown
                    size={18}
                    className={`footer-accordion__chevron ${isOpen ? "is-open" : ""}`}
                    style={{ color: panel.accent }}
                  />
                </button>
                {isOpen && panel.content}
              </section>
            );
          })}
        </div>
      </nav>

      {/* Legal */}
      {cms?.social_links?.length ? (
        <nav className="seo-footer__legal" aria-label="Social media">
          <ul className="flex flex-wrap gap-4">
            {cms.social_links.map((link) => (
              <li key={link.id}>
                <a href={link.url} target={link.open_in_new_tab ? "_blank" : undefined} rel={link.open_in_new_tab ? "noreferrer" : undefined}>
                  {link.platform}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      ) : null}

      <div className="seo-footer__legal">
        <p>
          {typeof cms?.footer.copyright_text === "string" && cms.footer.copyright_text
            ? cms.footer.copyright_text
            : `© ${new Date().getFullYear()} ${SITE_NAME} · All rights reserved.`}
        </p>
        <nav aria-label="Legal">
          <Link href="/blogs/">Blogs</Link>
          <Link href="/privacy/">Privacy</Link>
          <Link href="/terms/">Terms</Link>
          <Link href="/about/">About</Link>
          <Link href="/contact/">Contact</Link>
        </nav>
      </div>

      {showCallbackDock && (
        <>
          <div className="callback-dock">
            <button type="button" className="callback-dock__action" onClick={() => setCallbackOpen(true)}>
              {callbackLabel}
            </button>
          </div>
          <CallbackRequestModal isOpen={callbackOpen} onClose={() => setCallbackOpen(false)} />
        </>
      )}
    </footer>
  );
}
