"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { schoolClaims, schools, apiErrorMessage, type SchoolDetail } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function ClaimSchoolPage() {
  const params = useParams<{ schoolId: string }>();
  const schoolId = params.schoolId;
  const router = useRouter();
  const { status: authStatus } = useAuth();
  const [school, setSchool] = useState<SchoolDetail | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [authorization, setAuthorization] = useState<File | null>(null);
  const [supporting, setSupporting] = useState<File[]>([]);

  useEffect(() => {
    if (authStatus === "guest") {
      router.replace(`/login/?next=${encodeURIComponent(`/claim/${schoolId}/`)}`);
      return;
    }
    if (authStatus === "authenticated") {
      void schools.retrieve(schoolId).then(setSchool).catch((reason) =>
        setError(apiErrorMessage(reason)),
      );
    }
  }, [authStatus, router, schoolId]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!authorization) {
      setError("Please upload an authorization letter.");
      return;
    }
    const form = new FormData(event.currentTarget);
    form.set("school", schoolId);
    form.set("authorization", authorization);
    supporting.forEach((file) => form.append("supporting_documents", file));
    setSubmitting(true);
    setError("");
    try {
      await schoolClaims.create(form);
      setSuccess("Your claim has been submitted and is awaiting verification.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="account-page">
      <Link className="account-page__back" href="/"><ArrowLeft size={16} /> Back to AdmissionTeam</Link>
      <section className="account-card claim-school-card">
        <aside className="account-card__intro">
          <span className="section-eyebrow">INSTITUTION OWNERSHIP</span>
          <span className="account-card__intro-mark" aria-hidden="true"><ShieldCheck size={30} /></span>
          <h1>Claim {school?.school_name || "this school"}.</h1>
          <p>Ownership is only granted after manual verification and Super Admin approval.</p>
        </aside>
        <div className="account-card__content">
          {error && <div className="form-error" role="alert">{error}</div>}
          {success && <div className="account-status__success" role="status">{success}</div>}
          {!success && (
            <form className="account-form" onSubmit={submit}>
              <div className="claim-form-grid">
                <label className="field"><span className="field__label">Applicant full name</span><input name="applicant_full_name" required /></label>
                <label className="field"><span className="field__label">Official designation</span><input name="designation" required /></label>
                <label className="field"><span className="field__label">Official email address</span><input name="official_email" type="email" required /></label>
                <label className="field"><span className="field__label">Mobile number</span><input name="mobile_number" required /></label>
                <label className="field"><span className="field__label">School name</span><input name="school_name" defaultValue={school?.school_name || ""} required /></label>
                <label className="field"><span className="field__label">Relationship with the institution</span><input name="relationship" placeholder="Principal, Director, Authorized representative" required /></label>
              </div>
              <label className="field"><span className="field__label">Reason for claiming the school</span><textarea name="reason" rows={5} required /></label>
              <label className="field">
                <span className="field__label">Authorization letter</span>
                <input type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(event) => setAuthorization(event.target.files?.[0] || null)} required />
              </label>
              <label className="field">
                <span className="field__label">Additional supporting documents</span>
                <input type="file" accept=".pdf,.jpg,.jpeg,.png" multiple onChange={(event) => setSupporting(Array.from(event.target.files || []))} />
              </label>
              <p className="field-help">PDF, JPG or PNG. Maximum 10 MB per document.</p>
              <button className="account-submit" type="submit" disabled={submitting}>
                {submitting ? "Submitting…" : "Submit Ownership Claim"}
              </button>
            </form>
          )}
        </div>
      </section>
    </main>
  );
}
