import { describe, expect, it } from "vitest";
import {
  isSchoolProfileSegmentPath,
  schoolSlugFromProfileSegments,
  schoolFirstProfileGeo,
} from "@/lib/school-profile-route";

describe("school profile routes", () => {
  it("recognizes the canonical state/city/school/slug route", () => {
    const segments = ["karnataka", "bengaluru", "school", "green-valley"];

    expect(isSchoolProfileSegmentPath(segments)).toBe(true);
    expect(schoolSlugFromProfileSegments(segments)).toBe("green-valley");
    expect(schoolFirstProfileGeo(segments)).toEqual({
      localitySlug: null,
      citySlug: "bengaluru",
      stateSlug: "karnataka",
      countrySlug: null,
    });
  });

  it("continues to recognize legacy school profile routes", () => {
    expect(schoolSlugFromProfileSegments(["india", "karnataka", "bengaluru", "green-valley"]))
      .toBe("green-valley");
  });
});
