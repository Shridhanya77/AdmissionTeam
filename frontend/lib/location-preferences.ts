import type { SchoolTypeListItem } from "@/lib/api";
import { schoolTypeCategory } from "@/lib/seo-slugs";

export type SavedCountryPreference = {
  country_id: string;
  state_ids: string[];
};

export type LocationCategory =
  | "BOARDING_SCHOOL"
  | "ENGINEERING_COLLEGE"
  | "MANAGEMENT_COLLEGE";

export type LastSelectedLocation = {
  country_id: string;
  state_id: string;
  state_name: string;
  state_slug: string;
  city_id: string | null;
  city_name: string | null;
  city_slug: string | null;
  category: LocationCategory;
  updated_at: string;
};

export type LocationPreferences = {
  version: 3;
  countries: SavedCountryPreference[];
  last_selected: LastSelectedLocation | null;
  updated_at: string;
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isBoardingOnlySelection(
  typeIds: string[],
  schoolTypes: SchoolTypeListItem[],
): boolean {
  return (
    typeIds.length > 0 &&
    typeIds.every((id) => {
      const type = schoolTypes.find((item) => item.school_type_id === id);
      if (!type) return false;
      const category = schoolTypeCategory(type.type_code, type.slug, type.type_name);
      return category === "day-boarding-school" || category === "boarding-school";
    })
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function normalizeId(value: unknown): string | null {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) return null;
  return value.toLowerCase();
}

function normalizeCountries(value: unknown): SavedCountryPreference[] | null {
  if (!Array.isArray(value) || value.length > 50) return null;
  const countries: SavedCountryPreference[] = [];
  const seenCountries = new Set<string>();

  for (const entry of value) {
    if (!isRecord(entry) || !Array.isArray(entry.state_ids)) return null;
    const countryId = normalizeId(entry.country_id);
    if (!countryId || seenCountries.has(countryId) || entry.state_ids.length > 500) {
      return null;
    }
    seenCountries.add(countryId);

    const stateIds: string[] = [];
    for (const rawStateId of entry.state_ids) {
      const stateId = normalizeId(rawStateId);
      if (!stateId) return null;
      if (!stateIds.includes(stateId)) stateIds.push(stateId);
    }
    countries.push({ country_id: countryId, state_ids: stateIds });
  }
  return countries;
}

function normalizeLegacyPreferences(value: Record<string, unknown>): LocationPreferences | null {
  if (!Array.isArray(value.active_school_type_ids) || !isRecord(value.preferences)) {
    return null;
  }

  const grouped = new Map<string, Set<string>>();
  for (const rawLocation of Object.values(value.preferences)) {
    if (!isRecord(rawLocation)) return null;
    const countryId = normalizeId(rawLocation.country_id);
    const stateId =
      rawLocation.state_id === null ? null : normalizeId(rawLocation.state_id);
    if (!countryId || (rawLocation.state_id !== null && !stateId)) return null;
    const states = grouped.get(countryId) ?? new Set<string>();
    if (stateId) states.add(stateId);
    grouped.set(countryId, states);
  }
  if (grouped.size > 50) return null;

  return {
    version: 3,
    countries: [...grouped].map(([country_id, states]) => ({
      country_id,
      state_ids: [...states],
    })),
    last_selected: null,
    updated_at: new Date().toISOString(),
  };
}

function boundedString(value: unknown, maximum: number): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return normalized && normalized.length <= maximum ? normalized : null;
}

function normalizedTimestamp(value: unknown): string | null {
  return typeof value === "string" && Number.isFinite(Date.parse(value))
    ? value
    : null;
}

function normalizeLastSelected(value: unknown): LastSelectedLocation | null | undefined {
  if (value === null) return null;
  if (!isRecord(value)) return undefined;

  const countryId = normalizeId(value.country_id);
  const stateId = normalizeId(value.state_id);
  const stateName = boundedString(value.state_name, 100);
  const stateSlug = boundedString(value.state_slug, 100);
  const cityId = value.city_id === null ? null : normalizeId(value.city_id);
  const cityName = value.city_name === null ? null : boundedString(value.city_name, 150);
  const citySlug = value.city_slug === null ? null : boundedString(value.city_slug, 160);
  const timestamp = normalizedTimestamp(value.updated_at);
  const category = value.category;

  if (
    !countryId ||
    !stateId ||
    !stateName ||
    !stateSlug ||
    (value.city_id !== null && (!cityId || !cityName || !citySlug)) ||
    (value.city_name !== null && !cityName) ||
    (value.city_slug !== null && !citySlug) ||
    !timestamp ||
    (category !== "BOARDING_SCHOOL" &&
      category !== "ENGINEERING_COLLEGE" &&
      category !== "MANAGEMENT_COLLEGE")
  ) {
    return undefined;
  }

  return {
    country_id: countryId,
    state_id: stateId,
    state_name: stateName,
    state_slug: stateSlug,
    city_id: cityId,
    city_name: cityName,
    city_slug: citySlug,
    category,
    updated_at: timestamp,
  };
}

export function normalizeLocationPreferences(
  value: unknown,
): LocationPreferences | null {
  if (!isRecord(value)) return null;
  if (value.version === 1) return normalizeLegacyPreferences(value);
  if (value.version !== 2 && value.version !== 3) return null;

  const countries = normalizeCountries(value.countries);
  if (!countries) return null;
  const lastSelected =
    value.version === 2 ? null : normalizeLastSelected(value.last_selected);
  if (lastSelected === undefined) return null;

  return {
    version: 3,
    countries,
    last_selected: lastSelected,
    updated_at: normalizedTimestamp(value.updated_at) ?? new Date().toISOString(),
  };
}

export function createLocationPreferences(
  countries: SavedCountryPreference[],
  lastSelected: LastSelectedLocation | null = null,
): LocationPreferences {
  return {
    version: 3,
    countries: countries.map(({ country_id, state_ids }) => ({
      country_id,
      state_ids: [...new Set(state_ids)],
    })),
    last_selected: lastSelected,
    updated_at: new Date().toISOString(),
  };
}
