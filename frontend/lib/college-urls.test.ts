import { describe, expect, it } from "vitest";
import {
  collegeDirectoryPath,
  collegeCityPath,
  collegeProfilePath,
  collegeSectionPath,
  legacyCollegeDirectoryRedirect,
} from "@/lib/college-urls";

describe("college directory URLs", () => {
  it("uses state and city slugs before the college category", () => {
    expect(collegeDirectoryPath("ENGINEERING")).toBe("/colleges/engineering/");
    expect(collegeDirectoryPath("MANAGEMENT")).toBe("/colleges/management/");
    expect(collegeDirectoryPath()).toBe("/colleges/");
    expect(collegeDirectoryPath("ENGINEERING", { state: "Karnataka" }))
      .toBe("/india/karnataka/colleges/engineering/");
    expect(collegeDirectoryPath("ENGINEERING", { state: "Karnataka", city: "Bengaluru" }))
      .toBe("/india/karnataka/bengaluru/colleges/engineering/");
    expect(collegeDirectoryPath("ENGINEERING", {
      country: "India",
      state: "Karnataka",
      city: "Bengaluru",
      course: "BTECH",
    })).toBe("/india/karnataka/bengaluru/colleges/engineering/filter/course/btech/");
    expect(collegeDirectoryPath("MANAGEMENT", {
      country: "Canada",
      state: "Ontario",
      city: "Toronto",
    })).toBe("/canada/ontario/toronto/colleges/management/");
  });

  it("converts legacy category query filters into path segments", () => {
    expect(legacyCollegeDirectoryRedirect("ENGINEERING", { city: "pune", course: "BTECH" }))
      .toBe("/colleges/engineering/filter/city/pune/course/btech/");
  });

  it("uses one canonical profile path for every college category", () => {
    expect(collegeProfilePath("sample-college")).toBe("/colleges/sample-college/");
    expect(collegeProfilePath({
      slug: "sample-college",
      country_slug: "India",
      state_slug: "Karnataka",
      city_slug: "Bengaluru",
    })).toBe("/india/karnataka/bengaluru/college/sample-college/");
    expect(collegeCityPath("Karnataka", "Bengaluru")).toBe("/india/karnataka/bengaluru/colleges/");
    expect(collegeCityPath("Ontario", "Toronto", "Canada")).toBe("/canada/ontario/toronto/colleges/");
  });

  it("uses trailing path segments for profile sections without query or fragment", () => {
    const profile = "/india/karnataka/bengaluru/college/sample-college/";
    expect(collegeSectionPath(profile, "fees")).toBe(`${profile}fees/`);
    expect(collegeSectionPath(profile, "overview")).toBe(`${profile}overview/`);
  });
});
