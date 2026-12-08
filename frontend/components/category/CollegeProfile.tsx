"use client";

import Image from "next/image";
import Link from "next/link";
import {
  ArrowLeftRight,
  ArrowUpRight,
  BadgeCheck,
  BookOpen,
  BusFront,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Coffee,
  ExternalLink,
  GraduationCap,
  HeartPulse,
  Home,
  Images,
  Library,
  MapPin,
  Microscope,
  Music2,
  Phone,
  Presentation,
  Trophy,
  Wifi,
  X,
  Building2,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { colleges, schools, type CollegeDetail, type SchoolFAQListItem } from "@/lib/api";
import { publicCollegeImageUrl } from "@/lib/school-media";
import DirectoryMapPreview from "@/components/category/DirectoryMapPreview";
import CollegeShortlistButton from "@/components/CollegeShortlistButton";
import SchoolReviews from "@/components/SchoolReviews";
import SchoolFaqList from "@/components/SchoolFaqList";
import JsonLd from "@/components/JsonLd";
import { collegeDirectoryPath, collegeProfilePath } from "@/lib/college-urls";
import { usePageCategory } from "@/components/contact/CategoryContact";
import { collegeJsonLd } from "@/lib/structured-data";
import CollegeEnquiryProvider, { useCollegeEnquiry } from "./CollegeEnquiryDialog";
import { MAX_COMPARED_INSTITUTIONS, useSearchExperience } from "@/lib/search-experience";
import { useToast } from "@/components/ui/Toast";
import {
  dedupeCollegePhotos,
  dedupeCollegePrograms,
  normalizeEntranceExams,
} from "@/lib/college-profile-data";

type DetailTable = {
  title: string;
  sectionType: string;
  sourceUrl: string;
  headers: string[];
  rows: string[][];
};

type SourceFee = {
  course: string;
  fee: string;
  sourceUrl: string;
};

type RecordValue = Record<string, unknown>;

const FACILITY_ICONS: [string[], LucideIcon][] = [
  [["hostel", "accommodation"], Home],
  [["library"], Library],
  [["laborator", "research", "computer"], Microscope],
  [["sport", "gym", "playground"], Trophy],
  [["cafeteria", "canteen", "dining"], Coffee],
  [["transport", "bus"], BusFront],
  [["medical", "health", "clinic"], HeartPulse],
  [["wi-fi", "wifi", "internet"], Wifi],
  [["auditorium", "seminar", "conference"], Presentation],
  [["music", "culture"], Music2],
  [["classroom", "academic"], BookOpen],
  [["building", "campus"], Building2],
];

function isRecord(value: unknown): value is RecordValue {
  return Boolean(value && typeof value === "object" && !Array.isArray(value));
}

function profileDetailPages(college: CollegeDetail) {
  const rawPages = college.profile_details?.details.detail_pages;
  if (!Array.isArray(rawPages)) return [];
  return rawPages.filter(isRecord);
}

function detailTables(college: CollegeDetail): DetailTable[] {
  return profileDetailPages(college).flatMap((page) => {
    const rawTables = page.tables;
    if (!Array.isArray(rawTables)) return [];
    return rawTables.flatMap((rawTable) => {
      if (!isRecord(rawTable) || !Array.isArray(rawTable.rows)) return [];
      const rows = rawTable.rows
        .filter(Array.isArray)
        .map((row) => row.map((cell) => String(cell ?? "").trim()));
      const headers = Array.isArray(rawTable.headers)
        ? rawTable.headers.map((value) => String(value ?? "").trim())
        : [];
      if (!rows.length) return [];
      return [{
        title: String(page.page_title || page.section_name || "Source information"),
        sectionType: String(page.section_type || "").toLowerCase(),
        sourceUrl: safeSourceUrl(String(page.source_url || "")),
        headers,
        rows,
      }];
    });
  });
}

function sourceFeeRows(tables: DetailTable[]): SourceFee[] {
  const unique = new Map<string, SourceFee>();
  for (const table of tables) {
    const courseIndex = table.headers.findIndex((header) => /course\s*name/i.test(header));
    const feeIndex = table.headers.findIndex((header) => /\bfees?\b/i.test(header));
    if (courseIndex < 0 || feeIndex < 0) continue;

    for (const row of table.rows) {
      const course = row[courseIndex]?.trim();
      const fee = row[feeIndex]?.trim();
      if (!course || !fee) continue;
      const key = `${course.toLowerCase()}|${fee.toLowerCase()}|${table.sourceUrl}`;
      if (!unique.has(key)) unique.set(key, { course, fee, sourceUrl: table.sourceUrl });
    }
  }
  return [...unique.values()];
}

function feeTypeLabel(value: string) {
  const normalized = value.toLocaleLowerCase();
  const perYear = /\bper\s+year\b|\/\s*(?:year|yr|annum)\b|\bannually\b/.test(normalized);
  if (perYear && /\btuition\b/.test(normalized)) return "Annual tuition (as stated)";
  if (perYear) return "Annual fees (as stated)";
  if (/\bper\s+semester\b|\/\s*semester\b|\bsemester fee/.test(normalized)) {
    return "Semester fees (as stated)";
  }
  if (/\btotal\b.*\bfees?\b|\bfull course\b|\bentire course\b/.test(normalized)) {
    return "Total course fees (as stated)";
  }
  if (/\bhostel\b/.test(normalized)) return "Hostel fees (as stated)";
  return "Source-reported fee (period/category not specified)";
}

function safeSourceUrl(value?: string | null) {
  if (!value) return "";
  try {
    const url = new URL(value.trim());
    if (url.protocol !== "http:" && url.protocol !== "https:") return "";
    if (/(^|\.)collegedekho\.com$/i.test(url.hostname)) return "";
    return url.toString();
  } catch {
    return "";
  }
}

function safeWebsiteUrl(website: string) {
  if (!website) return "";
  return safeSourceUrl(/^https?:\/\//i.test(website) ? website : `https://${website}`);
}

function accreditationLabels(college: CollegeDetail) {
  const values = [
    college.detail?.naac_grade_display,
    college.detail?.university_affiliation,
    college.detail?.approval_bodies,
    college.detail?.nirf_ranking != null ? `NIRF rank ${college.detail.nirf_ranking}` : "",
    college.detail?.nba_accredited === true
      ? "NBA accredited"
      : college.detail?.nba_accredited === false
        ? "NBA not accredited"
        : "",
    ...college.accreditations.map((item) =>
      [
        item.body_display || item.body,
        item.grade_or_status,
        item.scope_label,
        item.rank_value ? `Rank ${item.rank_value}` : "",
        item.rank_year ? String(item.rank_year) : "",
      ].filter(Boolean).join(" · "),
    ),
  ];
  const seen = new Set<string>();
  return values.filter((value): value is string => typeof value === "string" && Boolean(value.trim()))
    .map((value) => value.trim()).filter((value) => {
    if (!value) return false;
    const key = value.toLocaleLowerCase();
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function formatLocation(college: CollegeDetail) {
  return [college.city_name, college.state_name, college.country_name]
    .filter(Boolean)
    .join(", ");
}

function formatInstitutionType(value: string) {
  const formatted = value
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  if (/^(college or university|college|institution)$/i.test(formatted)) return "";
  return formatted.replace(/\b\w/g, (letter) => letter.toLocaleUpperCase());
}

function sourceDatasetLabel(dataset: string) {
  const knownLabels: Record<string, string> = {
    affiliations: "Affiliation records",
    cutoffs: "Cutoff and admissions records",
    faculty: "Faculty records",
    placements: "Placement records",
    scholarships: "Scholarship records",
  };
  return knownLabels[dataset.toLowerCase()]
    || dataset.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function uniqueSourceRows(rows: CollegeDetail["source_details"]) {
  const unique = new Map<string, CollegeDetail["source_details"][number]>();
  for (const row of rows) {
    const key = [
      row.dataset,
      row.source_url,
      row.section_name,
      row.record_type,
      row.heading,
      row.field,
      row.value,
    ].join("|");
    if (!unique.has(key)) unique.set(key, row);
  }
  return [...unique.values()];
}

function tablePresentation(table: DetailTable) {
  if (table.headers.length) {
    return { headers: table.headers, rows: table.rows };
  }
  if (table.sectionType === "placement" && table.rows.length > 1) {
    return { headers: table.rows[0]!, rows: table.rows.slice(1) };
  }
  return { headers: [], rows: table.rows };
}

function SourceTable({ table }: { table: DetailTable }) {
  const { headers, rows } = tablePresentation(table);
  const sourceUrl = safeSourceUrl(table.sourceUrl);
  return (
    <div className="at-college__source-table-wrap">
      <table className="at-college__source-table">
        {headers.length > 0 && (
          <thead>
            <tr>{headers.map((header, index) => (
              <th key={`${header}-${index}`} scope="col">{header || (index === 0 ? "Metric" : `Value ${index}`)}</th>
            ))}</tr>
          </thead>
        )}
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={`${rowIndex}-${row.join("|")}`}>
              {row.map((cell, cellIndex) => (
                headers.length > 0
                  ? <td key={`${cellIndex}-${cell}`}>{cell || "—"}</td>
                  : cellIndex === 0
                    ? <th key={`${cellIndex}-${cell}`} scope="row">{cell}</th>
                    : <td key={`${cellIndex}-${cell}`}>{cell || "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {sourceUrl && (
        <a className="at-college__source-link" href={sourceUrl} target="_blank" rel="noreferrer">
          Source <ExternalLink size={14} aria-hidden="true" />
        </a>
      )}
    </div>
  );
}

function CollegeHero({
  college,
  cover,
  categoryPath,
  categoryLabel,
  location,
}: {
  college: CollegeDetail;
  cover: string;
  categoryPath: string;
  categoryLabel: string;
  location: string;
}) {
  const openEnquiry = useCollegeEnquiry();
  const { comparedSchools, comparedColleges, toggleCollege } = useSearchExperience();
  const { toast } = useToast();
  const websiteUrl = safeWebsiteUrl(college.website);
  const badges = accreditationLabels(college);
  const compared = comparedColleges.some((item) => item.college_id === college.college_id);

  function compareCollege() {
    if (
      !compared &&
      comparedSchools.length + comparedColleges.length >= MAX_COMPARED_INSTITUTIONS
    ) {
      toast(`Compare up to ${MAX_COMPARED_INSTITUTIONS} institutions at a time.`, "warn");
      return;
    }
    toggleCollege(college);
  }

  return (
    <>
      <nav className="at-college__breadcrumb" aria-label="Breadcrumb">
        <Link href="/">Home</Link>
        <span aria-hidden="true">/</span>
        <Link href={categoryPath}>{categoryLabel}</Link>
        <span aria-hidden="true">/</span>
        <span aria-current="page">{college.college_name}</span>
      </nav>
      <header className="at-college__hero">
        <div className="at-college__hero-content">
          <div className="at-college__identity-panel">
            <div className="at-college__identity">
              {college.logo_url && (
                <div className="at-college__logo-frame">
                  <Image src={publicCollegeImageUrl(college.logo_url)} alt={`${college.college_name} logo`} width={92} height={92} unoptimized />
                </div>
              )}
              <div>
                <p className="at-college__eyebrow">{categoryLabel}</p>
                <h1>{college.college_name}</h1>
                <div className="at-college__hero-meta">
                  {location && <span><MapPin size={16} aria-hidden="true" />{location}</span>}
                  {college.established_year && (
                    <span><CalendarDays size={16} aria-hidden="true" />Established {college.established_year}</span>
                  )}
                  {formatInstitutionType(college.institution_type) && (
                    <span>{formatInstitutionType(college.institution_type)}</span>
                  )}
                </div>
                {badges.length > 0 && (
                  <ul className="at-college__badges" aria-label="Accreditation and affiliation">
                    {badges.slice(0, 4).map((badge) => (
                      <li key={badge}><BadgeCheck size={14} aria-hidden="true" />{badge}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
            <div className="at-college__hero-actions">
              <CollegeShortlistButton
                className="at-college__button at-college__button--light"
                institution={college}
                label="Shortlist"
                labelWhenSaved="Shortlisted"
              />
              <button
                className="at-college__button at-college__button--light"
                type="button"
                onClick={compareCollege}
                aria-pressed={compared}
              >
                <ArrowLeftRight size={16} aria-hidden="true" />
                {compared ? "In compare" : "Compare"}
              </button>
              {websiteUrl && (
                <a className="at-college__button at-college__button--light" href={websiteUrl} target="_blank" rel="noreferrer">
                  Official website <ArrowUpRight size={17} aria-hidden="true" />
                </a>
              )}
              <button
                className="at-college__button at-college__button--gold"
                type="button"
                onClick={openEnquiry}
              >
                Enquire now
              </button>
            </div>
          </div>
          <div className="at-college__hero-cover">
            {cover ? (
              <Image
                className="at-college__hero-image"
                src={cover}
                alt={`${college.college_name} campus`}
                fill
                priority
                sizes="(max-width: 900px) 100vw, 50vw"
                unoptimized
              />
            ) : (
              <div className="at-college__hero-image-fallback" aria-hidden="true" />
            )}
          </div>
        </div>
      </header>
    </>
  );
}

function CollegeContactCard({
  college,
  location,
}: {
  college: CollegeDetail;
  location: string;
}) {
  const openEnquiry = useCollegeEnquiry();
  const websiteUrl = safeWebsiteUrl(college.website);
  const mapQuery = [college.address, location].filter(Boolean).join(", ");
  return (
    <aside id="contact" className="at-college__contact-card" aria-label="College contact information">
      <div className="at-college__contact-heading">
        {college.logo_url && (
          <Image
            src={publicCollegeImageUrl(college.logo_url)}
            alt=""
            width={54}
            height={54}
            unoptimized
          />
        )}
        <div>
          <span>College information</span>
          <h2>{college.college_name}</h2>
        </div>
      </div>
      <dl className="at-college__contact-list">
        {location && <div><dt><MapPin size={16} aria-hidden="true" />Location</dt><dd>{location}</dd></div>}
        {college.address && <div><dt>Address</dt><dd>{college.address}</dd></div>}
        {college.phone && <div><dt><Phone size={16} aria-hidden="true" />Phone</dt><dd><a href={`tel:${college.phone.replace(/[^\d+]/g, "")}`}>{college.phone}</a></dd></div>}
        {college.email && <div><dt>Email</dt><dd><a href={`mailto:${college.email}`}>{college.email}</a></dd></div>}
        {websiteUrl && <div><dt>Website</dt><dd><a href={websiteUrl} target="_blank" rel="noreferrer">{college.website.replace(/^https?:\/\//i, "")}</a></dd></div>}
      </dl>
      <DirectoryMapPreview
        variant="profile"
        institutionName={college.college_name}
        query={mapQuery}
      />
      <button
        className="at-college__button at-college__button--primary at-college__contact-cta"
        type="button"
        onClick={openEnquiry}
      >
        Enquire now
      </button>
    </aside>
  );
}

function OverviewSection({ college }: { college: CollegeDetail }) {
  const badges = accreditationLabels(college);
  const accreditationSources = college.accreditations.flatMap((item, index) => {
    const sourceUrl = safeSourceUrl(item.source_url);
    return sourceUrl ? [{ sourceUrl, key: `${sourceUrl}-${index}` }] : [];
  });
  return (
    <section className="at-college__section at-college__overview" id="overview">
      <div className="at-college__section-heading">
        <p className="at-college__eyebrow">Institution overview</p>
        <h2>About {college.college_name}</h2>
      </div>
      {college.about
        ? <p className="at-college__about-text">{college.about}</p>
        : <p className="at-college__empty">An introduction has not been published in the available college data.</p>}
      {badges.length > 0 && (
        <div className="at-college__accreditations">
          <h3>Accreditation & affiliation</h3>
          <ul>{badges.map((badge) => <li key={badge}><BadgeCheck size={17} aria-hidden="true" />{badge}</li>)}</ul>
          {accreditationSources.length > 0 && (
            <div className="at-college__source-links">
              {accreditationSources.map((item) => (
                <a key={item.key} href={item.sourceUrl} target="_blank" rel="noreferrer">
                  Accreditation source <ExternalLink size={13} aria-hidden="true" />
                </a>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

function CourseCard({
  program,
  sharedEligibility,
}: {
  program: CollegeDetail["programs"][number];
  sharedEligibility: boolean;
}) {
  const exams = normalizeEntranceExams(program.entrance_exams);
  const sourceUrl = safeSourceUrl(program.source_url);
  const eligibilitySourceUrl = safeSourceUrl(program.eligibility_source_url);
  const examSourceUrl = safeSourceUrl(program.entrance_exams_source_url);
  const hasDetails = Boolean(
    (program.eligibility_criteria && !sharedEligibility)
    || program.cutoffs.length
    || sourceUrl
    || eligibilitySourceUrl
    || examSourceUrl,
  );

  return (
    <article className="at-college__course-card">
      <div className="at-college__course-topline">
        <span className="at-college__course-mark"><GraduationCap size={20} aria-hidden="true" /></span>
        {program.degree_level_display && <span className="at-college__course-level">{program.degree_level_display}</span>}
      </div>
      <h3>{program.program_name}</h3>
      <p className="at-college__degree">{program.degree_type_display}</p>
      <dl className="at-college__course-facts">
        {program.duration_years != null && <div><dt>Duration</dt><dd>{program.duration_years} years</dd></div>}
        {program.seats_available != null && <div><dt>Seats</dt><dd>{program.seats_available}</dd></div>}
        {exams.length > 0 && <div><dt>Entrance exams</dt><dd>{exams.join(", ")}</dd></div>}
      </dl>
      {(program.annual_tuition_fee != null || program.total_course_fee != null) && (
        <p className="at-college__course-fee">
          {program.annual_tuition_fee != null && <>Annual tuition: ₹{program.annual_tuition_fee}</>}
          {program.annual_tuition_fee != null && program.total_course_fee != null && " · "}
          {program.total_course_fee != null && <>Total course fees: ₹{program.total_course_fee}</>}
        </p>
      )}
      {hasDetails && (
        <details className="at-college__course-details">
          <summary>View course details</summary>
          {program.eligibility_criteria && !sharedEligibility && (
            <div>
              <h4>Eligibility information</h4>
              <p>{program.eligibility_criteria}</p>
            </div>
          )}
          {program.cutoffs.length > 0 && (
            <div>
              <h4>Published cutoff records</h4>
              <ul>
                {program.cutoffs.map((cutoff, index) => (
                  <li key={`${cutoff.exam_name}-${cutoff.academic_year_code}-${index}`}>
                    {[cutoff.exam_name, cutoff.academic_year_code, cutoff.category, cutoff.quota]
                      .filter(Boolean).join(" · ")}
                    {cutoff.opening_rank != null && ` · Opening rank ${cutoff.opening_rank}`}
                    {cutoff.closing_rank != null && ` · Closing rank ${cutoff.closing_rank}`}
                    {cutoff.percentile_score && ` · Percentile ${cutoff.percentile_score}`}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="at-college__source-links">
            {sourceUrl && <a href={sourceUrl} target="_blank" rel="noreferrer">Course source <ExternalLink size={13} aria-hidden="true" /></a>}
            {eligibilitySourceUrl && <a href={eligibilitySourceUrl} target="_blank" rel="noreferrer">Eligibility source <ExternalLink size={13} aria-hidden="true" /></a>}
            {examSourceUrl && <a href={examSourceUrl} target="_blank" rel="noreferrer">Exam source <ExternalLink size={13} aria-hidden="true" /></a>}
          </div>
        </details>
      )}
    </article>
  );
}

function CoursesSection({ programs }: { programs: CollegeDetail["programs"] }) {
  const [selectedLevel, setSelectedLevel] = useState("all");
  const levels = [...new Map(programs.map((program) => {
    const value = program.degree_level_display || program.degree_type_display;
    return [value.toLocaleLowerCase(), value];
  })).values()];
  const eligibilityCounts = new Map<string, number>();
  programs.forEach((program) => {
    const key = program.eligibility_criteria.trim().replace(/\s+/g, " ").toLocaleLowerCase();
    if (key) eligibilityCounts.set(key, (eligibilityCounts.get(key) || 0) + 1);
  });
  const visiblePrograms = programs.filter((program) => {
    const level = program.degree_level_display || program.degree_type_display;
    return selectedLevel === "all" || level === selectedLevel;
  });

  return (
    <section className="at-college__section" id="courses">
      <div className="at-college__section-heading at-college__section-heading--row">
        <div>
          <p className="at-college__eyebrow">Explore programmes</p>
          <h2>Courses & programs</h2>
        </div>
        {programs.length > 0 && (
          <span className="at-college__result-count">{visiblePrograms.length} of {programs.length} programs</span>
        )}
      </div>
      {levels.length > 1 && (
        <div className="at-college__filters" aria-label="Filter courses">
          <label>
            Course level
            <select value={selectedLevel} onChange={(event) => setSelectedLevel(event.target.value)}>
              <option value="all">All levels</option>
              {levels.map((level) => <option key={level} value={level}>{level}</option>)}
              </select>
          </label>
        </div>
      )}
      {visiblePrograms.length > 0 ? (
        <div className="at-college__course-grid">
          {visiblePrograms.map((program) => {
            const key = program.eligibility_criteria.trim().replace(/\s+/g, " ").toLocaleLowerCase();
            return (
              <CourseCard
                key={program.program_id}
                program={program}
                sharedEligibility={Boolean(key && (eligibilityCounts.get(key) || 0) > 1)}
              />
            );
          })}
        </div>
      ) : (
        <p className="at-college__empty">
          {programs.length ? "No programs match these filters." : "Course information has not been published in the available college data."}
        </p>
      )}
    </section>
  );
}

function FeesSection({
  programs,
  sourceFees,
}: {
  programs: CollegeDetail["programs"];
  sourceFees: SourceFee[];
}) {
  const feeRows = programs.flatMap((program) => {
    const rows: { course: string; label: string; amount: string; sourceUrl: string }[] = [];
    if (program.annual_tuition_fee != null) {
      rows.push({
        course: program.program_name,
        label: "Annual tuition",
        amount: `₹${program.annual_tuition_fee}`,
        sourceUrl: safeSourceUrl(program.fee_source_url || program.source_url),
      });
    }
    if (program.total_course_fee != null) {
      rows.push({
        course: program.program_name,
        label: "Total course fees",
        amount: `₹${program.total_course_fee}`,
        sourceUrl: safeSourceUrl(program.fee_source_url || program.source_url),
      });
    }
    if (program.fee_source_text.trim()) {
      rows.push({
        course: program.program_name,
          label: feeTypeLabel(program.fee_source_text),
        amount: program.fee_source_text,
        sourceUrl: safeSourceUrl(program.fee_source_url),
      });
    }
    return rows;
  });
  const knownFeeKeys = new Set(feeRows.map((row) => `${row.course.toLowerCase()}|${row.amount.toLowerCase()}`));
  const sourceFeeRows = sourceFees.filter((row) =>
    !knownFeeKeys.has(`${row.course.toLowerCase()}|${row.fee.toLowerCase()}`),
  );

  return (
    <section className="at-college__section" id="fees">
      <div className="at-college__section-heading">
        <p className="at-college__eyebrow">Cost information</p>
        <h2>Fees</h2>
      </div>
      {feeRows.length + sourceFeeRows.length > 0 ? (
        <div className="at-college__fee-table-wrap">
          <table className="at-college__fee-table">
            <thead><tr><th scope="col">Course</th><th scope="col">Fee type</th><th scope="col">Amount as published</th><th scope="col">Source</th></tr></thead>
            <tbody>
              {feeRows.map((row, index) => (
                <tr key={`${row.course}-${row.label}-${index}`}>
                  <th scope="row">{row.course}</th>
                  <td>{row.label}</td>
                  <td>{row.amount}</td>
                  <td>{row.sourceUrl ? <a href={row.sourceUrl} target="_blank" rel="noreferrer">View source</a> : "College data"}</td>
                </tr>
              ))}
              {sourceFeeRows.map((row, index) => (
                <tr key={`${row.course}-${row.fee}-${index}`}>
                  <th scope="row">{row.course}</th>
                  <td>{feeTypeLabel(row.fee)}</td>
                  <td>{row.fee}</td>
                  <td>{row.sourceUrl ? <a href={row.sourceUrl} target="_blank" rel="noreferrer">View source</a> : "Imported source"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="at-college__table-note">Fee labels and amounts are shown as recorded. A fee period is identified only when the source states one.</p>
        </div>
      ) : (
        <p className="at-college__empty">No course fee details are published in the available college data.</p>
      )}
    </section>
  );
}

function splitCriteriaSentences(criteria: string[]) {
  const seen = new Set<string>();
  return criteria.flatMap((value) => value.replace(/\s+/g, " ").split(/(?<=[.!?])\s+/))
    .map((sentence) => sentence.trim())
    .filter((sentence) => {
      if (!sentence) return false;
      const key = sentence.toLocaleLowerCase();
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}

function AdmissionsSection({ programs, sourceRows }: {
  programs: CollegeDetail["programs"];
  sourceRows: CollegeDetail["source_details"];
}) {
  const sentences = splitCriteriaSentences(programs.map((program) => program.eligibility_criteria).filter(Boolean));
  const qualifications = sentences.filter((sentence) =>
    /\b(eligible|bachelor|degree|aggregate|qualification|10\+2|recognized university)\b/i.test(sentence),
  );
  const selection = sentences.filter((sentence) =>
    /\b(selection|group discussion|personal interview|interview|admission procedure)\b/i.test(sentence),
  );
  const additional = sentences.filter((sentence) =>
    !qualifications.includes(sentence) && !selection.includes(sentence),
  );
  const exams = normalizeEntranceExams(programs.flatMap((program) => program.entrance_exams));
  const cutoffs = programs.flatMap((program) => program.cutoffs);
  const hasDetails = qualifications.length || selection.length || additional.length || exams.length || cutoffs.length || sourceRows.length;

  return (
    <section className="at-college__section" id="admissions">
      <div className="at-college__section-heading">
        <p className="at-college__eyebrow">How to apply</p>
        <h2>Admissions & eligibility</h2>
      </div>
      {hasDetails ? (
        <div className="at-college__admission-grid">
          {qualifications.length > 0 && (
            <article className="at-college__admission-card">
              <h3>Eligibility & qualifications</h3>
              <ul>{qualifications.map((sentence) => <li key={sentence}>{sentence}</li>)}</ul>
            </article>
          )}
          {exams.length > 0 && (
            <article className="at-college__admission-card">
              <h3>Entrance examinations</h3>
              <ul className="at-college__exam-list">{exams.map((exam) => <li key={exam}>{exam}</li>)}</ul>
            </article>
          )}
          {selection.length > 0 && (
            <article className="at-college__admission-card">
              <h3>Admission & selection</h3>
              <ul>{selection.map((sentence) => <li key={sentence}>{sentence}</li>)}</ul>
            </article>
          )}
          {additional.length > 0 && (
            <article className="at-college__admission-card">
              <h3>Additional requirements</h3>
              <ul>{additional.map((sentence) => <li key={sentence}>{sentence}</li>)}</ul>
            </article>
          )}
          {cutoffs.length > 0 && (
            <article className="at-college__admission-card at-college__admission-card--wide">
              <h3>Published cutoff records</h3>
              <ul>
                {cutoffs.map((cutoff, index) => (
                  <li key={`${cutoff.exam_name}-${cutoff.academic_year_code}-${index}`}>
                    {[cutoff.exam_name, cutoff.academic_year_code, cutoff.category, cutoff.quota]
                      .filter(Boolean).join(" · ")}
                    {cutoff.opening_rank != null && ` · Opening rank ${cutoff.opening_rank}`}
                    {cutoff.closing_rank != null && ` · Closing rank ${cutoff.closing_rank}`}
                    {cutoff.percentile_score && ` · Percentile ${cutoff.percentile_score}`}
                  </li>
                ))}
              </ul>
            </article>
          )}
          {sourceRows.length > 0 && (
            <details className="at-college__source-disclosure at-college__admission-card--wide">
              <summary>View {uniqueSourceRows(sourceRows).length} source-reported cutoff and admission records</summary>
              <SourceRecordGroups rows={sourceRows} />
            </details>
          )}
        </div>
      ) : (
        <p className="at-college__empty">Admission requirements have not been published in the available college data.</p>
      )}
    </section>
  );
}

function PlacementSection({
  placements,
  sourceTables,
}: {
  placements: CollegeDetail["placements"];
  sourceTables: DetailTable[];
}) {
  const structuredRows = placements.filter((row) =>
    row.highest_package_lpa || row.average_package_lpa || row.median_package_lpa
    || row.placement_percentage || row.total_offers != null || row.total_recruiters != null
    || row.top_recruiters.length,
  );
  const placementTables = sourceTables.filter((table) => table.sectionType === "placement");

  return (
    <section className="at-college__section" id="placements">
      <div className="at-college__section-heading">
        <p className="at-college__eyebrow">Career outcomes</p>
        <h2>Placements</h2>
      </div>
      {structuredRows.length > 0 && (
        <div className="at-college__placement-grid">
          {structuredRows.map((row, index) => {
            const facts = [
              row.highest_package_lpa && ["Highest package", `${row.highest_package_lpa} LPA`],
              row.average_package_lpa && ["Average package", `${row.average_package_lpa} LPA`],
              row.median_package_lpa && ["Median package", `${row.median_package_lpa} LPA`],
              row.placement_percentage && ["Placement percentage", `${row.placement_percentage}%`],
              row.total_offers != null && ["Offers", String(row.total_offers)],
              row.total_recruiters != null && ["Recruiters", String(row.total_recruiters)],
              row.top_recruiters.length > 0 && ["Recruiters listed", row.top_recruiters.join(", ")],
            ].filter((fact): fact is [string, string] => Boolean(fact));
            return (
              <article className="at-college__placement-card" key={`${row.academic_year_code}-${index}`}>
                <h3>{row.academic_year_code || "Reported placement data"}</h3>
                <dl>{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
              </article>
            );
          })}
        </div>
      )}
      {placementTables.length > 0 && (
        <div className="at-college__reported-data">
          <h3>Historical placement data reported by the source</h3>
          <p>These imported tables are presented as published and are not represented as independently verified placement metrics.</p>
          {placementTables.map((table, index) => <SourceTable key={`${table.title}-${index}`} table={table} />)}
        </div>
      )}
      {structuredRows.length === 0 && placementTables.length === 0 && (
        <p className="at-college__empty">Structured placement statistics are not available in the college data.</p>
      )}
    </section>
  );
}

function facilityIcon(name: string) {
  const normalized = name.toLocaleLowerCase();
  return FACILITY_ICONS.find(([terms]) => terms.some((term) => normalized.includes(term)))?.[1] || Building2;
}

function FacilitySection({ college }: { college: CollegeDetail }) {
  const facilities = new Map<string, { name: string; description: string; capacity: number | null }>();
  college.facilities.filter((facility) => facility.available).forEach((facility) => {
    const key = facility.facility_name.trim().toLocaleLowerCase();
    if (key && !facilities.has(key)) {
      facilities.set(key, {
        name: facility.facility_name.trim(),
        description: facility.description,
        capacity: facility.quantity_or_capacity,
      });
    }
  });
  college.source_facilities.forEach((name) => {
    const cleaned = name.trim();
    const key = cleaned.toLocaleLowerCase();
    if (cleaned && !facilities.has(key)) facilities.set(key, { name: cleaned, description: "", capacity: null });
  });

  return (
    <section className="at-college__section" id="facilities">
      <div className="at-college__section-heading">
        <p className="at-college__eyebrow">Campus life</p>
        <h2>Facilities & infrastructure</h2>
      </div>
      {facilities.size > 0 ? (
        <ul className="at-college__facility-grid">
          {[...facilities.values()].map((facility) => {
            const Icon = facilityIcon(facility.name);
            return (
              <li key={facility.name}>
                <span><Icon size={21} aria-hidden="true" /></span>
                <div>
                  <h3>{facility.name}</h3>
                  {facility.capacity != null && <p>Capacity: {facility.capacity}</p>}
                  {facility.description && <p>{facility.description}</p>}
                </div>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="at-college__empty">No facilities are listed in the available college data.</p>
      )}
    </section>
  );
}

function GalleryLightbox({
  photos,
  index,
  collegeName,
  onClose,
  onChange,
}: {
  photos: CollegeDetail["photos"];
  index: number;
  collegeName: string;
  onClose: () => void;
  onChange: (nextIndex: number) => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const photo = photos[index]!;
  const caption = photo.caption.trim() && !/^campus image$/i.test(photo.caption.trim())
    ? photo.caption.trim()
    : `${collegeName} campus image ${index + 1}`;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "ArrowLeft") onChange((index - 1 + photos.length) % photos.length);
      if (event.key === "ArrowRight") onChange((index + 1) % photos.length);
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [index, onChange, photos.length]);

  return (
    <dialog
      className="at-college__lightbox"
      ref={dialogRef}
      aria-label="Campus image viewer"
      onClose={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) dialogRef.current?.close();
      }}
    >
      <button className="at-college__lightbox-close" type="button" onClick={() => dialogRef.current?.close()} aria-label="Close image viewer">
        <X size={22} aria-hidden="true" />
      </button>
      {photos.length > 1 && (
        <>
          <button className="at-college__lightbox-arrow at-college__lightbox-arrow--prev" type="button" onClick={() => onChange((index - 1 + photos.length) % photos.length)} aria-label="Previous image">
            <ChevronLeft size={26} aria-hidden="true" />
          </button>
          <button className="at-college__lightbox-arrow at-college__lightbox-arrow--next" type="button" onClick={() => onChange((index + 1) % photos.length)} aria-label="Next image">
            <ChevronRight size={26} aria-hidden="true" />
          </button>
        </>
      )}
      <div className="at-college__lightbox-image">
        <Image src={photo.image_url} alt={caption} fill sizes="100vw" unoptimized />
      </div>
      <p className="at-college__lightbox-caption">{caption}<span>{index + 1} / {photos.length}</span></p>
    </dialog>
  );
}

function GallerySection({
  photos,
  collegeName,
}: {
  photos: CollegeDetail["photos"];
  collegeName: string;
}) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  const setNextIndex = useMemo(() => (nextIndex: number) => setActiveIndex(nextIndex), []);

  return (
    <section className="at-college__section" id="gallery">
      <div className="at-college__section-heading at-college__section-heading--row">
        <div>
          <p className="at-college__eyebrow">See the campus</p>
          <h2>Campus gallery</h2>
        </div>
        {photos.length > 0 && <span className="at-college__result-count">{photos.length} images</span>}
      </div>
      {photos.length > 0 ? (
        <div className="at-college__gallery-grid">
          {photos.map((photo, index) => {
            const caption = photo.caption.trim() && !/^campus image$/i.test(photo.caption.trim())
              ? photo.caption.trim()
              : "";
            return (
              <button
                className="at-college__gallery-item"
                key={photo.image_url}
                type="button"
                onClick={() => setActiveIndex(index)}
                aria-label={`Open ${caption || `${collegeName} campus image ${index + 1}`}`}
              >
                <Image
                  src={photo.image_url}
                  alt={photo.alt_text || caption || `${collegeName} campus`}
                  fill
                  sizes="(max-width: 640px) 100vw, (max-width: 1000px) 50vw, 33vw"
                  loading="lazy"
                  unoptimized
                />
                <span className="at-college__gallery-open"><Images size={17} aria-hidden="true" />View image</span>
                {caption && <span className="at-college__gallery-caption">{caption}</span>}
              </button>
            );
          })}
        </div>
      ) : (
        <p className="at-college__empty">Campus images are not available in the college data.</p>
      )}
      {activeIndex != null && (
        <GalleryLightbox
          photos={photos}
          index={activeIndex}
          collegeName={collegeName}
          onClose={() => setActiveIndex(null)}
          onChange={setNextIndex}
        />
      )}
    </section>
  );
}

function SourceRecordGroups({ rows }: { rows: CollegeDetail["source_details"] }) {
  const grouped = new Map<string, CollegeDetail["source_details"]>();
  uniqueSourceRows(rows).forEach((row) => {
    const current = grouped.get(row.dataset) || [];
    current.push(row);
    grouped.set(row.dataset, current);
  });

  return (
    <div className="at-college__source-groups">
      {[...grouped.entries()].map(([dataset, datasetRows]) => (
        <details key={dataset}>
          <summary>{sourceDatasetLabel(dataset)} · {datasetRows.length} records</summary>
          <ul className="at-college__record-list">
            {datasetRows.map((row, index) => {
              const sourceUrl = safeSourceUrl(row.source_url);
              return (
                <li key={`${dataset}-${row.source_url}-${row.field}-${index}`}>
                  <details>
                    <summary>{row.heading || row.field || row.section_name || row.record_type || "Captured source record"}</summary>
                    {row.value && <p>{row.value}</p>}
                    <div className="at-college__record-meta">
                      {row.page_title && <span>{row.page_title}</span>}
                      {row.collected_on && <span>Collected {row.collected_on}</span>}
                      {sourceUrl && <a href={sourceUrl} target="_blank" rel="noreferrer">Open source <ExternalLink size={13} aria-hidden="true" /></a>}
                    </div>
                  </details>
                </li>
              );
            })}
          </ul>
        </details>
      ))}
    </div>
  );
}

function AdditionalInformation({
  college,
  tables,
}: {
  college: CollegeDetail;
  tables: DetailTable[];
}) {
  const sourceRows = uniqueSourceRows(college.source_details);
  const similarRows = sourceRows.filter((row) =>
    /similar.?colleges?/i.test(`${row.dataset} ${row.section_name} ${row.field}`),
  );
  const otherRows = sourceRows.filter((row) => !similarRows.includes(row));
  const extraTables = tables.filter((table) =>
    table.sectionType && table.sectionType !== "placement" && table.sectionType !== "cutoff",
  );
  const hasAdditional = otherRows.length > 0 || extraTables.length > 0;

  return (
    <>
      {hasAdditional && (
        <section className="at-college__section at-college__additional" id="additional-information">
          <div className="at-college__section-heading">
            <p className="at-college__eyebrow">Imported source material</p>
            <h2>Additional information</h2>
          </div>
          <p className="at-college__section-intro">
            Details that do not map reliably to a primary profile field remain available here with their source references.
          </p>
          {extraTables.map((table, index) => (
            <details className="at-college__additional-table" key={`${table.title}-${index}`}>
              <summary>{table.title}</summary>
              <SourceTable table={table} />
            </details>
          ))}
          {otherRows.length > 0 && (
            <details className="at-college__source-disclosure">
              <summary>Browse {otherRows.length} original source records</summary>
              <SourceRecordGroups rows={otherRows} />
            </details>
          )}
        </section>
      )}
      {similarRows.length > 0 && (
        <section className="at-college__section at-college__similar" id="similar-colleges">
          <div className="at-college__section-heading">
            <p className="at-college__eyebrow">Continue exploring</p>
            <h2>Similar colleges</h2>
          </div>
          <SourceRecordGroups rows={similarRows} />
        </section>
      )}
    </>
  );
}

export default function CollegeProfile({
  college,
  categoryPath: requestedCategoryPath,
}: {
  college: CollegeDetail;
  categoryPath?: string;
}) {
  usePageCategory(college.categories.includes("ENGINEERING") ? "ENGINEERING_COLLEGE" : "MANAGEMENT_COLLEGE");
  const [profileFaqs, setProfileFaqs] = useState<SchoolFAQListItem[]>([]);
  const [profileFaqError, setProfileFaqError] = useState("");

  useEffect(() => {
    colleges.trackEngagement(college.college_id, "PROFILE_VIEW").catch((reason: unknown) => {
      console.error("Could not record this college profile view.", reason);
    });
  }, [college.college_id]);

  const isEngineering = college.categories.includes("ENGINEERING");
  useEffect(() => {
    let active = true;
    schools.faqs({
      page_scope: "PROFILE",
      institution_type: "COLLEGE",
      college_category: isEngineering ? "ENGINEERING" : "MANAGEMENT",
      country: college.country_id,
      state: college.state_id,
      city: college.city_id,
    })
      .then((items) => {
        if (active) {
          setProfileFaqs(items);
          setProfileFaqError("");
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setProfileFaqs([]);
          setProfileFaqError(reason instanceof Error ? reason.message : "Could not load college FAQs.");
        }
      });
    return () => {
      active = false;
    };
  }, [college.city_id, college.country_id, college.state_id, isEngineering]);

  const categoryPath = requestedCategoryPath
    ?? collegeDirectoryPath(isEngineering ? "ENGINEERING" : "MANAGEMENT");
  const categoryLabel = college.categories
    .map((category) => category === "ENGINEERING" ? "Engineering college" : "Management college")
    .join(" · ") || "College";
  const location = formatLocation(college);
  const cover = publicCollegeImageUrl(
    college.cover_image_url || college.photos[0]?.image_url || ""
  );
  const photos = dedupeCollegePhotos(college.photos, cover).map((photo) => ({
    ...photo,
    image_url: publicCollegeImageUrl(photo.image_url),
  }));
  const programs = dedupeCollegePrograms(college.programs);
  const tables = detailTables(college);
  const sourceFees = sourceFeeRows(tables);
  const cutoffRows = college.source_details.filter((row) => row.dataset.toLowerCase() === "cutoffs");
  const publicPath = collegeProfilePath(college);
  return (
    <CollegeEnquiryProvider college={college}>
      <JsonLd data={collegeJsonLd(college, publicPath)} />
      <main className="at-college-profile">
        <CollegeHero
          college={college}
          cover={cover}
          categoryPath={categoryPath}
          categoryLabel={categoryLabel}
          location={location}
        />
        <div className="at-college__layout">
          <div className="at-college__content">
            <OverviewSection college={college} />
            <CoursesSection programs={programs} />
            <FeesSection programs={programs} sourceFees={sourceFees} />
            <AdmissionsSection programs={programs} sourceRows={cutoffRows} />
            <PlacementSection placements={college.placements} sourceTables={tables} />
            <FacilitySection college={college} />
            <GallerySection photos={photos} collegeName={college.college_name} />
            <AdditionalInformation college={college} tables={tables} />
            <SchoolFaqList
              schoolName={college.college_name}
              city={location}
              description={`Common questions about ${college.college_name} and its published college information.`}
              items={profileFaqs}
            />
            {profileFaqError && <p className="at-college__empty" role="alert">{profileFaqError}</p>}
            <section className="at-college__section" id="reviews">
              <div className="at-college__section-heading">
                <p className="at-college__eyebrow">Community experiences</p>
                <h2>Reviews</h2>
              </div>
              <SchoolReviews
                collegeId={college.college_id}
                schoolName={college.college_name}
                initialReviews={[]}
                initialSummary={null}
              />
            </section>
            {college.verification_status !== "VERIFIED" && (
              <p className="at-college__verification-note">College profile pending verification.</p>
            )}
          </div>
          <CollegeContactCard college={college} location={location} />
        </div>
      </main>
    </CollegeEnquiryProvider>
  );
}
