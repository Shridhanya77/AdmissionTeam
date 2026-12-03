import SignupForm from "@/components/SignupForm";

export const metadata = {
  title: "Create Account | AdmissionTeam",
  description: "Register on AdmissionTeam to discover schools, compare options, and track admission enquiries.",
  robots: { index: false, follow: true },
};

export default function SignupPage() {
  return <SignupForm />;
}
