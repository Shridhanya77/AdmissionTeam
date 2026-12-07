"use client";

import { useEffect, useState } from "react";
import SchoolFaqList from "@/components/SchoolFaqList";
import { schools, type SchoolFAQListItem } from "@/lib/api";

export default function InstitutionProfileFAQs({
  institutionName,
  city,
  institutionType,
  collegeCategory,
  stateId,
  cityId,
  boardId,
  schoolTypeId,
}: {
  institutionName: string;
  city: string;
  institutionType: "SCHOOL" | "COLLEGE";
  collegeCategory?: "ENGINEERING" | "MANAGEMENT";
  stateId?: string;
  cityId?: string;
  boardId?: string;
  schoolTypeId?: string;
}) {
  const [items, setItems] = useState<SchoolFAQListItem[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    schools.faqs({
      page_scope: "PROFILE",
      institution_type: institutionType,
      ...(collegeCategory ? { college_category: collegeCategory } : {}),
      ...(stateId ? { state: stateId } : {}),
      ...(cityId ? { city: cityId } : {}),
      ...(boardId ? { board: boardId } : {}),
      ...(schoolTypeId ? { school_type: schoolTypeId } : {}),
    })
      .then((rows) => {
        if (active) {
          setItems(rows);
          setError("");
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setItems([]);
          setError(reason instanceof Error ? reason.message : "Could not load profile FAQs.");
        }
      });
    return () => {
      active = false;
    };
  }, [institutionType, collegeCategory, stateId, cityId, boardId, schoolTypeId]);

  return (
    <>
      <SchoolFaqList
        schoolName={institutionName}
        city={city}
        description={`Common questions about ${institutionName}${city ? ` in ${city}` : ""}.`}
        items={items}
      />
      {error && <p className="at-dossier__missing" role="alert">Staff-managed FAQs could not be loaded: {error}</p>}
    </>
  );
}
