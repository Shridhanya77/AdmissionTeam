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
import { boardListingPath } from "@/lib/school-urls";
import { SITE_EMAIL, SITE_NAME } from "@/lib/site";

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

function stateCount(state: StateListItem) {
  return (state.boarding_schools_count ?? 0)
    + (state.engineering_colleges_count ?? 0)
    + (state.management_colleges_count ?? 0);
}

function directoryPath(category: "boarding" | "engineering" | "management", state?: string, city?: string) {
  const path = category === "boarding"
    ? "/boarding-schools/"
    : category === "engineering"
      ? "/engineering-colleges/"
      : "/management-colleges/";
  const params = new URLSearchParams();
  if (state) params.set("state", state);
  if (city) params.set("city", city);
  const query = params.toString();
  return query ? `${path}?${query}` : path;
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

  const popularStates = useMemo(
    () => states
      .filter((state) => state.status && stateCount(state) > 0)
      .sort((left, right) => stateCount(right) - stateCount(left) || left.state_name.localeCompare(right.state_name))
      .slice(0, 6),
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
            <li><Link href="/boarding-schools/">Boarding schools</Link></li>
            <li><Link href="/engineering-colleges/">Engineering colleges</Link></li>
            <li><Link href="/management-colleges/">Management colleges</Link></li>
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
      title: "Browse by courses & specializations",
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
                  <Link href={`${directoryPath(group.path)}?course=${encodeURIComponent(course.degree_type)}`}>
                    {course.degree_type_display}
                    <small>{course.college_count.toLocaleString("en-IN")} colleges</small>
                  </Link>
                  {course.specializations.slice(0, 3).map((specialization) => (
                    <Link
                      className="footer-course__specialization"
                      href={`${directoryPath(group.path)}?course=${encodeURIComponent(course.degree_type)}&specialization=${encodeURIComponent(specialization.name)}`}
                      key={specialization.name.toLocaleLowerCase()}
                    >
                      {specialization.name}
                    </Link>
                  ))}
                </div>
              ))}
            </section>
          ))}
        </div>
      ),
    },
    {
      key: "locations",
      title: "Popular states & cities",
      accent: "#e8650f",
      content: (
        <div className="footer-accordion__sub footer-locations">
          <section>
            <h3>States</h3>
            <ul className="footer-flat-list">
              {popularStates.map((state) => (
                <li key={state.state_id}>
                  <strong>{state.state_name}</strong>
                  <div className="footer-location-links">
                    {(state.boarding_schools_count ?? 0) > 0 && (
                      <Link href={directoryPath("boarding", state.state_id)}>Boarding schools</Link>
                    )}
                    {(state.engineering_colleges_count ?? 0) > 0 && (
                      <Link href={directoryPath("engineering", state.state_id)}>Engineering</Link>
                    )}
                    {(state.management_colleges_count ?? 0) > 0 && (
                      <Link href={directoryPath("management", state.state_id)}>Management</Link>
                    )}
                    <small>{stateCount(state).toLocaleString("en-IN")} listings</small>
                  </div>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h3>Cities</h3>
            <ul className="footer-flat-list">
              {popularCities.map((city) => (
                <li key={city.city_id}>
                  <strong>{city.city_name}</strong>
                  <div className="footer-location-links">
                    {(city.boarding_schools_count ?? 0) > 0 && (
                      <Link href={directoryPath("boarding", city.state_id, city.city_id)}>Boarding schools</Link>
                    )}
                    {(city.engineering_colleges_count ?? 0) > 0 && (
                      <Link href={directoryPath("engineering", city.state_id, city.city_id)}>Engineering</Link>
                    )}
                    {(city.management_colleges_count ?? 0) > 0 && (
                      <Link href={directoryPath("management", city.state_id, city.city_id)}>Management</Link>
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
              src="/branding/admissionteam-logo.png"
              alt="AdmissionTeam — Discover, Compare, Get Admitted"
              className="footer-brand__logo"
              width={2146}
              height={733}
              sizes="220px"
              style={{ width: "220px", height: "auto" }}
            />
            <p className="footer-brand__tagline">
              Helping learners discover schools and colleges across India
            </p>
          </div>
          <div className="footer-contact">
            <a href={`mailto:${SITE_EMAIL}`} className="footer-contact__item">
              <Mail size={16} />
              <span>{SITE_EMAIL}</span>
            </a>
            <div className="footer-contact__item">
              <MapPin size={16} />
            <span>India</span>
            </div>
          </div>
        </div>
      </div>

      <nav className="footer-quick-links" aria-label="Popular AdmissionTeam destinations">
        <section>
          <h2>Explore</h2>
          <ul>
            <li><Link href="/boarding-schools/">Boarding schools</Link></li>
            <li><Link href="/engineering-colleges/">Engineering colleges</Link></li>
            <li><Link href="/management-colleges/">Management colleges</Link></li>
          </ul>
        </section>
        <section>
          <h2>Colleges by stream</h2>
          <ul>
            <li><Link href="/engineering-colleges/">Engineering colleges</Link></li>
            <li><Link href="/management-colleges/">Management colleges</Link></li>
          </ul>
        </section>
        <section>
          <h2>For institutions</h2>
          <ul>
            <li><Link href="/signup/school/">Register your institution</Link></li>
            <li><Link href="/login/?next=%2Fdashboard%2Fschool%2F">Institution login</Link></li>
            <li><Link href="/contact/">Contact AdmissionTeam</Link></li>
          </ul>
        </section>
        <section>
          <h2>Help & resources</h2>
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
      <div className="seo-footer__legal">
        <p>© {new Date().getFullYear()} {SITE_NAME} · All rights reserved.</p>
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
              Request a Callback
            </button>
          </div>
          <CallbackRequestModal isOpen={callbackOpen} onClose={() => setCallbackOpen(false)} />
        </>
      )}
    </footer>
  );
}
