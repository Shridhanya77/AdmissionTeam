"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BadgeCheck, ShieldCheck } from "lucide-react";
import { schoolClaims, type SchoolClaimStatus } from "@/lib/api";
import ManagedCmsText from "@/components/contact/ManagedCmsText";
import { SITE_EMAIL } from "@/lib/site";

export default function SchoolClaimAction({
  institutionId,
  institutionName,
  institutionType,
}: {
  institutionId: string;
  institutionName: string;
  institutionType: "SCHOOL" | "COLLEGE";
}) {
  const contentPrefix = institutionType === "COLLEGE" ? "college" : "school";
  const [status, setStatus] = useState<SchoolClaimStatus | "LOADING" | "ERROR">("LOADING");
  const [claimed, setClaimed] = useState(false);

  useEffect(() => {
    let active = true;
    void schoolClaims.status(institutionId, institutionType).then((result) => {
      if (!active) return;
      setClaimed(result.claimed);
      setStatus(result.status);
    }).catch((error: unknown) => {
      console.error("Could not load school claim status.", error);
      if (active) setStatus("ERROR");
    });
    return () => { active = false; };
  }, [institutionId, institutionType]);

  if (status === "NOT_ELIGIBLE") return null;

  if (status === "LOADING" || status === "ERROR") {
    return (
      <section className="school-claim-section is-pending" aria-live="polite">
        <ShieldCheck size={22} aria-hidden="true" />
        <div>
          <h2>{status === "LOADING" ? "Checking claim availability" : "Claim status is temporarily unavailable"}</h2>
          <p>
            {status === "LOADING"
              ? `Checking whether this ${institutionType === "COLLEGE" ? "college" : "school"} can be claimed.`
              : "Please contact AdmissionTeam for help confirming this institution's claim status."}
          </p>
        </div>
        {status === "ERROR" && (
          <a className="detail-button" href={`mailto:${SITE_EMAIL}?subject=${encodeURIComponent(`Claim assistance: ${institutionName}`)}`}>
            Contact AdmissionTeam
          </a>
        )}
      </section>
    );
  }

  if (claimed || status === "VERIFIED" || status === "APPROVED") {
    return (
      <section className="school-claim-section" aria-labelledby="school-claim-heading">
        <BadgeCheck size={22} aria-hidden="true" />
        <div>
          <h2 id="school-claim-heading">
            <ManagedCmsText
              fieldKey={`${contentPrefix}-claim-claimed`}
              fallback={`This ${institutionType === "COLLEGE" ? "college" : "school"} has already been claimed by an authorized representative.`}
              as="span"
            />
          </h2>
          <p>{institutionName} has an approved ownership record.</p>
        </div>
        <a className="detail-button" href={`mailto:${SITE_EMAIL}?subject=${encodeURIComponent(`${institutionType === "COLLEGE" ? "College" : "School"} ownership concern: ${institutionName}`)}`}>
          Contact AdmissionTeam
        </a>
      </section>
    );
  }

  if (
    status === "PENDING" ||
    status === "UNDER_REVIEW" ||
    status === "ADDITIONAL_INFORMATION_REQUIRED"
  ) {
    return (
      <section className="school-claim-section is-pending" aria-live="polite">
        <ShieldCheck size={22} aria-hidden="true" />
        <div>
          <h2>{institutionType === "COLLEGE" ? "College" : "School"} claim under review</h2>
          <p>
            <ManagedCmsText
              fieldKey={`${contentPrefix}-claim-pending`}
              fallback="Your school's claim application is currently under review. Please contact AdmissionTeam for assistance."
              as="span"
            />
          </p>
        </div>
        <a className="detail-button" href={`mailto:${SITE_EMAIL}?subject=${encodeURIComponent(`Claim assistance: ${institutionName}`)}`}>
          Contact AdmissionTeam
        </a>
      </section>
    );
  }

  return (
    <section className="school-claim-section" aria-labelledby="school-claim-heading">
      <ShieldCheck size={22} aria-hidden="true" />
      <div>
        <h2 id="school-claim-heading">
          <ManagedCmsText
            fieldKey={`${contentPrefix}-claim-heading`}
            fallback={`Are you the owner or an authorized representative of this ${institutionType === "COLLEGE" ? "college" : "school"}?`}
            as="span"
          />
        </h2>
        <p>
          <ManagedCmsText
            fieldKey={`${contentPrefix}-claim-description`}
            fallback={`Claim your ${institutionType === "COLLEGE" ? "college" : "school"}'s profile on AdmissionTeam to manage your institution's information, photographs, admission details and parent enquiries.`}
            as="span"
          />
        </p>
      </div>
      <Link className="detail-button detail-button--primary" href={institutionType === "COLLEGE" ? `/claim/college/${institutionId}/` : `/claim/${institutionId}/`}>
        <ManagedCmsText fieldKey={`${contentPrefix}-claim-button`} fallback={`Claim Your ${institutionType === "COLLEGE" ? "College" : "School"}`} as="span" />
      </Link>
    </section>
  );
}
