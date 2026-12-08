import SchoolSignupForm from "@/components/SchoolSignupForm";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata = {
  title: "Register Your School | AdmissionTeam",
  description:
    "List your school on AdmissionTeam. Register your school profile and login — our team verifies every school before the dashboard unlocks.",
  robots: { index: false, follow: true },
};

export async function generateMetadata() {
  return cmsMetadata("/signup/school", fallbackMetadata);
}

export default function SchoolSignupPage() {
  return <SchoolSignupForm />;
}
