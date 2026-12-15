import { describe, expect, it } from "vitest";
import {
  isSchoolProfileSegmentPath,
  schoolSlugFromProfileSegments,
  schoolFirstProfileGeo,
} from "@/lib/school-profile-route";

describe("school profile routes", () => {
  it("recognizes the canonical country/state/city/school/slug route", () => {
    const segments = ["india", "karnataka", "bengaluru", "school", "green-valley"];

    expect(isSchoolProfileSegmentPath(segments)).toBe(true);
    expect(schoolSlugFromProfileSegments(segments)).toBe("green-valley");
    expect(schoolFirstProfileGeo(segments)).toEqual({
      localitySlug: null,
      citySlug: "bengaluru",
      stateSlug: "karnataka",
      countrySlug: "india",
    });
  });

  it("recognizes non-India country-prefixed school profiles", () => {
    const segments = ["canada", "ontario", "toronto", "school", "green-valley"];

    expect(schoolSlugFromProfileSegments(segments)).toBe("green-valley");
    expect(schoolFirstProfileGeo(segments)).toEqual({
      localitySlug: null,
      citySlug: "toronto",
      stateSlug: "ontario",
      countrySlug: "canada",
    });
  });

  it("continues to recognize legacy school profile routes", () => {
    expect(schoolSlugFromProfileSegments(["india", "karnataka", "bengaluru", "green-valley"]))
      .toBe("green-valley");
  });

  it("recognizes the previous state/city/school route for canonical redirects", () => {
    const segments = ["karnataka", "bengaluru", "school", "green-valley"];

    expect(schoolSlugFromProfileSegments(segments)).toBe("green-valley");
    expect(schoolFirstProfileGeo(segments)).toEqual({
      localitySlug: null,
      citySlug: "bengaluru",
      stateSlug: "karnataka",
      countrySlug: null,
    });
  });
});
