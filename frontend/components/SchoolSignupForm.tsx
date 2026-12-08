"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  AtSign,
  Building2,
  GraduationCap,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import {
  ApiError,
  apiErrorMessage,
  fetchAllPages,
  geography,
  schools,
  type BoardListItem,
  type CityListItem,
  type SchoolTypeListItem,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { isValidEmailAddress, normalizePhoneNumber } from "@/lib/contact-validation";
import TurnstileWidget from "@/components/TurnstileWidget";
import { getCmsField, getCmsForm } from "@/lib/cms";
import { useCmsConfig } from "@/components/CmsConfigProvider";

type FormState = {
  school_name: string;
  city: string;
  address: string;
  pincode: string;
  school_phone: string;
  school_email: string;
  established_year: string;
  contact_full_name: string;
  designation: string;
  username: string;
  email: string;
  phone: string;
  password: string;
  password_confirm: string;
};

type InstitutionCategory =
  | "BOARDING_SCHOOL"
  | "ENGINEERING_COLLEGE"
  | "MANAGEMENT_COLLEGE";

const EMPTY: FormState = {
  school_name: "",
  city: "",
  address: "",
  pincode: "",
  school_phone: "",
  school_email: "",
  established_year: "",
  contact_full_name: "",
  designation: "",
  username: "",
  email: "",
  phone: "",
  password: "",
  password_confirm: "",
};

function fieldErrors(err: unknown, field: string): string[] | null {
  if (!(err instanceof ApiError)) return null;
  if (!err.body || typeof err.body !== "object") return null;
  const value = (err.body as Record<string, unknown>)[field];
  if (!value) return null;
  if (Array.isArray(value)) return value.map((item) => String(item));
  return [String(value)];
}

export default function SchoolSignupForm() {
  const router = useRouter();
  const cms = useCmsConfig();
  const cmsForm = getCmsForm(cms, "institution-registration");
  const fieldCopy = (key: string, label: string, placeholder = "") =>
    getCmsField(cmsForm, key, { label, placeholder, help_text: "", options: [] });
  const { registerSchool, clearError } = useAuth();

  const [form, setForm] = useState<FormState>(EMPTY);
  const [institutionCategory, setInstitutionCategory] =
    useState<InstitutionCategory>("BOARDING_SCHOOL");
  const [boards, setBoards] = useState<BoardListItem[]>([]);
  const [schoolTypes, setSchoolTypes] = useState<SchoolTypeListItem[]>([]);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [selectedBoards, setSelectedBoards] = useState<string[]>([]);
  const [selectedTypes, setSelectedTypes] = useState<string[]>([]);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [apiErr, setApiErr] = useState<ApiError | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");

  useEffect(() => {
    const requestedType = new URLSearchParams(window.location.search).get("type");
    if (
      requestedType === "ENGINEERING_COLLEGE" ||
      requestedType === "MANAGEMENT_COLLEGE"
    ) {
      setInstitutionCategory(requestedType);
    }

    let cancelled = false;
    Promise.all([
      schools.boards().then((page) => fetchAllPages(page)),
      schools.types().then((page) => fetchAllPages(page)),
      geography.cities().then((page) => fetchAllPages(page)),
    ])
      .then(([boardRows, typeRows, cityRows]) => {
        if (cancelled) return;
        setBoards(boardRows.filter((board) => board.status));
        setSchoolTypes(typeRows.filter((type) => type.status));
        setCities(
          cityRows
            .filter((city) => city.status && city.country_code.toUpperCase() === "IN")
            .sort(
              (left, right) =>
                left.city_name.localeCompare(right.city_name) ||
                left.state_name.localeCompare(right.state_name),
            ),
        );
      })
      .catch((reason: unknown) => {
        if (!cancelled) setOptionsError(apiErrorMessage(reason));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const isBoardingSchool = institutionCategory === "BOARDING_SCHOOL";
  const institutionLabel = isBoardingSchool
    ? "school"
    : institutionCategory === "ENGINEERING_COLLEGE"
      ? "engineering college"
      : "management college";

  const citiesByState = useMemo(() => {
    const groups = new Map<string, CityListItem[]>();
    for (const city of cities) {
      const key = city.state_name;
      const bucket = groups.get(key);
      if (bucket) bucket.push(city);
      else groups.set(key, [city]);
    }
    return [...groups.entries()];
  }, [cities]);

  function setField<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setApiErr(null);
    setFormError(null);
    clearError?.();
  }

  function toggle(list: string[], setList: (next: string[]) => void, id: string) {
    setList(list.includes(id) ? list.filter((item) => item !== id) : [...list, id]);
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setFormError(null);
    setApiErr(null);
    clearError?.();

    if (!form.school_name.trim() || !form.city || !form.address.trim()) {
      setFormError("Institution name, city and address are required.");
      return;
    }
    if (!form.contact_full_name.trim()) {
      setFormError("Please add the administrator contact we should verify the institution with.");
      return;
    }
    if (!form.username.trim() || !form.email.trim() || !form.phone.trim()) {
      setFormError("Username, email and phone are required for the administrator login.");
      return;
    }
    if (
      !isValidEmailAddress(form.email) ||
      (form.school_email.trim() && !isValidEmailAddress(form.school_email))
    ) {
      setFormError("Enter a valid email address for the administrator account and institution contact.");
      return;
    }
    const normalizedPhone = normalizePhoneNumber(form.phone);
    if (!normalizedPhone) {
      setFormError("Enter your country code followed by exactly 10 phone number digits.");
      return;
    }
    if (form.school_phone.trim() && !normalizePhoneNumber(form.school_phone)) {
      setFormError("Enter the institution country code followed by exactly 10 phone number digits.");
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
    if (process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY?.trim() && !turnstileToken) {
      setFormError("Complete the Cloudflare security verification before continuing.");
      return;
    }

    setSubmitting(true);
    try {
      await registerSchool({
        institution_category: institutionCategory,
        school_name: form.school_name.trim(),
        city: form.city,
        address: form.address.trim(),
        pincode: form.pincode.trim() || undefined,
        school_phone: form.school_phone.trim() || undefined,
        school_email: form.school_email.trim() || undefined,
        established_year: form.established_year ? Number(form.established_year) : null,
        boards: isBoardingSchool ? selectedBoards : [],
        school_types: isBoardingSchool ? selectedTypes : [],
        contact_full_name: form.contact_full_name.trim(),
        designation: form.designation.trim() || undefined,
        username: form.username.trim(),
        email: form.email.trim(),
        phone: normalizedPhone,
        password: form.password,
        password_confirm: form.password_confirm,
        cf_turnstile_token: turnstileToken,
      });
      router.push(`/verify-otp/?purpose=register&email=${encodeURIComponent(form.email.trim())}`);
    } catch (err) {
      if (err instanceof ApiError) setApiErr(err);
      setFormError(
        err instanceof ApiError
          ? apiErrorMessage(err)
          : "We couldn't submit your registration. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="account-page">
      <Link className="account-page__back" href="/">
        <ArrowLeft size={16} /> Back to AdmissionTeam
      </Link>

      <section className="account-card account-card--wide">
        <span className="section-eyebrow">REGISTER YOUR INSTITUTION</span>
        <h1>{cmsForm?.heading || `List your ${institutionLabel} on AdmissionTeam.`}</h1>
        <p className="account-card__intro">
          {cmsForm?.description || "Share your institution and administrator details. Our team verifies each profile before it becomes publicly listed."}
        </p>

        <form className="account-form account-form--grid" onSubmit={onSubmit} noValidate>
          {formError && <div className="form-error" role="alert">{formError}</div>}
          {optionsError && (
            <div className="form-error" role="alert">
              Some options could not be loaded: {optionsError}
            </div>
          )}

          <fieldset className="school-signup__choices">
            <legend>{fieldCopy("institution_type", "Institution type").label}</legend>
            <div className="school-signup__chips">
              {([
                ["BOARDING_SCHOOL", "Boarding school"],
                ["ENGINEERING_COLLEGE", "Engineering college"],
                ["MANAGEMENT_COLLEGE", "Management college"],
              ] as const).map(([category, label]) => (
                <label className="school-signup__chip" key={category}>
                  <input
                    type="radio"
                    name="institution_category"
                    value={category}
                    checked={institutionCategory === category}
                    onChange={() => setInstitutionCategory(category)}
                    disabled={submitting}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <label className="field">
            <span className="field__label">{fieldCopy("school_name", `${isBoardingSchool ? "School" : "College"} name`).label} <em>*</em></span>
            <span className="field__wrap">
              <Building2 size={18} className="field__icon" aria-hidden />
              <input
                type="text"
                value={form.school_name}
                onChange={(event) => setField("school_name", event.target.value)}
                placeholder={fieldCopy("school_name", "Institution name", isBoardingSchool ? "e.g. Doon Public School" : "e.g. National Institute of Technology").placeholder}
                disabled={submitting}
                required
              />
            </span>
            {fieldErrors(apiErr, "school_name")?.map((message, index) => (
              <span className="field__error" key={index}>{message}</span>
            ))}
          </label>

          <div className="row-2">
            <label className="field">
              <span className="field__label">{fieldCopy("city", "City").label} <em>*</em></span>
              <select
                value={form.city}
                onChange={(event) => setField("city", event.target.value)}
                disabled={submitting}
                required
              >
                <option value="">{fieldCopy("city", "City", "Select the institution city").placeholder}</option>
                {citiesByState.map(([stateName, stateCities]) => (
                  <optgroup key={stateName} label={stateName}>
                    {stateCities.map((city) => (
                      <option key={city.city_id} value={city.city_id}>
                        {city.city_name}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
              {fieldErrors(apiErr, "city")?.map((message, index) => (
                <span className="field__error" key={index}>{message}</span>
              ))}
            </label>

            <label className="field">
              <span className="field__label">{fieldCopy("pincode", "Pincode").label}</span>
              <span className="field__wrap">
                <MapPin size={18} className="field__icon" aria-hidden />
                <input
                  type="text"
                  value={form.pincode}
                  onChange={(event) => setField("pincode", event.target.value)}
                  placeholder={fieldCopy("pincode", "Pincode", "e.g. 248001").placeholder}
                  disabled={submitting}
                />
              </span>
            </label>
          </div>

          <label className="field">
            <span className="field__label">{fieldCopy("address", "Campus address").label} <em>*</em></span>
            <span className="field__wrap">
              <MapPin size={18} className="field__icon" aria-hidden />
              <input
                type="text"
                value={form.address}
                onChange={(event) => setField("address", event.target.value)}
                placeholder={fieldCopy("address", "Campus address", "Street, area, landmark").placeholder}
                disabled={submitting}
                required
              />
            </span>
            {fieldErrors(apiErr, "address")?.map((message, index) => (
              <span className="field__error" key={index}>{message}</span>
            ))}
          </label>

          <div className="row-2">
            <label className="field">
              <span className="field__label">{fieldCopy("school_phone", `${isBoardingSchool ? "School" : "College"} phone`).label}</span>
              <span className="field__wrap">
                <Phone size={18} className="field__icon" aria-hidden />
                <input
                  type="tel"
                  value={form.school_phone}
                  onChange={(event) => setField("school_phone", event.target.value)}
                  placeholder={fieldCopy("school_phone", "Institution phone", "+91 135 123 4567").placeholder}
                  disabled={submitting}
                />
              </span>
            </label>
            <label className="field">
              <span className="field__label">{fieldCopy("school_email", `${isBoardingSchool ? "School" : "College"} email`).label}</span>
              <span className="field__wrap">
                <Mail size={18} className="field__icon" aria-hidden />
                <input
                  type="email"
                  value={form.school_email}
                  onChange={(event) => setField("school_email", event.target.value)}
                  placeholder={fieldCopy("school_email", "Institution email", "admissions@school.edu.in").placeholder}
                  disabled={submitting}
                />
              </span>
            </label>
          </div>

          <label className="field">
            <span className="field__label">{fieldCopy("established_year", "Established year").label}</span>
            <span className="field__wrap">
              <GraduationCap size={18} className="field__icon" aria-hidden />
              <input
                type="number"
                min={1800}
                max={2100}
                value={form.established_year}
                onChange={(event) => setField("established_year", event.target.value)}
                placeholder={fieldCopy("established_year", "Established year", "e.g. 1985").placeholder}
                disabled={submitting}
              />
            </span>
          </label>

          {isBoardingSchool && <fieldset className="school-signup__choices">
            <legend>{fieldCopy("boards", "Education boards offered").label}</legend>
            <div className="school-signup__chips">
              {boards.map((board) => (
                <label className="school-signup__chip" key={board.board_id}>
                  <input
                    type="checkbox"
                    checked={selectedBoards.includes(board.board_id)}
                    onChange={() =>
                      toggle(selectedBoards, setSelectedBoards, board.board_id)
                    }
                    disabled={submitting}
                  />
                  <span>{board.board_name}</span>
                </label>
              ))}
              {boards.length === 0 && <p className="empty-state">Boards could not be loaded.</p>}
            </div>
          </fieldset>}

          {isBoardingSchool && <fieldset className="school-signup__choices">
            <legend>{fieldCopy("school_types", "School types").label}</legend>
            <div className="school-signup__chips">
              {schoolTypes.map((type) => (
                <label className="school-signup__chip" key={type.school_type_id}>
                  <input
                    type="checkbox"
                    checked={selectedTypes.includes(type.school_type_id)}
                    onChange={() =>
                      toggle(selectedTypes, setSelectedTypes, type.school_type_id)
                    }
                    disabled={submitting}
                  />
                  <span>{type.type_name}</span>
                </label>
              ))}
              {schoolTypes.length === 0 && (
                <p className="empty-state">School types could not be loaded.</p>
              )}
            </div>
          </fieldset>}

          <hr className="school-signup__divider" />

          <div className="row-2">
            <label className="field">
              <span className="field__label">{fieldCopy("contact_full_name", "Administrator contact").label} <em>*</em></span>
              <span className="field__wrap">
                <UserRound size={18} className="field__icon" aria-hidden />
                <input
                  type="text"
                  value={form.contact_full_name}
                  onChange={(event) => setField("contact_full_name", event.target.value)}
                  placeholder={fieldCopy("contact_full_name", "Administrator contact", "e.g. Rakesh Menon").placeholder}
                  disabled={submitting}
                  required
                />
              </span>
              {fieldErrors(apiErr, "contact_full_name")?.map((message, index) => (
                <span className="field__error" key={index}>{message}</span>
              ))}
            </label>
            <label className="field">
              <span className="field__label">{fieldCopy("designation", "Designation").label}</span>
              <span className="field__wrap">
                <AtSign size={18} className="field__icon" aria-hidden />
                <input
                  type="text"
                  value={form.designation}
                  onChange={(event) => setField("designation", event.target.value)}
                  placeholder={fieldCopy("designation", "Designation", "Principal, Admissions Officer").placeholder}
                  disabled={submitting}
                />
              </span>
            </label>
          </div>

          <div className="row-2">
            <label className="field">
              <span className="field__label">{fieldCopy("username", "Login username").label} <em>*</em></span>
              <span className="field__wrap">
                <UserRound size={18} className="field__icon" aria-hidden />
                <input
                  type="text"
                  autoComplete="username"
                  value={form.username}
                  onChange={(event) => setField("username", event.target.value)}
                  placeholder={fieldCopy("username", "Login username", "e.g. doonpublic_admin").placeholder}
                  disabled={submitting}
                  required
                />
              </span>
              {fieldErrors(apiErr, "username")?.map((message, index) => (
                <span className="field__error" key={index}>{message}</span>
              ))}
            </label>
            <label className="field">
              <span className="field__label">{fieldCopy("phone", "Login phone").label} <em>*</em></span>
              <span className="field__wrap">
                <Phone size={18} className="field__icon" aria-hidden />
                <input
                  type="tel"
                  autoComplete="tel"
                  value={form.phone}
                  onChange={(event) => setField("phone", event.target.value)}
                  placeholder={fieldCopy("phone", "Login phone", "+91 98765 43210").placeholder}
                  disabled={submitting}
                  required
                />
              </span>
              {fieldErrors(apiErr, "phone")?.map((message, index) => (
                <span className="field__error" key={index}>{message}</span>
              ))}
            </label>
          </div>

          <label className="field">
            <span className="field__label">{fieldCopy("email", "Login email").label} <em>*</em></span>
            <span className="field__wrap">
              <Mail size={18} className="field__icon" aria-hidden />
              <input
                type="email"
                autoComplete="email"
                value={form.email}
                onChange={(event) => setField("email", event.target.value)}
                placeholder={fieldCopy("email", "Login email", "admissions@school.edu.in").placeholder}
                disabled={submitting}
                required
              />
            </span>
            {fieldErrors(apiErr, "email")?.map((message, index) => (
              <span className="field__error" key={index}>{message}</span>
            ))}
          </label>

          <div className="row-2">
            <label className="field">
              <span className="field__label">{fieldCopy("password", "Password").label} <em>*</em></span>
              <span className="field__wrap">
                <ShieldCheck size={18} className="field__icon" aria-hidden />
                <input
                  type="password"
                  autoComplete="new-password"
                  value={form.password}
                  onChange={(event) => setField("password", event.target.value)}
                  placeholder={fieldCopy("password", "Password", "At least 8 characters").placeholder}
                  disabled={submitting}
                  required
                />
              </span>
              {fieldErrors(apiErr, "password")?.map((message, index) => (
                <span className="field__error" key={index}>{message}</span>
              ))}
            </label>
            <label className="field">
              <span className="field__label">{fieldCopy("password_confirm", "Confirm password").label} <em>*</em></span>
              <span className="field__wrap">
                <ShieldCheck size={18} className="field__icon" aria-hidden />
                <input
                  type="password"
                  autoComplete="new-password"
                  value={form.password_confirm}
                  onChange={(event) => setField("password_confirm", event.target.value)}
                  placeholder={fieldCopy("password_confirm", "Confirm password", "Repeat the password").placeholder}
                  disabled={submitting}
                  required
                />
              </span>
              {fieldErrors(apiErr, "password_confirm")?.map((message, index) => (
                <span className="field__error" key={index}>{message}</span>
              ))}
            </label>
          </div>

          <TurnstileWidget onToken={setTurnstileToken} />

          <button type="submit" className="primary-button" disabled={submitting}>
            <ShieldCheck size={16} />
            {submitting ? "Submitting registration…" : cmsForm?.submit_label || `Register ${institutionLabel} for verification`}
          </button>

          <p className="account-card__hint">
            Already registered? <Link href="/login">Log in to your dashboard</Link>.
            Looking for a parent account? <Link href="/signup">Sign up as a parent</Link>.
          </p>
        </form>
      </section>
    </main>
  );
}
