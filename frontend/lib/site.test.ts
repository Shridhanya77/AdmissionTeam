import { describe, expect, it } from "vitest";
import { publicBrandText } from "@/lib/site";

describe("publicBrandText", () => {
  it("relabels legacy platform names in imported public copy", () => {
    expect(publicBrandText("Explore this school on BoardingEdu."))
      .toBe("Explore this school on AdmissionTeam.");
  });
});
