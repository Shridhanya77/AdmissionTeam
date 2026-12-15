import { describe, expect, it } from "vitest";
import { shortlistItemHref, type ShortlistItem } from "@/lib/parent-dashboard-utils";

describe("parent dashboard institution URLs", () => {
  it("uses the college state and city in shortlisted college profile URLs", () => {
    const item = {
      shortlist_id: "shortlist-1",
      note: "",
      created_at: "",
      institution_type: "college",
      college_id: "college-1",
      college_name: "Example College",
      slug: "example-college",
      verification_status: "VERIFIED",
      city_name: "Bengaluru",
      state_name: "Karnataka",
      country_slug: "india",
      state_slug: "Karnataka",
      city_slug: "Bengaluru",
      location_slug: null,
    } satisfies ShortlistItem;

    expect(shortlistItemHref(item)).toBe(
      "/india/karnataka/bengaluru/college/example-college/",
    );
  });
});
