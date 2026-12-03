import { describe, expect, it } from "vitest";
import type { CollegeDetail } from "@/lib/api";
import {
  dedupeCollegePhotos,
  dedupeCollegePrograms,
  normalizeEntranceExams,
} from "./college-profile-data";

type Program = CollegeDetail["programs"][number];

function program(overrides: Partial<Program> = {}): Program {
  return {
    program_id: "one",
    degree_type: "PGDM",
    degree_type_display: "PGDM",
    program_name: "PGDM",
    specialization: "",
    specializations: [],
    degree_level: "PG",
    degree_level_display: "Postgraduate",
    duration_years: 2,
    seats_available: null,
    annual_tuition_fee: null,
    total_course_fee: null,
    fee_source_text: "",
    fee_source_url: "",
    source_url: "",
    eligibility_source_url: "",
    entrance_exams_source_url: "",
    eligibility_criteria: "",
    entrance_exams: [],
    cutoffs: [],
    ...overrides,
  };
}

describe("college profile data normalization", () => {
  it("splits and de-duplicates repeated entrance exams without changing their labels", () => {
    expect(normalizeEntranceExams(["CAT, MAT, XAT", "MAT", "CMAT/CAT"])).toEqual([
      "CAT",
      "MAT",
      "XAT",
      "CMAT",
    ]);
  });

  it("merges exact repeated program records but keeps distinct specializations", () => {
    const duplicate = program({
      program_id: "two",
      entrance_exams: ["CAT, MAT"],
    });
    const specialized = program({
      program_id: "three",
      program_name: "PGDM in BSFI",
      specialization: "BSFI",
    });

    expect(dedupeCollegePrograms([
      program({ entrance_exams: ["CAT"] }),
      duplicate,
      specialized,
    ])).toHaveLength(2);
    expect(dedupeCollegePrograms([
      program({ entrance_exams: ["CAT"] }),
      duplicate,
    ])[0]?.entrance_exams).toEqual(["CAT", "MAT"]);
  });

  it("deduplicates equivalent hosted and local media URLs and excludes the cover", () => {
    const hash = "cdk-example.webp";
    const photos: CollegeDetail["photos"] = [
      {
        image_url: `https://cdn.example/schools/${hash}`,
        source_url: "",
        category: "CAMPUS",
        caption: "Campus image",
        alt_text: "College campus",
        sort_order: 0,
      },
      {
        image_url: `/media/colleges/${hash}`,
        source_url: "",
        category: "CAMPUS",
        caption: "",
        alt_text: "",
        sort_order: 1,
      },
      {
        image_url: "/media/colleges/cdk-other.webp",
        source_url: "",
        category: "CAMPUS",
        caption: "",
        alt_text: "",
        sort_order: 2,
      },
    ];

    expect(dedupeCollegePhotos(photos, `/media/colleges/${hash}`).map((photo) => photo.image_url))
      .toEqual(["/media/colleges/cdk-other.webp"]);
    expect(dedupeCollegePhotos(photos)[0]?.image_url).toBe(`https://cdn.example/schools/${hash}`);
  });
});
