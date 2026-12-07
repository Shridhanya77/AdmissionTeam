"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { collegeDirectoryPath } from "@/lib/college-urls";
import CollegeDirectory from "@/components/category/CollegeDirectory";

export default function CollegeCityDirectory({
  cityId,
  stateId = "",
  stateSlug = "",
  citySlug = "",
}: {
  cityId: string;
  stateId?: string;
  stateSlug?: string;
  citySlug?: string;
}) {
  const router = useRouter();
  const [category, setCategory] = useState<"ENGINEERING" | "MANAGEMENT">("ENGINEERING");
  const isEngineering = category === "ENGINEERING";

  function chooseCategory(next: "ENGINEERING" | "MANAGEMENT") {
    setCategory(next);
    router.replace(
      collegeDirectoryPath(next, { state: stateSlug, city: citySlug }),
      { scroll: false },
    );
  }

  return (
    <div className="at-college-city">
      <header className="at-college-city__header">
        <p>Explore by city</p>
        <h1>Colleges in this city</h1>
        <span>Choose an engineering or management directory to browse the local listings.</span>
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
