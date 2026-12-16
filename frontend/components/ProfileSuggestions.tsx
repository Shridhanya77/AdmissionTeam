"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { colleges, schools, type CollegeListItem, type SchoolFilters, type SchoolListItem } from "@/lib/api";
import { collegeDirectoryPath, collegeProfilePath } from "@/lib/college-urls";
import { schoolListPath, schoolSearchPath } from "@/lib/school-urls";

const RECENT_SEARCHES_KEY = "boardingeu:recent-searches";

type Suggestion = {
  id: string;
  name: string;
  href: string;
  meta: string;
};

function readRecentSearches() {
  try {
    const stored = JSON.parse(window.localStorage.getItem(RECENT_SEARCHES_KEY) || "[]");
    return Array.isArray(stored)
      ? stored.filter((item): item is string => typeof item === "string" && item.trim().length > 0).slice(0, 6)
      : [];
  } catch {
    return [];
  }
}

export default function ProfileSuggestions({
  title,
  eyebrow,
  kind,
  excludeId,
  schoolFilters,
  collegeCategory,
  collegeCityId,
  collegeStateId,
  searchKind,
  loadMatches = true,
}: {
  title: string;
  eyebrow: string;
  kind: "school" | "college";
  excludeId: string;
  schoolFilters?: SchoolFilters;
  collegeCategory?: "ENGINEERING" | "MANAGEMENT";
  collegeCityId?: string;
  collegeStateId?: string;
  searchKind: "school" | "engineering" | "management";
  loadMatches?: boolean;
}) {
  const [recent, setRecent] = useState<string[]>([]);
  const [items, setItems] = useState<Suggestion[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    setRecent(readRecentSearches());
  }, []);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!loadMatches) return;
      try {
        if (kind === "school") {
          const ranked = await schools.popular({ ...schoolFilters, page_size: 6 });
          const next = ranked
            .filter((school) => school.school_id !== excludeId)
            .slice(0, 4)
            .map(schoolSuggestion);
          if (active) setItems(next);
          return;
        }
        if (!collegeCategory) return;
        const cityPage = collegeCityId
          ? await colleges.list({
            category: collegeCategory,
            city: collegeCityId,
            ordering: "-review_count",
            page_size: 8,
          })
          : null;
        let rows = (cityPage?.results ?? []).filter((college) => college.college_id !== excludeId);
        if (rows.length < 3 && collegeStateId) {
          const statePage = await colleges.list({
            category: collegeCategory,
            state: collegeStateId,
            ordering: "-review_count",
            page_size: 8,
          });
          const seen = new Set(rows.map((college) => college.college_id));
          rows = [
            ...rows,
            ...statePage.results.filter((college) => college.college_id !== excludeId && !seen.has(college.college_id)),
          ];
        }
        if (active) {
          setItems(
            rows
              .filter((college) => college.categories.includes(collegeCategory))
              .slice(0, 4)
              .map(collegeSuggestion),
          );
        }
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : "Suggestions could not be loaded.");
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [collegeCategory, collegeCityId, collegeStateId, excludeId, kind, loadMatches, JSON.stringify(schoolFilters ?? null)]);

  if (!recent.length && !items.length && !error) return null;

  return (
    <section className="at-profile-suggestions" aria-labelledby="profile-suggestions-heading">
      <p className="at-kicker">{eyebrow}</p>
      <h2 id="profile-suggestions-heading">{title}</h2>
      {error && <p role="alert">{error}</p>}
      {items.length > 0 && (
        <div className="at-profile-suggestions__grid">
          {items.map((item) => (
            <Link key={item.id} href={item.href}>
              <strong>{item.name}</strong>
              <span>{item.meta}</span>
            </Link>
          ))}
        </div>
      )}
      {recent.length > 0 && (
        <div className="at-profile-suggestions__recent">
          <h3>Recent searches</h3>
          <ul>
            {recent.map((term) => (
              <li key={term}>
                <Link href={searchPathForTerm(searchKind, term)}>{term}</Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function searchPathForTerm(kind: "school" | "engineering" | "management", term: string): string {
  if (kind === "school") return schoolSearchPath(term);
  const category = kind === "engineering" ? "ENGINEERING" : "MANAGEMENT";
  return `${collegeDirectoryPath(category)}?search=${encodeURIComponent(term)}`;
}

function schoolSuggestion(school: SchoolListItem): Suggestion {
  return {
    id: school.school_id,
    name: school.school_name,
    href: schoolListPath(school),
    meta: [school.city_name, school.state_name].filter(Boolean).join(", "),
  };
}

function collegeSuggestion(college: CollegeListItem): Suggestion {
  return {
    id: college.college_id,
    name: college.college_name,
    href: collegeProfilePath(college),
    meta: [college.city_name, college.state_name].filter(Boolean).join(", "),
  };
}
