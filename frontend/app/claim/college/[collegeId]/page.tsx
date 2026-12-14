"use client";

import { useParams } from "next/navigation";
import ClaimInstitutionPage from "@/components/ClaimInstitutionPage";

export default function ClaimCollegePage() {
  const { collegeId } = useParams<{ collegeId: string }>();
  return <ClaimInstitutionPage institutionId={collegeId} institutionType="COLLEGE" />;
}
