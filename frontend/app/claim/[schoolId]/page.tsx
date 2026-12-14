"use client";

import { useParams } from "next/navigation";
import ClaimInstitutionPage from "@/components/ClaimInstitutionPage";

export default function ClaimSchoolPage() {
  const { schoolId } = useParams<{ schoolId: string }>();
  return <ClaimInstitutionPage institutionId={schoolId} institutionType="SCHOOL" />;
}
