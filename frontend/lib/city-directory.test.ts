import { describe, expect, it } from "vitest";
import { mergeCityDirectoryRows } from "@/lib/city-directory";
import type { CityListItem } from "@/lib/api";

function city(overrides: Partial<CityListItem>): CityListItem {
  return {
    city_id: "city-id",
    state_id: "state-id",
    state_code: "KA",
    state_name: "Karnataka",
    country_id: "country-id",
    country_code: "IN",
    country_name: "India",
    city_code: "BLR",
    city_name: "Bengaluru",
    schools_count: 0,
    boarding_schools_count: 0,
    colleges_count: 0,
    engineering_colleges_count: 0,
    management_colleges_count: 0,
    slug: "bengaluru",
    status: true,
    created_at: "",
    updated_at: "",
    ...overrides,
  };
}

describe("mergeCityDirectoryRows", () => {
  it("merges Bangalore and Bengaluru counts into one Bengaluru card", () => {
    const result = mergeCityDirectoryRows([
      city({ city_id: "schools", city_name: "Bangalore", slug: "bangalore", boarding_schools_count: 72 }),
      city({ city_id: "colleges", colleges_count: 95 }),
    ]);

    expect(result).toHaveLength(1);
    expect(result[0]).toMatchObject({
      cityName: "Bengaluru",
      boardingSchools: 72,
      colleges: 95,
      schoolCity: { city_id: "schools" },
      collegeCity: { city_id: "colleges" },
    });
  });

  it("drops a malformed same-city state record when a valid state record exists", () => {
    const result = mergeCityDirectoryRows([
      city({
        city_id: "bad-state",
        state_name: "Bangalore",
        state_slug: "bangalore",
        city_name: "Bangalore",
        slug: "bangalore",
        boarding_schools_count: 1,
      }),
      city({ city_id: "valid", city_name: "Bengaluru", slug: "bengaluru", boarding_schools_count: 72 }),
    ]);

    expect(result).toHaveLength(1);
    expect(result[0]?.boardingSchools).toBe(72);
  });
});
