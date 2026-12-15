"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, CheckCircle2, GraduationCap, LogIn, UserRound, Lock } from "lucide-react";
import { ApiError, apiErrorMessage } from "@/lib/api";
import { dashboardPathForRole, useAuth } from "@/lib/auth";
import TurnstileWidget from "@/components/TurnstileWidget";
import { getCmsField, getCmsForm } from "@/lib/cms";
import { useCmsConfig } from "@/components/CmsConfigProvider";

export default function LoginForm() {
  const router = useRouter();
  const cms = useCmsConfig();
  const cmsForm = getCmsForm(cms, "login");
  const usernameCopy = getCmsField(cmsForm, "username", {
    label: "Email or username",
    placeholder: "you@example.com or your_username",
    help_text: "",
    options: [],
  });
  const passwordCopy = getCmsField(cmsForm, "password", {
    label: "Password",
    placeholder: "8+ characters",
    help_text: "",
    options: [],
  });
  const params = useSearchParams();
  const redirectTo = params.get("next") ?? "";

  const { login, logout, error, clearError, status } = useAuth();

  const [accountType, setAccountType] = useState<"parent" | "claimant" | "school" | "admin">("parent");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    clearError?.();
    setFormError(null);
    if (!username.trim() || !password) {
      setFormError("Please enter your email or username and password.");
      return;
    }
    setSubmitting(true);
    try {
      const me = await login(username.trim(), password, turnstileToken);
      if ("otp_required" in me) {
        const email = me.email || (username.includes("@") ? username.trim() : "");
        if (me.debug_code && typeof window !== "undefined") {
          window.sessionStorage.setItem("admissionteam.debug_otp", me.debug_code);
        }
        const nextParam = redirectTo
          ? `&next=${encodeURIComponent(redirectTo)}`
          : "";
        router.push(`/verify-otp/?purpose=${me.purpose}&email=${encodeURIComponent(email)}${nextParam}`);
        return;
      }
      const roleMatches = accountType === "parent"
        ? me.role === "PARENT" || me.role === "SCHOOL_CLAIMANT"
        : accountType === "claimant"
          ? me.role === "SCHOOL_CLAIMANT"
        : accountType === "school"
          ? me.role === "SCHOOL_ADMIN"
          : me.role === "STAFF_ADMIN" || me.role === "SUPER_ADMIN";
      if (!roleMatches) {
        await logout();
        setFormError(
          accountType === "parent"
            ? "This account is not a student / parent account. Choose School / College admin or Staff / platform admin."
            : accountType === "claimant"
              ? "This account is not a school claim applicant. Choose Student / Parent or School / College admin."
            : accountType === "school"
              ? "This account is not an institution-admin account. Choose Student / Parent or Staff / platform admin."
              : "This account is not a staff or platform-admin account. Choose Student / Parent or School / College admin.",
        );
        return;
      }
      // Each role lands on its own dashboard unless a specific page was requested.
      router.push(redirectTo || dashboardPathForRole(me.role));
    } catch (err) {
      if (err instanceof ApiError) {
        const message = apiErrorMessage(err);
        setFormError(
          err.status === 401 && /invalid|no active account/i.test(message)
            ? "Email/username or password is incorrect. Please try again."
            : message,
        );
      } else {
        setFormError("Login failed. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  const busy = submitting || status === "loading";
  const finalError = formError ?? error ?? null;
  const resetPasswordHref = username.trim().includes("@")
    ? `/reset-password/?email=${encodeURIComponent(username.trim())}`
    : "/reset-password";

  return (
    <main className="account-page">
      <Link className="account-page__back" href="/">
        <ArrowLeft size={16} /> Back to AdmissionTeam
      </Link>

      <section className="account-card">
        <aside className="account-card__intro">
          <span className="section-eyebrow">ADMISSIONTEAM LOGIN</span>
          <span className="account-card__intro-mark" aria-hidden="true"><GraduationCap size={30} /></span>
          <h1>{cmsForm?.heading || "Welcome back."}</h1>
          <p>{cmsForm?.description || "Sign in to continue your education journey. Choose the account type you registered with."}</p>
          <ul className="account-card__benefits">
            <li><CheckCircle2 size={16} aria-hidden="true" /> Explore schools and colleges</li>
            <li><CheckCircle2 size={16} aria-hidden="true" /> Get expert counselling and guidance</li>
            <li><CheckCircle2 size={16} aria-hidden="true" /> Track enquiries and saved favourites</li>
          </ul>
        </aside>
        <div className="account-card__content">
          {params.get("registered") && (
            <div className="account-status__success" role="status">
              {params.get("registered") === "school"
                ? "Institution registration complete. Sign in after AdmissionTeam reviews your profile."
                : "Registration complete. You can now sign in."}
            </div>
          )}
          <div className="account-role-choice" role="group" aria-label="Choose account type">
            {([
              ["parent", "Student / Parent", "Find and compare schools and colleges"],
              ["claimant", "School representative", "Verify and track an existing school claim"],
              ["school", "School / College admin", "Manage your institution profile"],
              ["admin", "Staff / platform admin", "Manage AdmissionTeam"],
            ] as const).map(([value, label, description]) => (
              <button
                key={value}
                type="button"
                className={accountType === value ? "is-active" : ""}
                aria-pressed={accountType === value}
                onClick={() => {
                  setAccountType(value);
                  setFormError(null);
                }}
              >
                <strong>{label}</strong>
                <span>{description}</span>
              </button>
            ))}
          </div>

          <form className="account-form" onSubmit={onSubmit} noValidate>
            {finalError && (
              <div className="form-error" role="alert">{finalError}</div>
            )}
            <label className="field">
              <span className="field__label">{usernameCopy.label}</span>
              <span className="field__wrap">
                <UserRound size={18} className="field__icon" aria-hidden />
                <input
                  type="text"
                  autoComplete="username"
                  autoFocus
                  placeholder={usernameCopy.placeholder}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  disabled={busy}
                  required
                />
              </span>
            </label>

            <TurnstileWidget onToken={setTurnstileToken} />

            <label className="field">
              <span className="field__label">{passwordCopy.label}</span>
              <span className="field__wrap">
                <Lock size={18} className="field__icon" aria-hidden />
                <input
                  type="password"
                  autoComplete="current-password"
                  placeholder={passwordCopy.placeholder}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={busy}
                  required
                />
              </span>
            </label>

            <button
              type="submit"
              className="primary-button"
              disabled={busy}
            >
              <LogIn size={16} />
              {busy ? "Signing you in…" : cmsForm?.submit_label || "Log in"}
            </button>

            {(accountType === "parent" || accountType === "claimant") && (
              <p className="account-card__hint">
                <Link href={resetPasswordHref}>Forgot your password?</Link>
              </p>
            )}
            <p className="account-card__hint">
              {accountType === "parent"
                ? <>New to AdmissionTeam? <Link href="/signup">Create a student / parent account</Link>.</>
                : accountType === "claimant"
                  ? <>Need to make a claim? Start from the <Link href="/schools/">existing school profile</Link>.</>
                : accountType === "school"
                    ? <>New institution admin? <Link href="/signup/school">Register your school or college</Link>.</>
                  : "Staff and platform-admin accounts are created by the AdmissionTeam team."}
            </p>
          </form>
        </div>
      </section>
    </main>
  );
}
