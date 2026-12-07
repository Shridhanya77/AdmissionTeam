"use client";

import { useState } from "react";
import Link from "next/link";
import type { ReactNode } from "react";
import { ArrowLeftRight, ArrowRight, Check, Share2 } from "lucide-react";
import { schoolDetailToListItem, type SchoolDetail } from "@/lib/api";
import { MAX_COMPARED_SCHOOLS, useSearchExperience } from "@/lib/search-experience";
import { trackSearchEvent } from "@/lib/search-analytics";
import { useSchoolEnquiry } from "./SchoolEnquiryDialog";
import SchoolShortlistButton from "@/components/SchoolShortlistButton";

export function SchoolEnquiryButton({
  className,
  children,
}: {
  className: string;
  children: ReactNode;
}) {
  const enquiry = useSchoolEnquiry();

  return (
    <button className={className} type="button" onClick={() => enquiry?.open()}>
      {children}
    </button>
  );
}

export default function SchoolProfileActions({ school }: { school: SchoolDetail }) {
  const { comparedSchools, comparedColleges, hydrated, toggleSchool } = useSearchExperience();
  const [message, setMessage] = useState("");
  const compared = comparedSchools.some((item) => item.school_id === school.school_id);

  function toggleCompare() {
    if (!compared && comparedSchools.length + comparedColleges.length >= MAX_COMPARED_SCHOOLS) {
      setMessage(`You can compare up to ${MAX_COMPARED_SCHOOLS} institutions. Remove one from your comparison first.`);
      return;
    }
    toggleSchool(schoolDetailToListItem(school));
    trackSearchEvent("school_compared", { selected: !compared });
    setMessage(compared ? "School removed from comparison." : "School added to comparison.");
  }

  async function shareProfile() {
    const shareData = {
      title: school.school_name,
      text: `Explore ${school.school_name} on AdmissionTeam.`,
      url: window.location.href,
    };
    try {
      if (navigator.share) {
        await navigator.share(shareData);
        setMessage("School profile shared.");
      } else {
        await navigator.clipboard.writeText(shareData.url);
        setMessage("School profile link copied.");
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setMessage("Could not share the link. Copy the page URL from your browser.");
    }
  }

  return (
    <div className="school-detail__extra-actions">
      <button
        className="detail-button"
        type="button"
        onClick={toggleCompare}
        disabled={!hydrated}
        aria-pressed={compared}
      >
        {compared ? <Check size={16} /> : <ArrowLeftRight size={16} />}
        {compared ? "Added to compare" : "Compare"}
      </button>
      <SchoolShortlistButton
        className="detail-button"
        school={school}
        label="Shortlist"
        labelWhenSaved="Shortlisted"
      />
      <button className="detail-button" type="button" onClick={shareProfile}>
        <Share2 size={16} /> Share
      </button>
      {compared && (
        <Link className="detail-button school-detail__compare-link" href="/compare/">
          <ArrowRight size={16} /> View comparison
        </Link>
      )}
      <span className="school-detail__action-status" role="status" aria-live="polite">
        {message}
      </span>
    </div>
  );
}
