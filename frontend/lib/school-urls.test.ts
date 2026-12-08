import { describe, expect, it } from "vitest";
import {
  placeListingPath,
  schoolCityDirectoryPath,
  schoolDirectoryFilteredPath,
  schoolStateDirectoryPath,
} from "@/lib/school-urls";

describe("school filtered directory URLs", () => {
  it("uses readable path segments and a trailing slash", () => {
    expect(schoolDirectoryFilteredPath({
      state: "Karnataka",
      city: "Bengaluru",
      board: "CBSE",
      sort: "-average_rating",
    })).toBe("/schools/filter/state/karnataka/city/bengaluru/board/cbse/sort/descending-average-rating/");
  });

  it("includes the country before the state for a school city listing", () => {
    expect(schoolCityDirectoryPath("Karnataka", "Bengaluru")).toBe(
      "/india/karnataka/bengaluru/schools/",
    );
  });

  it("builds a country/state schools listing path", () => {
    expect(schoolStateDirectoryPath("Tamil Nadu")).toBe("/india/tamil-nadu/schools/");
  });

  it("uses the school directory path for residential city listings", () => {
    expect(placeListingPath({
      countrySlug: "India",
      stateSlug: "Karnataka",
      citySlug: "Bengaluru",
      category: "residential-school",
    })).toBe("/india/karnataka/bengaluru/schools/");
    expect(placeListingPath({
      countrySlug: "India",
      stateSlug: "Karnataka",
      citySlug: "Bengaluru",
      category: "day-school",
    })).toBe("/india/karnataka/bengaluru/day/");
  });
});
