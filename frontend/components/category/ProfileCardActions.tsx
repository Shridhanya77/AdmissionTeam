"use client";

import { SchoolEnquiryButton } from "@/components/SchoolProfileActions";
import SchoolShortlistButton from "@/components/SchoolShortlistButton";
import { schoolDetailToListItem, type SchoolDetail } from "@/lib/api";
import { MAX_COMPARED_SCHOOLS, useSearchExperience } from "@/lib/search-experience";

export default function ProfileCardActions({ school }: { school: SchoolDetail }) {
  const { comparedSchools, toggleSchool } = useSearchExperience();
  const compared = comparedSchools.some((item) => item.school_id === school.school_id);

  return (
    <div className="at-dossier__actions">
      <SchoolShortlistButton
        schoolId={school.school_id}
        schoolName={school.school_name}
        className="at-dossier__save"
        label="Shortlist"
      />
      <div className="at-dossier__action-row">
        <button
          type="button"
          onClick={() => {
            if (!compared && comparedSchools.length >= MAX_COMPARED_SCHOOLS) return;
            toggleSchool(schoolDetailToListItem(school));
          }}
        >
          {compared ? "In compare" : "Compare"}
        </button>
        <SchoolEnquiryButton className="">Enquire now</SchoolEnquiryButton>
      </div>
      {!compared && comparedSchools.length >= MAX_COMPARED_SCHOOLS && (
        <p className="at-dossier__hint">You can compare up to {MAX_COMPARED_SCHOOLS} institutions.</p>
      )}
    </div>
  );
}
