import LoginForm from "@/components/LoginForm";
import { Suspense } from "react";

export const metadata = {
  title: "Log in | AdmissionTeam",
  description: "Sign in to your AdmissionTeam parent account to manage shortlists and enquiries.",
  robots: { index: false, follow: true },
};

export default function LoginPage() {
  return (
    <Suspense fallback={<p className="account-loading">Loading login…</p>}>
      <LoginForm />
    </Suspense>
  );
}
