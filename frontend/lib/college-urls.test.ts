import { describe, expect, it } from "vitest";
import {
  collegeDirectoryPath,
  collegeCityPath,
  collegeProfilePath,
  legacyCollegeDirectoryRedirect,
} from "@/lib/college-urls";

describe("college directory URLs", () => {
  it("uses readable category and filter path segments", () => {
    expect(collegeDirectoryPath("ENGINEERING")).toBe("/colleges/engineering/");
    expect(collegeDirectoryPath("MANAGEMENT")).toBe("/colleges/management/");
    expect(collegeDirectoryPath()).toBe("/colleges/");
    expect(collegeDirectoryPath("ENGINEERING", { state: "Karnataka", city: "Bengaluru" }))
      .toBe("/colleges/engineering/filter/state/karnataka/city/bengaluru/");
  });

  it("converts legacy category query filters into path segments", () => {
    expect(legacyCollegeDirectoryRedirect("ENGINEERING", { city: "pune", course: "BTECH" }))
      .toBe("/colleges/engineering/filter/city/pune/course/btech/");
  });

  it("uses one canonical profile path for every college category", () => {
    expect(collegeProfilePath("sample-college")).toBe("/colleges/sample-college/");
    expect(collegeProfilePath({
      slug: "sample-college",
      state_slug: "Karnataka",
      city_slug: "Bengaluru",
    })).toBe("/karnataka/bengaluru/college/sample-college/");
    expect(collegeCityPath("Karnataka", "Bengaluru")).toBe("/karnataka/bengaluru/colleges/");
  });
});
