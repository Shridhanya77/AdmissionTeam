"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { BadgeCheck, Clock3, FileText } from "lucide-react";
import {
  apiErrorMessage,
  schoolClaims,
  type SchoolClaimRecord,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { DashboardPanel, DashboardShell } from "@/components/dashboard/DashboardShell";

const CLAIM_STATUS_LABELS: Record<SchoolClaimRecord["status"], string> = {
  UNCLAIMED: "Not submitted",
  PENDING: "Pending review",
  UNDER_REVIEW: "Under review",
  ADDITIONAL_INFORMATION_REQUIRED: "Additional information requested",
  APPROVED: "Approved",
  REJECTED: "Not approved",
  REVOKED: "Revoked",
  VERIFIED: "Claimed",
  NOT_ELIGIBLE: "Not eligible",
};

export default function SchoolClaimsDashboardPage() {
  const { status, user } = useAuth();
  const [claims, setClaims] = useState<SchoolClaimRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [documents, setDocuments] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);

  const loadClaims = useCallback(async () => {
    setError("");
    try {
      setClaims(await schoolClaims.mine());
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (status === "authenticated") void loadClaims();
  }, [status, loadClaims]);

  async function submitAdditionalDocuments(claimId: string) {
    if (!documents.length) {
      setMessage("Choose at least one requested document.");
      return;
    }
    const form = new FormData();
    documents.forEach((file) => form.append("supporting_documents", file));
    setBusy(true);
    setMessage("");
    try {
      await schoolClaims.additionalDocuments(claimId, form);
      setDocuments([]);
      setMessage("Your documents were submitted for review.");
      await loadClaims();
    } catch (reason) {
      setMessage(apiErrorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardShell
      eyebrow="SCHOOL MANAGEMENT"
      title="School claim requests"
      subtitle="Track verification, submitted documents, and the Super Admin decision."
      roles={["PARENT", "SCHOOL_CLAIMANT", "SCHOOL_ADMIN"]}
    >
      <DashboardPanel title="Your claim status">
        {loading && <p className="dash-state">Loading your claims…</p>}
        {error && <p className="form-error" role="alert">{error}</p>}
        {!loading && !error && claims.length === 0 && (
          <div className="dash-empty">
            <p>You have not submitted an institution claim.</p>
            <Link href="/schools/">Find a school to claim</Link>
          </div>
        )}
        {message && <p className="claim-inline-message" role="status">{message}</p>}
        <div className="school-claim-list">
          {claims.map((claim) => (
            <article className="school-claim-card" key={claim.claim_id}>
              <header className="school-claim-card__header">
                <div>
                  <span className={`claim-status claim-status--${claim.status.toLowerCase()}`}>
                    {claim.status === "APPROVED" ? <BadgeCheck size={15} /> : <Clock3 size={15} />}
                    {CLAIM_STATUS_LABELS[claim.status]}
                  </span>
                  <h3>{claim.school_name_detail}</h3>
                </div>
                <time dateTime={claim.submitted_at}>
                  {new Date(claim.submitted_at).toLocaleDateString("en-IN")}
                </time>
              </header>
              <dl className="claim-summary-grid">
                <div><dt>Applicant</dt><dd>{claim.applicant_full_name}</dd></div>
                <div><dt>Designation</dt><dd>{claim.designation}</dd></div>
                <div><dt>Official email</dt><dd>{claim.official_email}</dd></div>
                <div><dt>Email verified</dt><dd>{claim.email_verified ? "Yes" : "No"}</dd></div>
              </dl>
              {claim.applicant_message && (
                <p className="claim-conflict-note" role="status">{claim.applicant_message}</p>
              )}
              <section className="claim-documents">
                <h4><FileText size={16} /> Submitted documents</h4>
                {claim.documents.length ? (
                  <ul>
                    {claim.documents.map((document) => (
                      <li key={document.document_id}>
                        <span>{document.document_type === "AUTHORIZATION" ? "Authorization" : "Supporting"}</span>
                        <strong>{document.original_name}</strong>
                      </li>
                    ))}
                  </ul>
                ) : <p>No documents have been uploaded.</p>}
              </section>
              {claim.status === "ADDITIONAL_INFORMATION_REQUIRED" && (
                <div className="claim-additional-document">
                  <label className="field">
                    <span className="field__label">Requested supporting documents</span>
                    <input
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png"
                      multiple
                      onChange={(event) => setDocuments(Array.from(event.target.files || []))}
                    />
                  </label>
                  <button
                    className="primary-button"
                    type="button"
                    disabled={busy}
                    onClick={() => void submitAdditionalDocuments(claim.claim_id)}
                  >
                    {busy ? "Submitting…" : "Submit additional documents"}
                  </button>
                </div>
              )}
              {claim.status === "APPROVED" && user?.role === "SCHOOL_ADMIN" && (
                <Link className="primary-button" href="/dashboard/school/">Open School Admin</Link>
              )}
              {claim.audit_history.length > 0 && (
                <details className="claim-history">
                  <summary>Request history</summary>
                  <ol>
                    {claim.audit_history.map((event, index) => (
                      <li key={`${event.action}-${event.created_at}-${index}`}>
                        <time dateTime={event.created_at}>
                          {new Date(event.created_at).toLocaleString("en-IN")}
                        </time>
                        <span>{event.action.replaceAll("_", " ")}</span>
                        {event.note && <p>{event.note}</p>}
                      </li>
                    ))}
                  </ol>
                </details>
              )}
            </article>
          ))}
        </div>
      </DashboardPanel>
    </DashboardShell>
  );
}
