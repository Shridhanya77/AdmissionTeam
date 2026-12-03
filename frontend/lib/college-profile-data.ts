import type { CollegeDetail } from "@/lib/api";

type CollegeProgramRecord = CollegeDetail["programs"][number];
type CollegePhotoRecord = CollegeDetail["photos"][number];

function normalizedText(value: string) {
  return value.trim().replace(/\s+/g, " ").toLocaleLowerCase();
}

export function normalizeEntranceExams(exams: string[]) {
  const seen = new Set<string>();
  return exams
    .flatMap((exam) => exam.split(/[,;|/\n]+/))
    .map((exam) => exam.trim())
    .filter((exam) => {
      if (!exam) return false;
      const key = normalizedText(exam);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}

function mediaKey(url: string) {
  const withoutQuery = url.split(/[?#]/, 1)[0] ?? url;
  const filename = withoutQuery.slice(withoutQuery.lastIndexOf("/") + 1);
  return (filename || withoutQuery).toLocaleLowerCase();
}

function mediaPriority(photo: CollegePhotoRecord) {
  return photo.image_url.startsWith("http://") || photo.image_url.startsWith("https://")
    ? 1
    : 0;
}

export function dedupeCollegePhotos(
  photos: CollegePhotoRecord[],
  excludedImageUrl = "",
) {
  const excludedKey = excludedImageUrl ? mediaKey(excludedImageUrl) : "";
  const unique = new Map<string, CollegePhotoRecord>();

  for (const photo of photos) {
    const key = mediaKey(photo.image_url);
    if (!key || key === excludedKey) continue;

    const current = unique.get(key);
    if (
      !current
      || mediaPriority(photo) > mediaPriority(current)
      || (
        mediaPriority(photo) === mediaPriority(current)
        && photo.sort_order < current.sort_order
      )
    ) {
      unique.set(key, photo);
    }
  }

  return [...unique.values()].sort((left, right) => left.sort_order - right.sort_order);
}

function programKey(program: CollegeProgramRecord) {
  return [
    normalizedText(program.program_name),
    normalizedText(program.degree_type),
    normalizedText(program.specialization),
    String(program.duration_years ?? ""),
    String(program.annual_tuition_fee ?? ""),
    String(program.total_course_fee ?? ""),
    normalizedText(program.fee_source_text),
    normalizedText(program.eligibility_criteria),
  ].join("|");
}

export function dedupeCollegePrograms(programs: CollegeProgramRecord[]) {
  const unique = new Map<string, CollegeProgramRecord>();

  for (const program of programs) {
    const key = programKey(program);
    const current = unique.get(key);
    if (!current) {
      unique.set(key, {
        ...program,
        entrance_exams: normalizeEntranceExams(program.entrance_exams),
        specializations: [...new Set(
          [program.specialization, ...program.specializations]
            .map((value) => value.trim())
            .filter(Boolean),
        )],
      });
      continue;
    }

    const specializations = new Map(
      [...current.specializations, program.specialization, ...program.specializations]
        .map((value) => value.trim())
        .filter(Boolean)
        .map((value) => [normalizedText(value), value]),
    );
    unique.set(key, {
      ...current,
      entrance_exams: normalizeEntranceExams([
        ...current.entrance_exams,
        ...program.entrance_exams,
      ]),
      specializations: [...specializations.values()],
    });
  }

  return [...unique.values()];
}
