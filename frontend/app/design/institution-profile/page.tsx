import type { Metadata } from "next";
import CategoryInstitutionProfile from "@/components/category/CategoryInstitutionProfile";
import type { SchoolDetail } from "@/lib/api";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = {
  title: "Institution profile layout | AdmissionTeam",
  robots: { index: false, follow: false },
};

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/design/institution-profile", fallbackMetadata);
}

const preview = {
  school_id: "00000000-0000-0000-0000-000000000000",
  school_code: "PREVIEW",
  school_name: "Institution profile",
  short_name: "Profile",
  slug: "institution-profile",
  institution_category: "BOARDING_SCHOOL",
  institution_category_display: "Boarding school",
  verification_status: "Awaiting Verification",
  gender: "",
  established_year: null,
  student_teacher_ratio: null,
  principal_name: "",
  tagline: "",
  about: "",
  address: "",
  phone: "",
  email: "",
  website: "",
  admission_open: null,
  state: "00000000-0000-0000-0000-000000000001",
  city_detail: { city_id: "00000000-0000-0000-0000-000000000002", city_name: "", slug: "city", state_id: "", state_code: "", state_name: "", country_id: "", country_code: "", country_name: "", city_code: "", status: true, created_at: "", updated_at: "" },
  state_detail: { state_id: "00000000-0000-0000-0000-000000000001", state_name: "", slug: "state", country_id: "", country_code: "", country_name: "", state_code: "", status: true, created_at: "", updated_at: "" },
  country_detail: { country_id: "00000000-0000-0000-0000-000000000003", country_name: "India", country_code: "IN", slug: "india", status: true, created_at: "", updated_at: "" },
  location_detail: null,
  photos_detail: [],
  videos_detail: [],
  facilities_detail: [],
  grades_offered_detail: [],
  boards_detail: [],
  school_types_detail: [],
  admission_resources_detail: [],
  college_programs: [],
  college_placements: [],
  accreditations: [],
  boarding_profile: null,
  college_detail: null,
} as unknown as SchoolDetail;

export default function InstitutionProfileLayoutPreview() {
  return (
    <>
      <p className="at-note" style={{ width: "min(1180px, calc(100% - 32px))", margin: "16px auto 0" }}>
        Layout preview. This is not a listed school or college. Facts stay blank until a verified record is published.
      </p>
      <CategoryInstitutionProfile school={preview} />
    </>
  );
}
