"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { BadgeCheck, Loader2, ShieldX } from "lucide-react";
import { authBlob, dashboards, reviews as reviewApi, schoolClaims, setSchoolVerification, type ReviewListItem, type SchoolClaimRecord } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  DashboardPanel,
  DashboardShell,
  DashboardState,
  EmptyTableRow,
  StatCard,
  useDashboardData,
} from "@/components/dashboard/DashboardShell";

export default function AdminDashboardPage() {
  const { data, loading, error, reload } = useDashboardData(dashboards.admin);
  const { user } = useAuth();
  const [busySchool, setBusySchool] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [pendingReviews, setPendingReviews] = useState<ReviewListItem[]>([]);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [busyReview, setBusyReview] = useState<string | null>(null);
  const [claims, setClaims] = useState<SchoolClaimRecord[]>([]);
  const [claimError, setClaimError] = useState<string | null>(null);
  const [busyClaim, setBusyClaim] = useState<string | null>(null);

  async function loadClaims() {
    setClaimError(null);
    try {
      const result = await schoolClaims.list();
      setClaims(Array.isArray(result) ? result : result.results);
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "Claim requests could not be loaded.");
    }
  }

  async function decideClaim(claimId: string, decision: "approve" | "reject") {
    setBusyClaim(claimId);
    setClaimError(null);
    try {
      if (decision === "approve") await schoolClaims.approve(claimId);
      else {
        const reason = window.prompt("Enter the mandatory reason for rejecting this claim:")?.trim();
        if (!reason) return;
        await schoolClaims.reject(claimId, reason);
      }
      await loadClaims();
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "Claim decision failed.");
    } finally {
      setBusyClaim(null);
    }
  }

  async function reviewClaim(claimId: string, action: "review" | "information") {
    const note = action === "information"
      ? window.prompt("What additional documents or information are required?")?.trim()
      : "";
    if (action === "information" && !note) return;
    setBusyClaim(claimId);
    setClaimError(null);
    try {
      if (action === "review") await schoolClaims.markUnderReview(claimId);
      else await schoolClaims.requestInformation(claimId, note || "");
      await loadClaims();
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "Claim status update failed.");
    } finally {
      setBusyClaim(null);
    }
  }

  async function revokeClaim(claimId: string) {
    const reason = window.prompt("Enter the reason for revoking ownership:")?.trim();
    if (!reason) return;
    setBusyClaim(claimId);
    setClaimError(null);
    try {
      await schoolClaims.revoke(claimId, reason);
      await loadClaims();
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "Ownership revocation failed.");
    } finally {
      setBusyClaim(null);
    }
  }

  async function updateOwnershipAccess(claimId: string, action: "suspend" | "reinstate") {
    const note = action === "suspend"
      ? window.prompt("Enter the mandatory reason for suspending this school administrator:")?.trim()
      : window.prompt("Enter an optional reactivation note:")?.trim() || "";
    if (action === "suspend" && !note) return;
    setBusyClaim(claimId);
    setClaimError(null);
    try {
      if (action === "suspend") await schoolClaims.suspendOwnership(claimId, note || "");
      else await schoolClaims.reinstateOwnership(claimId, note);
      await loadClaims();
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "School administrator access could not be updated.");
    } finally {
      setBusyClaim(null);
    }
  }

  async function verifyClaimContact(claimId: string, contact: "email" | "mobile") {
    const note = window.prompt(`Record how the applicant's ${contact} was verified:`)?.trim();
    if (!note) return;
    setBusyClaim(claimId);
    setClaimError(null);
    try {
      await schoolClaims.verifyContact(claimId, contact, note);
      await loadClaims();
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "Contact verification failed.");
    } finally {
      setBusyClaim(null);
    }
  }

  async function addClaimInternalNote(claimId: string) {
    const note = window.prompt("Add an internal review note:")?.trim();
    if (!note) return;
    setBusyClaim(claimId);
    setClaimError(null);
    try {
      await schoolClaims.addInternalNote(claimId, note);
      await loadClaims();
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "Internal note could not be saved.");
    } finally {
      setBusyClaim(null);
    }
  }

  async function downloadClaimDocument(documentId: string, filename: string) {
    try {
      const file = await authBlob(`/schools/claims/documents/${documentId}/`);
      const url = URL.createObjectURL(file);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 30_000);
    } catch (reason) {
      setClaimError(reason instanceof Error ? reason.message : "Document could not be opened.");
    }
  }

  async function loadPendingReviews() {
    setReviewError(null);
    try {
      const page = await reviewApi.moderationQueue();
      setPendingReviews(page.results);
    } catch (reason) {
      setReviewError(reason instanceof Error ? reason.message : "Reviews could not be loaded.");
    }
  }

  useEffect(() => {
    if (user?.role === "SUPER_ADMIN" || user?.role === "STAFF_ADMIN") {
      void loadPendingReviews();
      void loadClaims();
    }
  }, [user?.role]);

  async function decideReview(reviewId: string, decision: "approve" | "reject") {
    setBusyReview(reviewId);
    setReviewError(null);
    try {
      await reviewApi.moderate(reviewId, decision);
      setPendingReviews((current) => current.filter((review) => review.review_id !== reviewId));
    } catch (reason) {
      setReviewError(reason instanceof Error ? reason.message : "The review decision failed.");
    } finally {
      setBusyReview(null);
    }
  }

  async function decide(schoolId: string, schoolName: string, approve: boolean) {
    setBusySchool(schoolId);
    setActionError(null);
    try {
      await setSchoolVerification(
        schoolId,
        approve ? "VERIFIED" : "UNVERIFIED",
        approve
          ? `Verified by admin from the dashboard (${schoolName}).`
          : `Rejected by admin from the dashboard (${schoolName}).`,
      );
      reload();
    } catch (reason) {
      setActionError(
        reason instanceof Error ? reason.message : "The verification update failed.",
      );
    } finally {
      setBusySchool(null);
    }
  }

  return (
    <DashboardShell
      roles={["SUPER_ADMIN", "STAFF_ADMIN"]}
      eyebrow="ADMIN DASHBOARD"
      title="Platform overview"
      subtitle="Schools, users, enquiries and reviews across AdmissionTeam."
    >
      <DashboardState loading={loading} error={error} onRetry={reload} />

      {data && (
        <>
          <div className="dash-stats">
            <StatCard
              label="Unique institutions"
              value={data.institutions.total}
              hint={`${data.institutions.school_records} school records · ${data.institutions.college_records} college records`}
              accent="blue"
            />
            <StatCard label="Boarding schools" value={data.institutions.boarding_schools} />
            <StatCard label="Engineering colleges" value={data.institutions.engineering_colleges} />
            <StatCard label="Management colleges" value={data.institutions.management_colleges} />
            <StatCard label="Unclassified" value={data.institutions.unclassified} hint="No directory category assigned" accent="orange" />
            <StatCard label="Multi-category" value={data.institutions.multi_category} hint="Category totals can overlap" />
            <StatCard label="Shared School/College IDs" value={data.institutions.cross_model_duplicates} hint="Counted once in the unique total" />
            <StatCard
              label="Awaiting verification"
              value={data.institutions.pending}
              hint="Unique school and college records"
              accent="orange"
            />
            <StatCard label="Verified institutions" value={data.institutions.verified} accent="green" />
            <StatCard label="Cities covered" value={data.coverage.cities_covered} />
            <StatCard
              label="Users"
              value={data.users.total}
              hint={`${data.users.new_this_month} joined this month`}
            />
            <StatCard
              label="Enquiries"
              value={data.enquiries.total}
              hint={`${data.enquiries.this_month} this month`}
            />
            <StatCard
              label="Reviews"
              value={data.reviews.total}
              hint={`${data.reviews.by_status.PENDING ?? 0} pending moderation`}
            />
          <StatCard
            label="Counselling requests"
            value={data.counselling.total}
            hint={`${data.counselling.new} new`}
            accent="orange"
          />
          <StatCard label="Missing logos" value={data.data_quality.missing_logo} hint="Boarding schools without a logo" accent="orange" />
          <StatCard label="Missing covers" value={data.data_quality.missing_cover} hint="Boarding schools without a campus photograph" />
          <StatCard label="Missing boards" value={data.data_quality.missing_board} hint="No education board" />
          <StatCard label="Unpublished fees" value={data.data_quality.missing_published_fees} hint="No published fee structure" />
        </div>

        <DashboardPanel title="Institution Management → School and College Claims" subtitle={`${claims.length} total requests`}>
          {claimError && <div className="form-error" role="alert">{claimError}</div>}
          {claims.length === 0 ? (
            <p className="dashboard-empty">No institution claim requests.</p>
          ) : (
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead><tr><th>Institution</th><th>Applicant and contacts</th><th>Verification</th><th>Documents</th><th>Status</th><th>Submitted</th><th>Actions</th></tr></thead>
                <tbody>
                  {claims.map((claim) => (
                    <tr key={claim.claim_id}>
                      <td>
                        <strong>{claim.school_name_detail || claim.school_name}</strong><br />
                        <small>{claim.institution_type === "COLLEGE" ? "College" : "School"}</small><br />
                        <small>{claim.institution_category?.replaceAll("_", " ")}</small><br />
                        {claim.school && <Link href={`/dashboard/admin/schools/${claim.school}/`}>Review school profile</Link>}
                      </td>
                      <td>{claim.applicant_full_name} · {claim.designation}<br /><small>{claim.official_email} · {claim.mobile_number}</small></td>
                      <td>
                        Email {claim.email_verified ? "verified" : "not verified"}<br />
                        Phone {claim.mobile_verified ? "verified" : "not verified"}
                        {user?.role === "SUPER_ADMIN" && <>
                          {!claim.email_verified && <button className="detail-button" type="button" disabled={busyClaim === claim.claim_id} onClick={() => verifyClaimContact(claim.claim_id, "email")}>Verify email</button>}
                          {!claim.mobile_verified && <button className="detail-button" type="button" disabled={busyClaim === claim.claim_id} onClick={() => verifyClaimContact(claim.claim_id, "mobile")}>Verify phone</button>}
                        </>}
                      </td>
                      <td>
                        {claim.documents.map((document) => (
                          <button
                            key={document.document_id}
                            className="detail-button"
                            type="button"
                            onClick={() => void downloadClaimDocument(document.document_id, document.original_name)}
                          >
                            {document.document_type === "AUTHORIZATION" ? "Authorization" : "Supporting"}: {document.original_name}
                          </button>
                        ))}
                      </td>
                      <td>{claim.status.replaceAll("_", " ")}</td>
                      <td>{new Date(claim.submitted_at).toLocaleDateString("en-IN")}</td>
                      <td>
                        {claim.audit_history.length > 0 && (
                          <details>
                            <summary>History ({claim.audit_history.length})</summary>
                            {claim.audit_history.map((event, index) => (
                              <p key={`${event.action}-${event.created_at}-${index}`}>
                                <strong>{event.action.replaceAll("_", " ")}</strong> · {event.actor} · {new Date(event.created_at).toLocaleString("en-IN")}
                                {event.note && <><br />{event.note}</>}
                              </p>
                            ))}
                          </details>
                        )}
                        {user?.role === "SUPER_ADMIN" && (
                          <button className="detail-button" type="button" disabled={busyClaim === claim.claim_id} onClick={() => addClaimInternalNote(claim.claim_id)}>Add internal note</button>
                        )}
                        {user?.role === "SUPER_ADMIN" && claim.status === "APPROVED" && (
                          <>
                            {claim.ownership_suspended ? (
                              <button className="detail-button" type="button" disabled={busyClaim === claim.claim_id} onClick={() => updateOwnershipAccess(claim.claim_id, "reinstate")}>Reactivate administrator</button>
                            ) : (
                              <button className="detail-button danger" type="button" disabled={busyClaim === claim.claim_id} onClick={() => updateOwnershipAccess(claim.claim_id, "suspend")}>Suspend administrator</button>
                            )}
                            {claim.ownership_suspended && <p>Suspension reason: {claim.suspension_reason}</p>}
                            <button className="detail-button danger" type="button" disabled={busyClaim === claim.claim_id} onClick={() => revokeClaim(claim.claim_id)}>Revoke ownership</button>
                          </>
                        )}
                        {user?.role === "SUPER_ADMIN" && !["APPROVED", "REJECTED", "REVOKED"].includes(claim.status) && <>
                          <button className="detail-button" type="button" disabled={busyClaim === claim.claim_id} onClick={() => reviewClaim(claim.claim_id, "review")}>Mark under review</button>
                          <button className="detail-button" type="button" disabled={busyClaim === claim.claim_id} onClick={() => reviewClaim(claim.claim_id, "information")}>Request information</button>
                          <button className="detail-button" type="button" disabled={busyClaim === claim.claim_id} onClick={() => decideClaim(claim.claim_id, "approve")}>Approve</button>
                          <button className="detail-button danger" type="button" disabled={busyClaim === claim.claim_id} onClick={() => decideClaim(claim.claim_id, "reject")}>Reject</button>
                        </>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </DashboardPanel>

        <DashboardPanel title="Schools by type" subtitle="Each school can belong to more than one type.">
          <div className="sa-bars">
            {data.school_types.map((row) => (
              <div key={row.type_name}>
                <span>{row.type_name}</span>
                <div>
                  <i style={{ width: `${Math.max(6, (row.total / Math.max(1, data.schools.total)) * 100)}%` }} />
                </div>
                <strong>{row.total}</strong>
              </div>
            ))}
          </div>
        </DashboardPanel>

        <DashboardPanel title="Data quality" subtitle="Missing information is not treated as unavailable. Open the school and fill it in.">
          <div className="dash-pills">
            <span className="dash-pill">Missing description <strong>{data.data_quality.missing_about}</strong></span>
            <span className="dash-pill">Missing contact <strong>{data.data_quality.missing_contact}</strong></span>
            <span className="dash-pill">Missing locality <strong>{data.data_quality.missing_locality}</strong></span>
            <span className="dash-pill">Unverified <strong>{data.data_quality.unverified}</strong></span>
          </div>
        </DashboardPanel>

        {user?.role === "SUPER_ADMIN" && (
          <DashboardPanel
            title="Pending school reviews"
            subtitle="Review content is immutable. Accept or reject only the moderation status."
          >
            {reviewError && <p className="dash-state dash-state--error" role="alert">{reviewError}</p>}
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr><th>School</th><th>Reviewer</th><th>Rating</th><th>Review</th><th>Decision</th></tr>
                </thead>
                <tbody>
                  {pendingReviews.length === 0 && (
                    <EmptyTableRow colSpan={5} message="No pending reviews." />
                  )}
                  {pendingReviews.map((review) => (
                    <tr key={review.review_id}>
                      <td>{review.school_name}</td>
                      <td>{review.author_name}</td>
                      <td>{review.rating} / 5</td>
                      <td>
                        {review.title && <strong>{review.title}<br /></strong>}
                        {review.body || "—"}
                      </td>
                      <td className="dash-table__actions">
                        <button
                          className="dash-action dash-action--approve"
                          type="button"
                          disabled={busyReview === review.review_id}
                          onClick={() => void decideReview(review.review_id, "approve")}
                        >
                          {busyReview === review.review_id
                            ? <Loader2 size={14} className="spin" aria-hidden />
                            : <BadgeCheck size={14} aria-hidden />}
                          Accept
                        </button>
                        <button
                          className="dash-action dash-action--reject"
                          type="button"
                          disabled={busyReview === review.review_id}
                          onClick={() => void decideReview(review.review_id, "reject")}
                        >
                          <ShieldX size={14} aria-hidden />
                          Reject
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DashboardPanel>
        )}

        <DashboardPanel title="Recently updated schools" subtitle="Latest profile activity across the platform.">
          <div className="dash-table-wrap">
            <table className="dash-table">
              <thead>
                <tr><th>School</th><th>City</th><th>Status</th></tr>
              </thead>
              <tbody>
                {data.recent_schools.map((school) => (
                  <tr key={school.school_id}>
                    <td>{school.school_name}<span className="sa-muted">{school.school_code}</span></td>
                    <td>{school.city_name}</td>
                    <td>{school.verification_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </DashboardPanel>

          <DashboardPanel title="Users by role" subtitle="Who is on the platform.">
            <div className="dash-pills">
              <span className="dash-pill">
                Parents <strong>{data.users.parents}</strong>
              </span>
              <span className="dash-pill">
                School admins <strong>{data.users.school_admins}</strong>
              </span>
              <span className="dash-pill">
                Staff admins <strong>{data.users.staff_admins}</strong>
              </span>
              <span className="dash-pill">
                Super admins <strong>{data.users.super_admins}</strong>
              </span>
            </div>
          </DashboardPanel>

          <DashboardPanel
            title="Schools awaiting verification"
            subtitle="Review unverified imports and pending applications. Publishing also requires verified source facts."
          >
            {actionError && (
              <p className="dash-state dash-state--error" role="alert">
                {actionError}
              </p>
            )}
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr>
                    <th>School</th>
                    <th>Code</th>
                    <th>Location</th>
                    <th>Status</th>
                    <th>Added</th>
                    <th>Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {data.pending_schools.length === 0 && (
                    <EmptyTableRow colSpan={6} message="Nothing to review." />
                  )}
                  {data.pending_schools.map((school) => (
                    <tr key={school.school_id}>
                      <td>
                        <Link href={`/dashboard/admin/schools/${school.school_id}/`}>
                          {school.school_name}
                        </Link>
                      </td>
                      <td>{school.school_code}</td>
                      <td>
                        {[school.city_name, school.state_name].filter(Boolean).join(", ")}
                      </td>
                      <td>{school.verification_status === "UNVERIFIED" ? "Unverified" : "Pending"}</td>
                      <td>{new Date(school.created_at).toLocaleDateString("en-IN")}</td>
                      <td className="dash-table__actions">
                        <button
                          className="dash-action dash-action--approve"
                          type="button"
                          disabled={busySchool === school.school_id}
                          onClick={() => decide(school.school_id, school.school_name, true)}
                        >
                          {busySchool === school.school_id ? (
                            <Loader2 size={14} className="spin" aria-hidden />
                          ) : (
                            <BadgeCheck size={14} aria-hidden />
                          )}
                          {school.verification_status === "UNVERIFIED" ? "Verify" : "Approve"}
                        </button>
                        {school.verification_status === "PENDING" && (
                          <button
                            className="dash-action dash-action--reject"
                            type="button"
                            disabled={busySchool === school.school_id}
                            onClick={() => decide(school.school_id, school.school_name, false)}
                          >
                            <ShieldX size={14} aria-hidden />
                            Reject
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DashboardPanel>

          <DashboardPanel title="Recent enquiries" subtitle="Latest requests from families.">
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr>
                    <th>Reference</th>
                    <th>School</th>
                    <th>Parent</th>
                    <th>Status</th>
                    <th>Received</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_enquiries.length === 0 && (
                    <EmptyTableRow colSpan={5} message="No enquiries have been submitted yet." />
                  )}
                  {data.recent_enquiries.map((enquiry) => (
                    <tr key={enquiry.enquiry_id}>
                      <td>{enquiry.enquiry_code}</td>
                      <td>{enquiry.school_name || "—"}</td>
                      <td>{enquiry.parent_name || "—"}</td>
                      <td>
                        <span className={`dash-badge dash-badge--${enquiry.status.toLowerCase()}`}>
                          {enquiry.status}
                        </span>
                      </td>
                      <td>{new Date(enquiry.created_at).toLocaleDateString("en-IN")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DashboardPanel>
        </>
      )}
    </DashboardShell>
  );
}
