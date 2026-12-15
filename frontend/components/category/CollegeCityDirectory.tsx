"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { collegeDirectoryPath } from "@/lib/college-urls";
import CollegeDirectory from "@/components/category/CollegeDirectory";
import ManagedCmsText from "@/components/contact/ManagedCmsText";

export default function CollegeCityDirectory({
  cityId,
  stateId = "",
  stateSlug = "",
  citySlug = "",
  countrySlug = "india",
}: {
  cityId: string;
  stateId?: string;
  stateSlug?: string;
  citySlug?: string;
  countrySlug?: string;
}) {
  const router = useRouter();
  const [category, setCategory] = useState<"ENGINEERING" | "MANAGEMENT">("ENGINEERING");
  const isEngineering = category === "ENGINEERING";

  function chooseCategory(next: "ENGINEERING" | "MANAGEMENT") {
    setCategory(next);
    router.replace(
      collegeDirectoryPath(next, { country: countrySlug, state: stateSlug, city: citySlug }),
      { scroll: false },
    );
  }

  return (
    <div className="at-college-city">
      <header className="at-college-city__header">
        <ManagedCmsText fieldKey="city-college-kicker" fallback="Explore by city" as="p" />
        <ManagedCmsText fieldKey="city-college-heading" fallback="Colleges in this city" as="h1" />
        <ManagedCmsText fieldKey="city-college-description" fallback="Choose an engineering or management directory to browse the local listings." as="span" />
      </header>
      <div className="at-college-city__tabs" role="group" aria-label="Choose a college category">
        <button
          type="button"
          className={isEngineering ? "is-active" : ""}
          aria-pressed={isEngineering}
          onClick={() => chooseCategory("ENGINEERING")}
        >
          Engineering
        </button>
        <button
          type="button"
          className={!isEngineering ? "is-active" : ""}
          aria-pressed={!isEngineering}
          onClick={() => chooseCategory("MANAGEMENT")}
        >
          Management
        </button>
      </div>
      <CollegeDirectory
        key={category}
        category={category}
        title={isEngineering ? "Engineering colleges in this city" : "Management colleges in this city"}
        intro="Compare published college profiles, courses, and user feedback."
        emptyLabel="No colleges are published for this category in the selected city yet."
        image={isEngineering ? "/branding/category-engineering.jpg" : "/branding/category-management.jpg"}
        initialFilters={{ state: stateId, city: cityId }}
      />
    </div>
  );
}
