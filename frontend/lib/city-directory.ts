import { toSeoSlug } from "@/lib/seo-slugs";
import type { CityListItem } from "@/lib/api";

export type CityDirectoryCard = {
  key: string;
  cityName: string;
  stateName: string;
  schoolCity: CityListItem;
  collegeCity: CityListItem;
  boardingSchools: number;
  colleges: number;
};

const CITY_ALIASES: Record<string, string> = {
  bangalore: "bengaluru",
};

function canonicalCitySlug(city: CityListItem) {
  const slug = toSeoSlug(city.slug || city.city_name);
  return CITY_ALIASES[slug] || slug;
}

function canonicalNameSlug(value: string) {
  const slug = toSeoSlug(value);
  return CITY_ALIASES[slug] || slug;
}

function boardingSchoolCount(city: CityListItem) {
  return city.boarding_schools_count ?? city.schools_count ?? 0;
}

function collegeCount(city: CityListItem) {
  return city.colleges_count
    ?? (city.engineering_colleges_count ?? 0) + (city.management_colleges_count ?? 0);
}

function rowCount(city: CityListItem) {
  return boardingSchoolCount(city) + collegeCount(city);
}

export function mergeCityDirectoryRows(rows: CityListItem[]): CityDirectoryCard[] {
  const activeRows = rows.filter((city) => city.status);
  const usableRows = activeRows.filter((city) => {
    const citySlug = canonicalCitySlug(city);
    const stateSlug = canonicalNameSlug(city.state_slug || city.state_name);
    const isMisassignedIndiaCity = city.country_code.toUpperCase() === "IN"
      && stateSlug === citySlug
      && activeRows.some((other) =>
        other.city_id !== city.city_id
        && other.country_code.toUpperCase() === "IN"
        && canonicalCitySlug(other) === citySlug
        && canonicalNameSlug(other.state_slug || other.state_name) !== citySlug,
      );
    return !isMisassignedIndiaCity;
  });

  const groups = new Map<string, CityListItem[]>();
  for (const city of usableRows) {
    const key = [
      city.country_code.toUpperCase(),
      toSeoSlug(city.state_slug || city.state_code || city.state_name),
      canonicalCitySlug(city),
    ].join(":");
    const group = groups.get(key) ?? [];
    group.push(city);
    groups.set(key, group);
  }

  return [...groups.entries()]
    .map(([key, group]) => {
      const schoolCity = group.reduce((best, city) =>
        boardingSchoolCount(city) > boardingSchoolCount(best) ? city : best,
      );
      const collegeCity = group.reduce((best, city) =>
        collegeCount(city) > collegeCount(best) ? city : best,
      );
      const city = group.reduce((best, item) => rowCount(item) > rowCount(best) ? item : best);
      const aliasSlug = canonicalCitySlug(city);
      const cityName = aliasSlug === "bengaluru" ? "Bengaluru" : city.city_name;
      return {
        key,
        cityName,
        stateName: city.state_name,
        schoolCity,
        collegeCity,
        boardingSchools: group.reduce((total, item) => total + boardingSchoolCount(item), 0),
        colleges: group.reduce((total, item) => total + collegeCount(item), 0),
      };
    })
    .filter((city) => city.boardingSchools + city.colleges > 0)
    .sort((left, right) =>
      right.boardingSchools + right.colleges - left.boardingSchools - left.colleges
      || left.cityName.localeCompare(right.cityName),
    );
}
