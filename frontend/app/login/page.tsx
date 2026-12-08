import LoginForm from "@/components/LoginForm";
import { Suspense } from "react";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata = {
  title: "Log in | AdmissionTeam",
  description: "Sign in to your AdmissionTeam parent account to manage shortlists and enquiries.",
  robots: { index: false, follow: true },
};

export async function generateMetadata() {
  return cmsMetadata("/login", fallbackMetadata);
}

export default function LoginPage() {
  return (
    <Suspense fallback={<p className="account-loading">Loading login…</p>}>
      <LoginForm />
    </Suspense>
  );
}
