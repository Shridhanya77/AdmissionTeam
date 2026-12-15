import type { MetadataRoute } from "next";
import { blogs, colleges, fetchAllPages, geography, schools } from "@/lib/api";
import { collegeCityPath, collegeDirectoryPath, collegeProfilePath } from "@/lib/college-urls";
import { guideList } from "@/lib/guides";
import { boardListingPath, placeListingPath, schoolDirectoryPath, schoolListPath } from "@/lib/school-urls";
import { toSeoSlug, withTrailingSlash } from "@/lib/seo-slugs";
import { SITE_URL } from "@/lib/site";
import { getPublicCmsConfig, type CmsSeoSettings } from "@/lib/cms";

export const MAX_URLS_PER_SITEMAP = 50_000;

function loc(path: string): string {
  return `${SITE_URL}${withTrailingSlash(path)}`;
}

function lastModified(value?: string | null): Date | undefined {
  if (!value) return undefined;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

export function configuredSeoSitemapEntries(
  settings: CmsSeoSettings[],
): MetadataRoute.Sitemap {
  const siteOrigin = new URL(SITE_URL).origin;
  return settings.flatMap((setting) => {
    if (setting.sitemap_include === false || setting.robots?.toLowerCase().includes("noindex")) {
      return [];
    }
    const configuredUrl = setting.canonical_url?.trim() || setting.key.trim();
    if (!configuredUrl) return [];
    try {
      const url = new URL(configuredUrl, SITE_URL);
      if (url.origin !== siteOrigin || url.search || url.hash) return [];
      return [{
        url: loc(url.pathname),
        lastModified: lastModified(setting.updated_at),
        changeFrequency: "weekly",
        priority: 0.6,
      }];
    } catch (error) {
      console.error("Could not parse a configured SEO sitemap URL.", error);
      return [];
    }
  });
}

export async function getSitemapEntries(): Promise<MetadataRoute.Sitemap> {
  const entries: MetadataRoute.Sitemap = [
    { url: loc("/"), changeFrequency: "daily", priority: 1 },
    { url: loc("/schools"), changeFrequency: "daily", priority: 0.9 },
    { url: loc("/colleges"), changeFrequency: "weekly", priority: 0.85 },
    { url: loc(collegeDirectoryPath("ENGINEERING")), changeFrequency: "daily", priority: 0.85 },
    { url: loc(collegeDirectoryPath("MANAGEMENT")), changeFrequency: "daily", priority: 0.85 },
    { url: loc("/states"), changeFrequency: "weekly", priority: 0.7 },
    { url: loc("/cities"), changeFrequency: "weekly", priority: 0.7 },
    { url: loc(schoolDirectoryPath("day-school")), changeFrequency: "daily", priority: 0.85 },
    { url: loc(schoolDirectoryPath("residential-school")), changeFrequency: "daily", priority: 0.85 },
    { url: loc("/compare"), changeFrequency: "weekly", priority: 0.4 },
    { url: loc("/privacy"), changeFrequency: "yearly", priority: 0.2 },
    { url: loc("/terms"), changeFrequency: "yearly", priority: 0.2 },
    { url: loc("/cookies"), changeFrequency: "yearly", priority: 0.2 },
    { url: loc("/grievance"), changeFrequency: "yearly", priority: 0.2 },
    { url: loc("/guides"), changeFrequency: "weekly", priority: 0.6 },
    { url: loc("/blogs"), changeFrequency: "daily", priority: 0.7 },
  ];

  try {
    const cmsConfig = await getPublicCmsConfig(60);
    entries.push(...configuredSeoSitemapEntries(cmsConfig.seo ?? []));
  } catch (error) {
    console.error("Could not load SEO landing URLs for the sitemap.", error);
  }

  for (const guide of guideList()) {
    entries.push({
      url: loc(`/guides/${guide.slug}`),
      lastModified: lastModified(guide.updated),
      changeFrequency: "monthly",
      priority: 0.5,
    });
  }

  try {
    const [countryPage, cityPage, boardPage, schoolPage] = await Promise.all([
      geography.countries(),
      geography.cities(),
      schools.boards(),
      schools.list({ status: true, ordering: "school_name", page_size: 100 }),
    ]);
    const [countries, cities, boards, schoolRows] = await Promise.all([
      fetchAllPages(countryPage),
      fetchAllPages(cityPage),
      fetchAllPages(boardPage),
      fetchAllPages(schoolPage, 10_000),
    ]);

    for (const country of countries.filter((item) => item.status)) {
      entries.push({
        url: loc(`/home/${toSeoSlug(country.slug)}`),
        lastModified: lastModified(country.updated_at),
        changeFrequency: "weekly",
        priority: 0.7,
      });
    }

    const populatedCities = cities.filter((item) => item.status && (item.schools_count ?? 0) > 0);
    for (const city of populatedCities) {
      const country = toSeoSlug(city.country_slug ?? city.country_name);
      const state = toSeoSlug(city.state_slug ?? city.state_name);
      const citySlug = toSeoSlug(city.slug);
      entries.push({
        url: loc(placeListingPath({
          countrySlug: country,
          stateSlug: state,
          citySlug,
        })),
        lastModified: lastModified(city.updated_at),
        changeFrequency: "weekly",
        priority: 0.7,
      });
    }

    for (const city of cities.filter((item) => item.status && (item.colleges_count ?? 0) > 0)) {
      const country = toSeoSlug(city.country_slug ?? city.country_name);
      const state = toSeoSlug(city.state_slug ?? city.state_name);
      const citySlug = toSeoSlug(city.slug);
      entries.push({
        url: loc(collegeCityPath(state, citySlug, country)),
        lastModified: lastModified(city.updated_at),
        changeFrequency: "weekly",
        priority: 0.7,
      });
      if ((city.engineering_colleges_count ?? 0) > 0) {
        entries.push({
          url: loc(collegeDirectoryPath("ENGINEERING", { country, state, city: citySlug })),
          lastModified: lastModified(city.updated_at),
          changeFrequency: "weekly",
          priority: 0.65,
        });
      }
      if ((city.management_colleges_count ?? 0) > 0) {
        entries.push({
          url: loc(collegeDirectoryPath("MANAGEMENT", { country, state, city: citySlug })),
          lastModified: lastModified(city.updated_at),
          changeFrequency: "weekly",
          priority: 0.65,
        });
      }
    }

    const states = new Map<string, { country: string; state: string }>();
    for (const city of populatedCities) {
      const country = toSeoSlug(city.country_slug ?? city.country_name);
      const state = toSeoSlug(city.state_slug ?? city.state_name);
      states.set(`${country}/${state}`, { country, state });
    }
    for (const { country, state } of states.values()) {
      entries.push({
        url: loc(`/${country}/${state}`),
        changeFrequency: "weekly",
        priority: 0.7,
      });
      entries.push({
        url: loc(placeListingPath({
          countrySlug: country,
          stateSlug: state,
          category: "residential-school",
        })),
        changeFrequency: "weekly",
        priority: 0.65,
      });
    }

    for (const board of boards.filter((item) => item.status)) {
      entries.push({
        url: loc(boardListingPath(board.slug)),
        lastModified: lastModified(board.updated_at),
        changeFrequency: "weekly",
        priority: 0.6,
      });
    }

    for (const school of schoolRows.filter((item) => item.status && item.slug)) {
      entries.push({
        url: loc(schoolListPath(school)),
        lastModified: lastModified(school.updated_at),
        changeFrequency: "weekly",
        priority: school.is_featured ? 0.8 : 0.55,
      });
    }
  } catch (error) {
    console.error("Could not load dynamic sitemap entries from the school API.", error);
  }

  try {
    const [engineeringPage, managementPage] = await Promise.all([
      colleges.list({ category: "ENGINEERING", page: 1, page_size: 100 }),
      colleges.list({ category: "MANAGEMENT", page: 1, page_size: 100 }),
    ]);
    const [engineeringRows, managementRows] = await Promise.all([
      fetchAllPages(engineeringPage, 10_000),
      fetchAllPages(managementPage, 10_000),
    ]);
    const collegeRows = [...engineeringRows, ...managementRows];
    for (const college of collegeRows) {
      if (!college.slug) continue;
      entries.push({
        url: loc(collegeProfilePath(college)),
        lastModified: lastModified((college as { updated_at?: string }).updated_at),
        changeFrequency: "weekly",
        priority: 0.55,
      });
    }
  } catch (error) {
    console.error("Could not load college profile URLs for the sitemap.", error);
  }

  try {
    const [categoryPage, postPage] = await Promise.all([
      blogs.categories(),
      blogs.list(1, 100),
    ]);
    const [categories, posts] = await Promise.all([
      fetchAllPages(categoryPage),
      fetchAllPages(postPage),
    ]);
    for (const category of categories) {
      entries.push({
        url: loc(`/blogs/category/${category.slug}`),
        changeFrequency: "weekly",
        priority: 0.45,
      });
    }
    for (const post of posts) {
      entries.push({
        url: loc(`/blogs/${post.slug}`),
        lastModified: lastModified(post.updated_at),
        changeFrequency: "monthly",
        priority: post.featured ? 0.6 : 0.5,
      });
    }
  } catch (error) {
    console.error("Could not load blog entries for the sitemap.", error);
  }

  const uniqueEntries = new Map<string, MetadataRoute.Sitemap[number]>();
  for (const entry of entries) {
    uniqueEntries.set(entry.url, entry);
  }
  return [...uniqueEntries.values()];
}

export async function getSitemapPageCount(): Promise<number> {
  const entryCount = (await getSitemapEntries()).length;
  return Math.max(1, Math.ceil(entryCount / MAX_URLS_PER_SITEMAP));
}

export function sitemapPage(
  entries: MetadataRoute.Sitemap,
  pageId: number,
): MetadataRoute.Sitemap {
  const start = pageId * MAX_URLS_PER_SITEMAP;
  return entries.slice(start, start + MAX_URLS_PER_SITEMAP);
}
