import { describe, expect, it } from "vitest";
import { schoolDirectoryFilteredPath } from "@/lib/school-urls";

describe("school filtered directory URLs", () => {
  it("uses readable path segments and a trailing slash", () => {
    expect(schoolDirectoryFilteredPath({
      state: "Karnataka",
      city: "Bengaluru",
      board: "CBSE",
      sort: "-average_rating",
    })).toBe("/schools/filter/state/karnataka/city/bengaluru/board/cbse/sort/descending-average-rating/");
  });
});
