"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BadgeCheck, ShieldCheck } from "lucide-react";
import { schoolClaims, type SchoolClaimStatus } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function SchoolClaimAction({ schoolId, schoolName }: { schoolId: string; schoolName: string }) {
  const { status: authStatus } = useAuth();
  const [status, setStatus] = useState<SchoolClaimStatus | "LOADING">("LOADING");
  const [eligible, setEligible] = useState(false);

  useEffect(() => {
    void schoolClaims.status(schoolId).then((result) => {
      setEligible(result.eligible);
      setStatus(result.status);
    }).catch(() => setStatus("NOT_ELIGIBLE"));
  }, [schoolId, authStatus]);

  if (status === "LOADING") return null;
  if (status === "VERIFIED") {
    return (
      <div className="school-detail__claim-banner">
        <BadgeCheck size={18} />
        <div><strong>Verified School</strong><span>Institution details are verified by AdmissionTeam.</span></div>
      </div>
    );
  }
  if (!eligible) return null;

  if (["PENDING", "UNDER_REVIEW", "INFO_REQUESTED", "APPROVED", "REJECTED"].includes(status)) {
    const labels: Record<string, string> = {
      PENDING: "Pending review",
      UNDER_REVIEW: "Under review",
      INFO_REQUESTED: "Additional information requested",
      APPROVED: "Approved",
      REJECTED: "Rejected",
    };
    return (
      <Link className="detail-button" href={`/claim/${schoolId}/`}>
        <ShieldCheck size={16} /> Claim status: {labels[status]}
      </Link>
    );
  }

  return (
    <div className="school-detail__claim-banner">
      <ShieldCheck size={18} />
      <div>
        <strong>Are you the owner or authorized representative of this school?</strong>
        <span>{schoolName} is not yet verified.</span>
      </div>
      <Link
        className="detail-button"
        href={authStatus === "authenticated" ? `/claim/${schoolId}/` : `/login/?next=${encodeURIComponent(`/claim/${schoolId}/`)}`}
      >
        Claim This School
      </Link>
    </div>
  );
}
