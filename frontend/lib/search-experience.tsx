"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { ReactNode } from "react";
import { schools, type CollegeListItem, type SchoolListItem } from "@/lib/api";

const STORAGE_KEY = "boardingeu:school-comparison:v1";
const COLLEGE_STORAGE_KEY = "admissionteam:college-comparison:v1";
export const MAX_COMPARED_INSTITUTIONS = 4;
export const MAX_COMPARED_SCHOOLS = MAX_COMPARED_INSTITUTIONS;

type SearchExperienceValue = {
  comparedSchools: SchoolListItem[];
  comparedColleges: CollegeListItem[];
  hydrated: boolean;
  limitReached: boolean;
  storageError: string | null;
  toggleSchool: (school: SchoolListItem) => void;
  toggleCollege: (college: CollegeListItem) => void;
  assignSchoolToSlot: (index: number, school: SchoolListItem) => void;
  removeSchool: (schoolId: string) => void;
  removeCollege: (collegeId: string) => void;
  clearSchools: () => void;
  clearColleges: () => void;
  clearAllComparisons: () => void;
};

const SearchExperienceContext =
  createContext<SearchExperienceValue | null>(null);

function isSchoolList(value: unknown): value is SchoolListItem[] {
  return (
    Array.isArray(value) &&
    value.every(
      (school): school is SchoolListItem =>
        typeof school === "object" &&
        school !== null &&
        "school_id" in school &&
        typeof school.school_id === "string" &&
        "school_name" in school &&
        typeof school.school_name === "string"
    )
  );
}

function isCollegeList(value: unknown): value is CollegeListItem[] {
  return (
    Array.isArray(value) &&
    value.every(
      (college): college is CollegeListItem =>
        typeof college === "object" &&
        college !== null &&
        "college_id" in college &&
        typeof college.college_id === "string" &&
        "college_name" in college &&
        typeof college.college_name === "string"
    )
  );
}

