"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { colleges, fetchAllPages, geography, schools } from "@/lib/api";
import type {
  BoardListItem,
  CityListItem,
  CollegeDirectoryCourse,
  StateListItem,
} from "@/lib/api";
import { isSchoolProfileSegmentPath } from "@/lib/school-profile-route";
import SiteFooterSeo from "./SiteFooterSeo";

export default function PublicSiteFooter() {
  const pathname = usePathname() ?? "/";
  const schoolSegments = pathname.split("/").filter(Boolean);
  const schoolPathWithoutEnquiry =
    schoolSegments.at(-1)?.toLowerCase() === "enquiry"
      ? schoolSegments.slice(0, -1)
      : schoolSegments;
  const lastSchoolSegment = schoolPathWithoutEnquiry.at(-1)?.toLowerCase().replace(/_/g, "-");
  const isSchoolListingCategory = [
    "boarding-school",
    "boarding-schools",
    "day-school",
    "day-schools",
    "day-boarding-school",
    "day-boarding-schools",
    "residential-school",
    "residential-schools",
  ].includes(lastSchoolSegment ?? "");
  const isLegacyTypedSchoolProfile =
    schoolPathWithoutEnquiry.length === 6 &&
    isSchoolProfileSegmentPath(schoolPathWithoutEnquiry);
  const isSchoolDetailPage =
    isSchoolProfileSegmentPath(schoolPathWithoutEnquiry) &&
    (!isSchoolListingCategory || isLegacyTypedSchoolProfile);
  const showCallbackDock = !isSchoolDetailPage;
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [boards, setBoards] = useState<BoardListItem[]>([]);
  const [states, setStates] = useState<StateListItem[]>([]);
  const [engineeringCourses, setEngineeringCourses] = useState<CollegeDirectoryCourse[]>([]);
  const [managementCourses, setManagementCourses] = useState<CollegeDirectoryCourse[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setError(null);
    Promise.allSettled([
      geography.cities().then((page) => fetchAllPages(page, 1000)),
      schools.boards().then((page) => fetchAllPages(page)),
      geography.states().then((page) => fetchAllPages(page)),
      colleges.directoryFacets("ENGINEERING").then((facets) => facets.courses),
      colleges.directoryFacets("MANAGEMENT").then((facets) => facets.courses),
    ]).then(([
      cityResult,
      boardResult,
      stateResult,
      engineeringCoursesResult,
      managementCoursesResult,
    ]) => {
      if (cancelled) return;

      if (cityResult.status === "fulfilled") {
        setCities(
          cityResult.value
            .filter((city) => city.status && (
              (city.boarding_schools_count ?? 0)
              + (city.engineering_colleges_count ?? 0)
              + (city.management_colleges_count ?? 0)
            ) > 0)
            .sort(
              (left, right) => (
                (right.boarding_schools_count ?? 0)
                + (right.engineering_colleges_count ?? 0)
                + (right.management_colleges_count ?? 0)
              ) - (
                (left.boarding_schools_count ?? 0)
                + (left.engineering_colleges_count ?? 0)
                + (left.management_colleges_count ?? 0)
              ) ||
                left.city_name.localeCompare(right.city_name),
            ),
        );
      }

      if (boardResult.status === "fulfilled") {
        const activeBoards = boardResult.value.filter((board) => board.status);
        setBoards(activeBoards);
      }

      if (stateResult.status === "fulfilled") {
        setStates(stateResult.value.filter((state) => state.status));
      }

      if (engineeringCoursesResult.status === "fulfilled") {
        setEngineeringCourses(engineeringCoursesResult.value);
      }

      if (managementCoursesResult.status === "fulfilled") {
        setManagementCourses(managementCoursesResult.value);
      }

      const rejected = [
        cityResult,
        boardResult,
        stateResult,
        engineeringCoursesResult,
        managementCoursesResult,
      ].filter(
        (result): result is PromiseRejectedResult => result.status === "rejected",
      );

      if (rejected.length > 0) {
        rejected.forEach((result) => {
          console.error("Footer directory data could not be loaded.", result.reason);
        });
        setError("Some directory links are temporarily unavailable.");
      }
    });

    return () => {
      cancelled = true;
    };
  }, []);

  if (
    pathname.startsWith("/dashboard") ||
    pathname.startsWith("/admin") ||
    pathname.startsWith("/parent-dashboard") ||
    pathname.startsWith("/school-dashboard")
  ) {
    return null;
  }

  return (
    <SiteFooterSeo
      cities={cities}
      states={states}
      boards={boards}
      engineeringCourses={engineeringCourses}
      managementCourses={managementCourses}
      dataError={error}
      showCallbackDock={showCallbackDock}
    />
  );
}
