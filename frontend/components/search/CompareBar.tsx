"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeftRight, Bookmark } from "lucide-react";
import ShortlistPanel from "@/components/search/ShortlistPanel";
import { useInstitutionShortlist } from "@/lib/institution-shortlist";
import { useSearchExperience } from "@/lib/search-experience";
import { trackSearchEvent } from "@/lib/search-analytics";

export default function CompareBar() {
  const [shortlistOpen, setShortlistOpen] = useState(false);
  const { comparedSchools, comparedColleges } = useSearchExperience();
  const { items } = useInstitutionShortlist();
  const compareCount = comparedSchools.length + comparedColleges.length;

  return (
    <>
      <aside className="at-floating-actions" aria-label="Institution tools">
        <Link
          className="at-floating-actions__button at-floating-actions__button--compare"
          href="/compare/"
          title="Compare Institutions"
          aria-label={`Compare Institutions, ${compareCount} selected`}
          data-tooltip="Compare Institutions"
          onClick={() => trackSearchEvent("compare_opened")}
        >
          <ArrowLeftRight size={21} aria-hidden="true" />
          <span className="at-floating-actions__badge" aria-hidden="true">{compareCount}</span>
        </Link>
        <button
          className="at-floating-actions__button at-floating-actions__button--shortlist"
          type="button"
          title="My Shortlist"
          aria-label={`My Shortlist, ${items.length} saved`}
          aria-expanded={shortlistOpen}
          aria-controls="at-shortlist-panel"
          data-tooltip="My Shortlist"
          onClick={() => setShortlistOpen(true)}
        >
          <Bookmark size={21} aria-hidden="true" />
          <span className="at-floating-actions__badge" aria-hidden="true">{items.length}</span>
        </button>
      </aside>
      <ShortlistPanel open={shortlistOpen} onClose={() => setShortlistOpen(false)} />
    </>
  );
}
