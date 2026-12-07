"use client";

import { SchoolEnquiryButton } from "@/components/SchoolProfileActions";
import SchoolShortlistButton from "@/components/SchoolShortlistButton";
import { schoolDetailToListItem, type SchoolDetail } from "@/lib/api";
import { MAX_COMPARED_INSTITUTIONS, useSearchExperience } from "@/lib/search-experience";

export default function ProfileCardActions({ school }: { school: SchoolDetail }) {
  const { comparedSchools, comparedColleges, toggleSchool } = useSearchExperience();
  const atLimit = comparedSchools.length + comparedColleges.length >= MAX_COMPARED_INSTITUTIONS;
  const compared = comparedSchools.some((item) => item.school_id === school.school_id);

  return (
    <div className="at-dossier__actions">
      <SchoolShortlistButton
        school={school}
        className="at-dossier__save"
        label="Shortlist"
      />
      <div className="at-dossier__action-row">
        <button
          type="button"
          onClick={() => {
            if (!compared && atLimit) return;
            toggleSchool(schoolDetailToListItem(school));
          }}
          disabled={!compared && atLimit}
        >
          {compared ? "In compare" : "Compare"}
        </button>
        <SchoolEnquiryButton className="">Enquire now</SchoolEnquiryButton>
      </div>
      {!compared && atLimit && (
        <p className="at-dossier__hint">You can compare up to {MAX_COMPARED_INSTITUTIONS} institutions.</p>
      )}
    </div>
  );
}
