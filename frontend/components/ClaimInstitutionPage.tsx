"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft, ShieldCheck } from "lucide-react";
import { apiErrorMessage, colleges, schoolClaims, schools, type CollegeDetail, type SchoolClaimRecord, type SchoolClaimStatus, type SchoolDetail } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { publicSchoolImageUrl } from "@/lib/school-media";
import TurnstileWidget from "@/components/TurnstileWidget";

const REQUEST_IN_PROGRESS = "Your institution's claim application is currently under review. Please contact AdmissionTeam for assistance.";

export default function ClaimInstitutionPage({
  institutionId,
  institutionType,
}: {
  institutionId: string;
  institutionType: "SCHOOL" | "COLLEGE";
}) {
  const isCollege = institutionType === "COLLEGE";
  const institutionLabel = isCollege ? "college" : "school";
  const institutionTitle = isCollege ? "College" : "School";
  const router = useRouter();
  const { status: authStatus, user } = useAuth();
  const [institution, setInstitution] = useState<SchoolDetail | CollegeDetail | null>(null);
  const [claimStatus, setClaimStatus] = useState<SchoolClaimStatus>("UNCLAIMED");
  const [claim, setClaim] = useState<SchoolClaimRecord | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [authorization, setAuthorization] = useState<File | null>(null);
  const [supporting, setSupporting] = useState<File[]>([]);
  const [turnstileToken, setTurnstileToken] = useState("");

  const institutionName = institution
    ? "college_name" in institution ? institution.college_name : institution.school_name
    : "";
  const institutionLogo = institution
    ? "college_name" in institution ? institution.logo_url : institution.school_logo_url
    : "";
  const location = institution
    ? "college_name" in institution
      ? [institution.locality, institution.city_name, institution.state_name].filter(Boolean).join(", ")
      : [institution.location_detail?.location_name, institution.city_detail.city_name, institution.state_detail.state_name].filter(Boolean).join(", ")
    : "";

  useEffect(() => {
    let active = true;
    const institutionRequest = isCollege ? colleges.retrieve(institutionId) : schools.retrieve(institutionId);
    void Promise.all([institutionRequest, schoolClaims.status(institutionId, institutionType)])
      .then(([institutionData, claimData]) => {
        if (!active) return;
        setInstitution(institutionData);
        setClaimStatus(claimData.status);
      })
      .catch((reason: unknown) => {
        console.error(`Could not load the ${institutionLabel} claim journey.`, reason);
        if (active) setError(apiErrorMessage(reason));
      });
    return () => { active = false; };
  }, [institutionId, institutionType, institutionLabel, isCollege]);

  useEffect(() => {
    if (authStatus !== "authenticated") return;
    let active = true;
    void schoolClaims.mine().then((items) => {
      if (!active) return;
      const current = items.find((item) => (isCollege ? item.college : item.school) === institutionId);
      if (current) {
        setClaim(current);
        setClaimStatus(current.status);
      }
    }).catch((reason: unknown) => {
      console.error(`Could not load your ${institutionLabel} claim status.`, reason);
    });
    return () => { active = false; };
  }, [authStatus, institutionId, institutionLabel, isCollege]);

  async function register(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    const form = new FormData(event.currentTarget);
    if (process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY?.trim() && !turnstileToken) {
      setError("Complete the security check before continuing.");
      setSubmitting(false);
      return;
    }
    const fullName = String(form.get("full_name") || "");
    const payload: Parameters<typeof schoolClaims.register>[0] = {
      full_name: fullName.trim(),
      designation: String(form.get("designation") || "").trim(),
      email: String(form.get("email") || "").trim(),
      username: String(form.get("username") || "").trim(),
      phone: String(form.get("phone") || "").trim(),
      password: String(form.get("password") || ""),
      password_confirm: String(form.get("password_confirm") || ""),
      cf_turnstile_token: turnstileToken,
    };
    if (isCollege) payload.college_id = institutionId;
    else payload.school_id = institutionId;
    try {
      const result = await schoolClaims.register(payload);
      if (result.debug_code) window.sessionStorage.setItem("admissionteam.debug_otp", result.debug_code);
      router.push(
        `/verify-otp/?purpose=register&email=${encodeURIComponent(payload.email)}&next=${encodeURIComponent(`${isCollege ? `/claim/college/${institutionId}/` : `/claim/${institutionId}/`}?apply=1`)}`,
      );
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  async function submitClaim(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!authorization) {
      setError("Upload an authorization letter to continue.");
      return;
    }
    const form = new FormData(event.currentTarget);
    form.set(isCollege ? "college" : "school", institutionId);
    form.set("school_name", institutionName);
    form.set("applicant_full_name", `${user?.first_name || ""} ${user?.last_name || ""}`.trim());
    form.set("official_email", user?.email || "");
    form.set("mobile_number", user?.phone || "");
    form.set("authorization", authorization);
    supporting.forEach((file) => form.append("supporting_documents", file));
    setSubmitting(true);
    setError("");
    try {
      const submitted = await schoolClaims.create(form);
      setClaim(submitted);
      setClaimStatus("PENDING");
      setSuccess("Your application has been submitted for manual verification.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  async function submitAdditionalDocuments(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!claim) return;
    if (!supporting.length) {
      setError("Upload at least one requested supporting document.");
      return;
    }
    const form = new FormData();
    supporting.forEach((file) => form.append("supporting_documents", file));
    setSubmitting(true);
    setError("");
    try {
      const updated = await schoolClaims.additionalDocuments(claim.claim_id, form);
      setClaim(updated);
      setClaimStatus(updated.status);
      setSupporting([]);
      setSuccess("Your additional documents were submitted for review.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  const isPending = ["PENDING", "UNDER_REVIEW", "ADDITIONAL_INFORMATION_REQUIRED"].includes(claimStatus);
  const isClaimed = claimStatus === "VERIFIED" || claimStatus === "APPROVED";
  const canRegister = authStatus === "guest" && (claimStatus === "UNCLAIMED" || claimStatus === "REVOKED");
  const canApply = authStatus === "authenticated" &&
    ["PARENT", "SCHOOL_CLAIMANT"].includes(user?.role || "") &&
    ["UNCLAIMED", "REVOKED", "REJECTED"].includes(claimStatus);

  return (
    <main className="account-page">
      <Link className="account-page__back" href="/"><ArrowLeft size={16} /> Back to AdmissionTeam</Link>
      <section className="account-card account-card--wide claim-school-card">
        <aside className="account-card__intro">
          <span className="section-eyebrow">EXISTING {institutionTitle.toUpperCase()} CLAIM</span>
          <span className="account-card__intro-mark" aria-hidden="true"><ShieldCheck size={30} /></span>
          <h1>Claim this {institutionLabel} profile.</h1>
          <p>Register or sign in, verify your email, then submit documents for manual Super Admin review. Your account will not receive School Admin access before approval.</p>
        </aside>
        <div className="account-card__content">
          {institution && (
            <section className="claim-school-summary" aria-label={`Selected ${institutionLabel}`}>
              {institutionLogo && (
                <Image
                  src={isCollege ? institutionLogo : publicSchoolImageUrl(institutionLogo)}
                  alt={`${institutionName} logo`}
                  width={72}
                  height={72}
                  unoptimized
                />
              )}
              <div>
                <h2>{institutionName}</h2>
                <p>{location}</p>
                <small>Institution ID: {institutionId}</small>
                <small>Claim status: {claimStatus.replaceAll("_", " ")}</small>
              </div>
            </section>
          )}
          {error && <div className="form-error" role="alert">{error}</div>}
          {success && <div className="account-status__success" role="status">{success}</div>}
          {isPending && (
            <div className="school-claim-status" role="status">
              <strong>{REQUEST_IN_PROGRESS}</strong>
              {claim?.applicant_message && <p>AdmissionTeam: {claim.applicant_message}</p>}
              {claimStatus === "ADDITIONAL_INFORMATION_REQUIRED" && (
                <form className="account-form" onSubmit={submitAdditionalDocuments}>
                  <label className="field">
                    <span className="field__label">Requested supporting documents</span>
                    <input type="file" accept=".pdf,.jpg,.jpeg,.png" multiple onChange={(event) => setSupporting(Array.from(event.target.files || []))} />
                  </label>
                  <button className="account-submit" type="submit" disabled={submitting}>
                    {submitting ? "Uploading…" : "Submit Additional Documents"}
                  </button>
                </form>
              )}
            </div>
          )}
          {isClaimed && (
            <div className="school-claim-status" role="status">
              <strong>This school has already been claimed by an authorized representative.</strong>
              <p>If you believe you are the rightful representative, contact <a href="mailto:contact@admissionteam.com">AdmissionTeam</a>.</p>
            </div>
          )}
          {claimStatus === "REJECTED" && claim && (
            <div className="school-claim-status" role="status">
              <strong>Your previous claim was not approved.</strong>
              {claim.applicant_message && <p>Reason: {claim.applicant_message}</p>}
              <p>You may submit a new application with corrected information or additional evidence.</p>
            </div>
          )}
          {canRegister && !success && (
            <>
              <h2>Create a representative account</h2>
              <p className="field-help">This creates an account for the selected existing {institutionLabel} only. It does not create a listing or grant admin access.</p>
              <form className="account-form" onSubmit={register}>
                <div className="claim-form-grid">
                  <label className="field"><span className="field__label">Full name</span><input name="full_name" autoComplete="name" required /></label>
                  <label className="field"><span className="field__label">Official designation</span><input name="designation" placeholder="Principal, Director, authorized representative" required /></label>
                  <label className="field"><span className="field__label">Email address</span><input name="email" type="email" autoComplete="email" required /></label>
                  <label className="field"><span className="field__label">Mobile number</span><input name="phone" type="tel" autoComplete="tel" placeholder="+91…" required /></label>
                  <label className="field"><span className="field__label">Username</span><input name="username" autoComplete="username" required /></label>
                  <label className="field"><span className="field__label">Password</span><input name="password" type="password" autoComplete="new-password" minLength={8} required /></label>
                  <label className="field"><span className="field__label">Confirm password</span><input name="password_confirm" type="password" autoComplete="new-password" minLength={8} required /></label>
                </div>
                <TurnstileWidget onToken={setTurnstileToken} />
                <button className="account-submit" type="submit" disabled={submitting}>
                  {submitting ? "Creating account…" : "Register and Verify Email"}
                </button>
                <p className="field-help">Already have an AdmissionTeam account? <Link href={`/login/?next=${encodeURIComponent(`${isCollege ? `/claim/college/${institutionId}/` : `/claim/${institutionId}/`}?apply=1`)}`}>Sign in to continue</Link>.</p>
              </form>
            </>
          )}
          {canApply && user && !success && (
            <>
              <h2>Submit your ownership application</h2>
              <p className="field-help">Signed in as {user.email}. Email verified: {user.is_email_verified ? "Yes" : "No"}.</p>
              <form className="account-form" onSubmit={submitClaim}>
                <div className="claim-form-grid">
                  <label className="field"><span className="field__label">Applicant name</span><input value={`${user.first_name} ${user.last_name}`.trim()} readOnly /></label>
                  <label className="field"><span className="field__label">Official designation</span><input name="designation" required /></label>
                  <label className="field"><span className="field__label">Relationship with the {institutionLabel}</span><input name="relationship" placeholder="Principal, director, authorized representative" required /></label>
                  <label className="field"><span className="field__label">Official {institutionLabel} email</span><input value={user.email} readOnly /></label>
                  <label className="field"><span className="field__label">Contact number</span><input value={user.phone} readOnly /></label>
                  <label className="field"><span className="field__label">{institutionTitle}</span><input value={institutionName} readOnly /></label>
                </div>
                <label className="field"><span className="field__label">Additional information</span><textarea name="reason" rows={5} required /></label>
                <label className="field">
                  <span className="field__label">Authorization letter</span>
                  <input type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(event) => setAuthorization(event.target.files?.[0] || null)} required />
                </label>
                <label className="field">
                  <span className="field__label">Supporting documents</span>
                  <input type="file" accept=".pdf,.jpg,.jpeg,.png" multiple onChange={(event) => setSupporting(Array.from(event.target.files || []))} />
                </label>
                <p className="field-help">PDF, JPG or PNG. Maximum 10 MB per document. Ownership is granted only after Super Admin approval.</p>
                <button className="account-submit" type="submit" disabled={submitting}>
                  {submitting ? "Submitting…" : "Submit Claim for Review"}
                </button>
              </form>
            </>
          )}
          {authStatus === "authenticated" &&
            user?.role !== "PARENT" &&
            user?.role !== "SCHOOL_CLAIMANT" &&
            !isPending &&
            !isClaimed && (
            <div className="school-claim-status" role="status">
              <strong>Sign in with a parent or school representative account to submit an ownership claim.</strong>
              <p><Link href={`/login/?next=${encodeURIComponent(isCollege ? `/claim/college/${institutionId}/` : `/claim/${institutionId}/`)}`}>Sign in with a different account</Link>.</p>
            </div>
          )}
          {authStatus === "idle" || authStatus === "loading" ? <p>Loading account status…</p> : null}
          {authStatus === "guest" && claimStatus !== "UNCLAIMED" && !isPending && !isClaimed && (
            <p>Your claim cannot be submitted at this time. Contact AdmissionTeam for help.</p>
          )}
        </div>
      </section>
    </main>
  );
}
