import { describe, expect, it } from "vitest";
import { placeListingPath, schoolCityDirectoryPath, schoolDirectoryFilteredPath } from "@/lib/school-urls";

describe("school filtered directory URLs", () => {
  it("uses readable path segments and a trailing slash", () => {
    expect(schoolDirectoryFilteredPath({
      state: "Karnataka",
      city: "Bengaluru",
      board: "CBSE",
      sort: "-average_rating",
    })).toBe("/schools/filter/state/karnataka/city/bengaluru/board/cbse/sort/descending-average-rating/");
  });

  it("uses the state/city/schools route for a city listing", () => {
    expect(schoolCityDirectoryPath("Karnataka", "Bengaluru")).toBe(
      "/karnataka/bengaluru/schools/",
    );
    expect(placeListingPath({
      countrySlug: "India",
      stateSlug: "Karnataka",
      citySlug: "Bengaluru",
      category: "residential-school",
    })).toBe("/karnataka/bengaluru/schools/");
    expect(placeListingPath({
      countrySlug: "India",
      stateSlug: "Karnataka",
      citySlug: "Bengaluru",
      category: "day-school",
    })).toBe("/india/karnataka/bengaluru/day/");
  });
});
