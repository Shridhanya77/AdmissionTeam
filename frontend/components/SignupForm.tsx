"use client";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  ArrowLeft,
  AtSign,
  Building2,
  CheckCircle2,
  Mail,
  Phone,
  ShieldCheck,
  UserRound,
  UserRoundPlus,
} from "lucide-react";
import { ApiError, apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { isValidEmailAddress, normalizePhoneNumber } from "@/lib/contact-validation";
import TurnstileWidget from "@/components/TurnstileWidget";
import { getCmsField, getCmsForm } from "@/lib/cms";
import { useCmsConfig } from "@/components/CmsConfigProvider";

function fieldErrors(err: unknown, field: string): string[] | null {
  if (!(err instanceof ApiError)) return null;
  if (!err.body || typeof err.body !== "object") return null;
  const obj = err.body as Record<string, unknown>;
  const val = obj[field];
  if (!val) return null;
  if (Array.isArray(val)) return val.map((x) => String(x));
  return [String(val)];
}

export default function SignupForm() {
  const router = useRouter();
  const cms = useCmsConfig();
  const cmsForm = getCmsForm(cms, "parent-registration");
  const cmsLogo =
    typeof cms?.branding.logo === "string" && cms.branding.logo
      ? cms.branding.logo
      : "/branding/admissionteam-logo.png";
  const brandName =
    typeof cms?.branding.brand_name === "string"
      ? cms.branding.brand_name
      : "AdmissionTeam";
  const fieldCopy = (key: string, label: string, placeholder = "") =>
    getCmsField(cmsForm, key, { label, placeholder, help_text: "", options: [] });
  const contactMethodLabels = fieldCopy("preferred_contact_method", "How should schools reach you?").options;
  const { register, error, clearError, status } = useAuth();
  const [accountType, setAccountType] = useState<"parent" | null>(null);

  const [form, setForm] = useState({
    username: "",
    email: "",
    first_name: "",
    last_name: "",
    phone: "",
    password: "",
    password_confirm: "",
    address: "",
    occupation: "",
    preferred_contact_method: "EMAIL" as "EMAIL" | "PHONE" | "WHATSAPP",
  });
  const [formError, setFormError] = useState<string | null>(null);
  const [apiErr, setApiErr] = useState<ApiError | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");

  const busy = submitting || status === "loading";

  function setField<K extends keyof typeof form>(k: K, v: (typeof form)[K]) {
    setForm((f) => ({ ...f, [k]: v }));
    setApiErr(null);
    setFormError(null);
    clearError?.();
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    setApiErr(null);
    clearError?.();

    if (!form.username || !form.email || !form.first_name || !form.last_name || !form.phone) {
      setFormError("Please fill in your full name, username, email, and phone number.");
      return;
    }
    if (form.password.length < 8) {
      setFormError("Password must be at least 8 characters.");
      return;
    }
    if (form.password !== form.password_confirm) {
      setFormError("Passwords do not match.");
      return;
    }
    if (!isValidEmailAddress(form.email)) {
      setFormError("Enter a valid email address.");
      return;
    }
    if (process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY?.trim() && !turnstileToken) {
      setFormError("Complete the Cloudflare security verification before continuing.");
      return;
    }
    const normalizedPhone = normalizePhoneNumber(form.phone);
    if (!normalizedPhone) {
      setFormError("Enter your country code followed by exactly 10 phone number digits.");
      return;
    }
    setSubmitting(true);
    try {
      await register({ ...form, email: form.email.trim(), phone: normalizedPhone, cf_turnstile_token: turnstileToken });
      router.push(`/verify-otp/?purpose=register&email=${encodeURIComponent(form.email.trim())}`);
    } catch (err) {
      if (err instanceof ApiError) setApiErr(err);
      setFormError(
        err instanceof ApiError
          ? apiErrorMessage(err)
          : "Sign up failed. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  const finalTopError = formError ?? error ?? null;

  if (!accountType) {
    return (
      <main className="st-register">
        <div className="st-register__wrap">
          <Link className="st-register__brand" href="/">
            <Image src={cmsLogo} alt={brandName} width={190} height={66} priority />
          </Link>
          <SignupPromo />

          <section className="st-register__card">
            <header className="st-register__head">
              <div>
                <h1 className="st-register__title">{cmsForm?.heading || "Create Account"}</h1>
                {cmsForm?.description && <p>{cmsForm.description}</p>}
                <p className="st-register__step">Step 1: Choose your role</p>
              </div>
              <ol className="st-register__dots" aria-label="Registration steps">
                <li className="is-active" aria-current="step">1</li>
                <li>2</li>
                <li>3</li>
              </ol>
            </header>

            <div className="st-role-picker" role="group" aria-label="Choose account type">
              <button
                type="button"
                className="st-role-card"
                onClick={() => setAccountType("parent")}
              >
                <span className="st-role-card__icon" aria-hidden="true">
                  <UserRoundPlus size={26} />
                </span>
                <strong>Student / Parent</strong>
                <span>Discover schools and colleges, compare options, and request counselling.</span>
              </button>

              <Link href="/signup/school" className="st-role-card st-role-card--link">
                <span className="st-role-card__icon" aria-hidden="true">
                  <Building2 size={26} />
                </span>
                <strong>School / College administrator</strong>
                <span>Register your institution for review and manage its public profile.</span>
              </Link>
            </div>

            <p className="st-register__hint">
              Already registered? <Link href="/login">Sign In Instead</Link>.
            </p>
          </section>
        </div>
      </main>
    );
  }

  return (
    <main className="st-register">
      <div className="st-register__wrap">
        <Link className="st-register__brand" href="/">
          <Image src={cmsLogo} alt={brandName} width={190} height={66} priority />
        </Link>
        <SignupPromo />

        <section className="st-register__card">
          <header className="st-register__head">
            <div>
              <h1 className="st-register__title">{cmsForm?.heading || "Create Account"}</h1>
              {cmsForm?.description && <p>{cmsForm.description}</p>}
              <p className="st-register__step">Step 2: Contact Details</p>
            </div>
            <ol className="st-register__dots" aria-label="Registration steps">
              <li className="is-done">1</li>
              <li className="is-active" aria-current="step">2</li>
              <li>3</li>
            </ol>
          </header>

          <button className="st-register__back" type="button" onClick={() => setAccountType(null)}>
            <ArrowLeft size={15} aria-hidden /> Choose a different account type
          </button>

          <form className="st-form" onSubmit={onSubmit} noValidate>
            {finalTopError && (
              <div className="form-error" role="alert">{finalTopError}</div>
            )}

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{fieldCopy("first_name", "First name").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <UserRoundPlus size={18} className="st-field__icon" aria-hidden />
                  <input
                    type="text"
                    autoComplete="given-name"
                    placeholder={fieldCopy("first_name", "First name", "Anjali").placeholder}
                    value={form.first_name}
                    onChange={(e) => setField("first_name", e.target.value)}
                    disabled={busy}
                    required
                  />
                </span>
                {fieldErrors(apiErr, "first_name")?.map((m, i) => (
                  <span className="st-field__error" key={i}>{m}</span>
                ))}
              </label>

              <label className="st-field">
                <span className="st-field__label">{fieldCopy("last_name", "Last name").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <UserRoundPlus size={18} className="st-field__icon" aria-hidden />
                  <input
                    type="text"
                    autoComplete="family-name"
                    placeholder={fieldCopy("last_name", "Last name", "Sharma").placeholder}
                    value={form.last_name}
                    onChange={(e) => setField("last_name", e.target.value)}
                    disabled={busy}
                    required
                  />
                </span>
                {fieldErrors(apiErr, "last_name")?.map((m, i) => (
                  <span className="st-field__error" key={i}>{m}</span>
                ))}
              </label>
            </div>

            <label className="st-field">
              <span className="st-field__label">{fieldCopy("username", "Username").label} <em>*</em></span>
              <span className="st-field__wrap">
                <UserRound size={18} className="st-field__icon" aria-hidden />
                <input
                  type="text"
                  autoComplete="username"
                  placeholder={fieldCopy("username", "Username", "e.g. anjali_sharma82").placeholder}
                  value={form.username}
                  onChange={(e) => setField("username", e.target.value)}
                  disabled={busy}
                  required
                />
              </span>
              {fieldErrors(apiErr, "username")?.map((m, i) => (
                <span className="st-field__error" key={i}>{m}</span>
              ))}
            </label>

            <label className="st-field">
              <span className="st-field__label">{fieldCopy("email", "Email address").label} <em>*</em></span>
              <span className="st-field__wrap">
                <Mail size={18} className="st-field__icon" aria-hidden />
                <input
                  type="email"
                  autoComplete="email"
                  placeholder={fieldCopy("email", "Email address", "you@example.com").placeholder}
                  value={form.email}
                  onChange={(e) => setField("email", e.target.value)}
                  disabled={busy}
                  required
                />
              </span>
              {fieldErrors(apiErr, "email")?.map((m, i) => (
                <span className="st-field__error" key={i}>{m}</span>
              ))}
            </label>

            <label className="st-field">
              <span className="st-field__label">{fieldCopy("phone", "Phone number").label} <em>*</em></span>
              <span className="st-field__wrap">
                <Phone size={18} className="st-field__icon" aria-hidden />
                <input
                  type="tel"
                  autoComplete="tel"
                  placeholder={fieldCopy("phone", "Phone number", "+91 98765 43210").placeholder}
                  value={form.phone}
                  onChange={(e) => setField("phone", e.target.value)}
                  onBlur={() => {
                    if (form.phone.trim() && !normalizePhoneNumber(form.phone)) {
                      setFormError("Enter your country code followed by exactly 10 phone number digits.");
                    }
                  }}
                  inputMode="tel"
                  pattern="\+[0-9][0-9\s().-]*"
                  disabled={busy}
                  required
                />
              </span>
              {fieldErrors(apiErr, "phone")?.map((m, i) => (
                <span className="st-field__error" key={i}>{m}</span>
              ))}
            </label>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{fieldCopy("password", "Password").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <ShieldCheck size={18} className="st-field__icon" aria-hidden />
                  <input
                    type="password"
                    autoComplete="new-password"
                    placeholder={fieldCopy("password", "Password", "At least 8 characters").placeholder}
                    value={form.password}
                    onChange={(e) => setField("password", e.target.value)}
                    disabled={busy}
                    required
                  />
                </span>
                {fieldErrors(apiErr, "password")?.map((m, i) => (
                  <span className="st-field__error" key={i}>{m}</span>
                ))}
              </label>

              <label className="st-field">
                <span className="st-field__label">{fieldCopy("password_confirm", "Confirm password").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <ShieldCheck size={18} className="st-field__icon" aria-hidden />
                  <input
                    type="password"
                    autoComplete="new-password"
                    placeholder={fieldCopy("password_confirm", "Confirm password", "Repeat the password").placeholder}
                    value={form.password_confirm}
                    onChange={(e) => setField("password_confirm", e.target.value)}
                    disabled={busy}
                    required
                  />
                </span>
                {fieldErrors(apiErr, "password_confirm")?.map((m, i) => (
                  <span className="st-field__error" key={i}>{m}</span>
                ))}
              </label>
            </div>

            <label className="st-field">
              <span className="st-field__label">{fieldCopy("address", "Home address").label}</span>
              <span className="st-field__wrap">
                <Building2 size={18} className="st-field__icon" aria-hidden />
                <input
                  type="text"
                  autoComplete="street-address"
                  placeholder={fieldCopy("address", "Home address", "123 Green Park, Dehradun (optional)").placeholder}
                  value={form.address}
                  onChange={(e) => setField("address", e.target.value)}
                  disabled={busy}
                />
              </span>
            </label>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{fieldCopy("occupation", "Occupation").label}</span>
                <span className="st-field__wrap">
                  <AtSign size={18} className="st-field__icon" aria-hidden />
                  <input
                    type="text"
                    placeholder={fieldCopy("occupation", "Occupation", "Software Engineer, Doctor, Business Owner (optional)").placeholder}
                    value={form.occupation}
                    onChange={(e) => setField("occupation", e.target.value)}
                    disabled={busy}
                  />
                </span>
              </label>

              <label className="st-field">
                <span className="st-field__label">{fieldCopy("preferred_contact_method", "How should schools reach you?").label}</span>
                <span className="st-field__wrap st-field__wrap--select">
                  <select
                    value={form.preferred_contact_method}
                    onChange={(e) =>
                      setField("preferred_contact_method", e.target.value as typeof form.preferred_contact_method)
                    }
                    disabled={busy}
                  >
                    <option value="EMAIL">{contactMethodLabels[0] || "Email"}</option>
                    <option value="PHONE">{contactMethodLabels[1] || "Phone call"}</option>
                    <option value="WHATSAPP">{contactMethodLabels[2] || "WhatsApp message"}</option>
                  </select>
                </span>
              </label>
            </div>

            <TurnstileWidget onToken={setTurnstileToken} />

            <button
              type="submit"
              className="st-submit"
              disabled={busy}
            >
              {busy ? "Creating your account…" : cmsForm?.submit_label || "Continue to Security"}
            </button>

            <p className="st-register__hint">
              Already have an account? <Link href="/login">Sign In Instead</Link>.
            </p>
          </form>
        </section>
      </div>
    </main>
  );
}

function SignupPromo() {
  return (
    <aside className="st-register__promo">
      <span className="section-eyebrow">YOUR ADMISSION, OUR GUIDANCE</span>
      <h2>A brighter future starts here.</h2>
      <p>Join AdmissionTeam to explore trusted school and college options with support at every step.</p>
      <ul>
        <li><CheckCircle2 size={17} aria-hidden="true" /> Expert counselling</li>
        <li><CheckCircle2 size={17} aria-hidden="true" /> Real-time updates</li>
        <li><CheckCircle2 size={17} aria-hidden="true" /> Shortlist and compare</li>
        <li><CheckCircle2 size={17} aria-hidden="true" /> Dedicated support</li>
      </ul>
    </aside>
  );
}