export function SearchExperienceProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [comparedSchools, setComparedSchools] = useState<SchoolListItem[]>([]);
  const [comparedColleges, setComparedColleges] = useState<CollegeListItem[]>([]);
  const [hydrated, setHydrated] = useState(false);
  const [limitReached, setLimitReached] = useState(false);
  const [storageError, setStorageError] = useState<string | null>(null);

  useEffect(() => {
    try {
      let restoredSchools: SchoolListItem[] = [];
      let restoredColleges: CollegeListItem[] = [];
      const storedValue = window.localStorage.getItem(STORAGE_KEY);
      if (storedValue) {
        const parsed: unknown = JSON.parse(storedValue);
        if (!isSchoolList(parsed)) throw new Error("Stored school comparison has an unsupported format.");
        restoredSchools = parsed;
      }
      const storedColleges = window.localStorage.getItem(COLLEGE_STORAGE_KEY);
      if (storedColleges) {
        const parsed: unknown = JSON.parse(storedColleges);
        if (!isCollegeList(parsed)) throw new Error("Stored college comparison has an unsupported format.");
        restoredColleges = parsed;
      }
      const schoolSelection = restoredSchools.slice(0, MAX_COMPARED_INSTITUTIONS);
      const collegeSelection = restoredColleges.slice(
        0,
        Math.max(0, MAX_COMPARED_INSTITUTIONS - schoolSelection.length),
      );
      setComparedSchools(schoolSelection);
      setComparedColleges(collegeSelection);
      setLimitReached(restoredSchools.length + restoredColleges.length > MAX_COMPARED_INSTITUTIONS);
    } catch {
      setStorageError("Institution comparisons could not be restored on this device.");
    } finally {
      setHydrated(true);
    }
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(comparedSchools));
      window.localStorage.setItem(COLLEGE_STORAGE_KEY, JSON.stringify(comparedColleges));
    } catch {
      setStorageError("Institution comparisons could not be saved on this device.");
    }
  }, [comparedSchools, comparedColleges, hydrated]);

  const toggleSchool = useCallback((school: SchoolListItem) => {
    const alreadySelected = comparedSchools.some(
      (item) => item.school_id === school.school_id
    );
    if (alreadySelected) {
      setLimitReached(false);
      setComparedSchools((current) =>
        current.filter((item) => item.school_id !== school.school_id)
      );
    } else if (comparedSchools.length + comparedColleges.length >= MAX_COMPARED_INSTITUTIONS) {
      setLimitReached(true);
    } else {
      setLimitReached(false);
      setComparedSchools((current) => [...current, school]);
      schools.trackEngagement(school.school_id, "COMPARE_ADD").catch((reason: unknown) => {
        console.error("Could not record this school comparison.", reason);
      });
    }
  }, [comparedSchools, comparedColleges]);

  const toggleCollege = useCallback((college: CollegeListItem) => {
    const alreadySelected = comparedColleges.some(
      (item) => item.college_id === college.college_id
    );
    if (alreadySelected) {
      setLimitReached(false);
      setComparedColleges((current) =>
        current.filter((item) => item.college_id !== college.college_id)
      );
    } else if (comparedSchools.length + comparedColleges.length >= MAX_COMPARED_INSTITUTIONS) {
      setLimitReached(true);
    } else {
      setLimitReached(false);
      setComparedColleges((current) => [...current, college]);
    }
  }, [comparedSchools.length, comparedColleges]);

  const assignSchoolToSlot = useCallback((index: number, school: SchoolListItem) => {
    if (
      index < 0 ||
      index >= MAX_COMPARED_INSTITUTIONS ||
      index > comparedSchools.length ||
      comparedSchools.length + comparedColleges.length >= MAX_COMPARED_INSTITUTIONS
    ) {
      return;
    }
    if (
      comparedSchools.some(
        (item, itemIndex) => item.school_id === school.school_id && itemIndex !== index,
      )
    ) {
      return;
    }
    const alreadyCompared = comparedSchools.some(
      (item) => item.school_id === school.school_id,
    );
    setComparedSchools((current) => {
      if (current.some((item, itemIndex) => item.school_id === school.school_id && itemIndex !== index)) {
        return current;
      }
      const next = [...current];
      next[index] = school;
      return next;
    });
    setLimitReached(false);
    if (!alreadyCompared) {
      schools.trackEngagement(school.school_id, "COMPARE_ADD").catch((reason: unknown) => {
        console.error("Could not record this school comparison.", reason);
      });
    }
  }, [comparedSchools, comparedColleges.length]);

  const removeSchool = useCallback((schoolId: string) => {
    setLimitReached(false);
    setComparedSchools((current) =>
      current.filter((school) => school.school_id !== schoolId)
    );
  }, []);

  const removeCollege = useCallback((collegeId: string) => {
    setLimitReached(false);
    setComparedColleges((current) =>
      current.filter((college) => college.college_id !== collegeId)
    );
  }, []);

  const clearSchools = useCallback(() => {
    setLimitReached(false);
    setComparedSchools([]);
  }, []);

  const clearColleges = useCallback(() => {
    setLimitReached(false);
    setComparedColleges([]);
  }, []);

  const clearAllComparisons = useCallback(() => {
    setLimitReached(false);
    setComparedSchools([]);
    setComparedColleges([]);
  }, []);

  const value = useMemo(
    () => ({
      comparedSchools,
      comparedColleges,
      hydrated,
      limitReached,
      storageError,
      toggleSchool,
      toggleCollege,
      assignSchoolToSlot,
      removeSchool,
      removeCollege,
      clearSchools,
      clearColleges,
      clearAllComparisons,
    }),
    [
      comparedSchools,
      comparedColleges,
      hydrated,
      limitReached,
      storageError,
      toggleSchool,
      toggleCollege,
      assignSchoolToSlot,
      removeSchool,
      removeCollege,
      clearSchools,
      clearColleges,
      clearAllComparisons,
    ]
  );

  return (
    <SearchExperienceContext.Provider value={value}>
      {children}
    </SearchExperienceContext.Provider>
  );
}

export function useSearchExperience() {
  const value = useContext(SearchExperienceContext);
  if (!value) {
    throw new Error(
      "useSearchExperience must be used inside SearchExperienceProvider."
    );
  }
  return value;
}
