import { describe, expect, it } from "vitest";
import { configuredSeoSitemapEntries } from "@/lib/sitemap-data";
import type { CmsSeoSettings } from "@/lib/cms";
import { SITE_URL } from "@/lib/site";

describe("configuredSeoSitemapEntries", () => {
  it("adds configured SEO paths and same-site canonicals", () => {
    const entries = configuredSeoSitemapEntries([
      { key: "/best-day-schools", sitemap_include: true },
      {
        key: "/old-school-list",
        canonical_url: `${SITE_URL}/schools/day-schools/`,
        sitemap_include: true,
      },
    ]);

    expect(entries.map((entry) => entry.url)).toEqual([
      `${SITE_URL}/best-day-schools/`,
      `${SITE_URL}/schools/day-schools/`,
    ]);
  });

  it("excludes noindex, opt-out, and off-site canonical URLs", () => {
    const settings: CmsSeoSettings[] = [
      { key: "/not-indexed", robots: "noindex,follow" },
      { key: "/excluded", sitemap_include: false },
      {
        key: "/external-canonical",
        canonical_url: "https://example.com/other/",
      },
    ];

    expect(configuredSeoSitemapEntries(settings)).toEqual([]);
  });
});
