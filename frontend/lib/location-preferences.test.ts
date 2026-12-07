import { describe, expect, it } from "vitest";
import {
  normalizeLocationPreferences,
  type LastSelectedLocation,
} from "./location-preferences";

const countryId = "00000000-0000-0000-0000-000000000001";
const stateId = "00000000-0000-0000-0000-000000000002";
const cityId = "00000000-0000-0000-0000-000000000003";
const lastSelected: LastSelectedLocation = {
  country_id: countryId,
  state_id: stateId,
  state_name: "Tamil Nadu",
  state_slug: "tamil-nadu",
  city_id: null,
  city_name: null,
  city_slug: null,
  category: "BOARDING_SCHOOL",
  updated_at: "2026-01-15T10:00:00.000Z",
};

describe("location preferences", () => {
  it("migrates version 2 preferences without losing saved states", () => {
    expect(normalizeLocationPreferences({
      version: 2,
      countries: [{ country_id: countryId, state_ids: [stateId] }],
      updated_at: "2026-01-15T10:00:00.000Z",
    })).toEqual({
      version: 3,
      countries: [{ country_id: countryId, state_ids: [stateId] }],
      last_selected: null,
      updated_at: "2026-01-15T10:00:00.000Z",
    });
  });

  it("accepts a selected state without a city", () => {
    expect(normalizeLocationPreferences({
      version: 3,
      countries: [],
      last_selected: lastSelected,
      updated_at: "2026-01-15T10:00:00.000Z",
    })?.last_selected).toEqual(lastSelected);
  });

  it("rejects incomplete city selections", () => {
    expect(normalizeLocationPreferences({
      version: 3,
      countries: [],
      last_selected: {
        ...lastSelected,
        city_id: cityId,
        city_name: "Chennai",
        city_slug: null,
      },
      updated_at: "2026-01-15T10:00:00.000Z",
    })).toBeNull();
  });
});
