"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { colleges, schools, type CollegeListItem, type SchoolListItem } from "@/lib/api";
import { collegeProfilePath } from "@/lib/college-urls";
import { schoolListPath } from "@/lib/school-urls";

function UnifiedSearchResults({ query }: { query: string }) {
  const [loading, setLoading] = useState(true);
  const [schoolResults, setSchoolResults] = useState<SchoolListItem[]>([]);
  const [collegeResults, setCollegeResults] = useState<CollegeListItem[]>([]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.allSettled([
      schools.list({ search: query, page_size: 24, status: true }),
      colleges.list({ category: "ENGINEERING", search: query, page_size: 24 }),
      colleges.list({ category: "MANAGEMENT", search: query, page_size: 24 }),
    ]).then(([schoolResponse, engineeringResponse, managementResponse]) => {
      if (!active) return;
      setSchoolResults(
        schoolResponse.status === "fulfilled" ? schoolResponse.value.results : [],
      );
      const engineering = engineeringResponse.status === "fulfilled"
        ? engineeringResponse.value.results
        : [];
      const management = managementResponse.status === "fulfilled"
        ? managementResponse.value.results
        : [];
      setCollegeResults(
        [...engineering, ...management].filter((item, index, rows) =>
          rows.findIndex((row) => row.college_id === item.college_id) === index
        ),
      );
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [query]);

  if (!query) return <p>Enter a school or college name to search.</p>;
  if (loading) return <p role="status">Searching schools and colleges...</p>;

  return (
    <div className="at-unified-search" style={{ maxWidth: 1120, margin: "0 auto", padding: "32px 20px" }}>
      <h1>Search results for "{query}"</h1>
      <p>Schools, engineering colleges, and management colleges.</p>

      <section>
        <h2>Schools ({schoolResults.length})</h2>
        {schoolResults.length === 0 ? <p>No matching schools found.</p> : (
          <div style={{ display: "grid", gap: 12 }}>
            {schoolResults.map((school) => (
              <Link
                key={school.school_id}
                href={schoolListPath(school)}
                style={{ border: "1px solid #ddd", borderRadius: 12, padding: 16, color: "inherit", textDecoration: "none" }}
              >
                <strong>{school.school_name}</strong>
                <div>{[school.city_name, school.state_name].filter(Boolean).join(", ")}</div>
                <small>
                  {school.review_count > 0 ? `${school.review_count} reviews` : "No reviews"}
                  {(school as SchoolListItem & { display_view_count?: number }).display_view_count
                    ? ` · ${(school as SchoolListItem & { display_view_count?: number }).display_view_count} views`
                    : ""}
                </small>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section style={{ marginTop: 32 }}>
        <h2>Colleges ({collegeResults.length})</h2>
        {collegeResults.length === 0 ? <p>No matching colleges found.</p> : (
          <div style={{ display: "grid", gap: 12 }}>
            {collegeResults.map((college) => (
              <Link
                key={college.college_id}
                href={collegeProfilePath(college)}
                style={{ border: "1px solid #ddd", borderRadius: 12, padding: 16, color: "inherit", textDecoration: "none" }}
              >
                <strong>{college.college_name}</strong>
                <div>{[college.city_name, college.state_name].filter(Boolean).join(", ")}</div>
                <small>
                  {college.review_count > 0 ? `${college.review_count} reviews` : "No reviews"}
                  {(college.display_view_count ?? college.profile_view_count ?? 0) > 0
                    ? ` · ${college.display_view_count ?? college.profile_view_count} views`
                    : ""}
                </small>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function SearchParamsResults() {
  const params = useSearchParams();
  const query = (params.get("q") || "").trim();
  return <UnifiedSearchResults query={query} />;
}

export default function UnifiedSearchPage() {
  return (
    <Suspense fallback={<p style={{ padding: 32 }}>Loading search...</p>}>
      <SearchParamsResults />
    </Suspense>
  );
}
