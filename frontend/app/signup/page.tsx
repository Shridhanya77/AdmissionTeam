import SignupForm from "@/components/SignupForm";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata = {
  title: "Create Account | AdmissionTeam",
  description: "Register on AdmissionTeam to discover schools, compare options, and track admission enquiries.",
  robots: { index: false, follow: true },
};

export async function generateMetadata() {
  return cmsMetadata("/signup", fallbackMetadata);
}

export default function SignupPage() {
  return <SignupForm />;
}
