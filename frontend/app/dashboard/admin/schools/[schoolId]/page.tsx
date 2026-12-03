"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  schools,
  type SchoolDetail,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  DashboardPanel,
  DashboardShell,
  DashboardState,
} from "@/components/dashboard/DashboardShell";

function displayValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Not captured";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function feeLabel(program: {
  annual_tuition_fee?: string | null;
  total_course_fee?: string | null;
  source_fee_text?: string;
}): string {
  if (program.annual_tuition_fee) return `₹${program.annual_tuition_fee} / year`;
  if (program.total_course_fee) return `₹${program.total_course_fee} total`;
  if (program.source_fee_text) {
    return `${program.source_fee_text} (imported amount; annual or total basis is not stated)`;
  }
  return "Not captured";
}

export default function AdminSchoolPreviewPage() {
  const { schoolId } = useParams<{ schoolId: string }>();
  const { status, user } = useAuth();
  const [school, setSchool] = useState<SchoolDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (
      status !== "authenticated" ||
      !user ||
      !["STAFF_ADMIN", "SUPER_ADMIN"].includes(user.role) ||
      !schoolId
    ) {
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);
    schools.adminPreview(schoolId)
      .then((result) => {
        if (!cancelled) setSchool(result);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "The school preview could not be loaded.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [schoolId, status, user]);

  const programs = school?.college_programs ?? [];
  const college = school?.college_detail;

  return (
    <DashboardShell
      roles={["STAFF_ADMIN", "SUPER_ADMIN"]}
      eyebrow="PRIVATE REVIEW PREVIEW"
      title={school?.school_name ?? "Institution preview"}
      subtitle="Imported institution details and programs for staff review."
    >
      <p>
        <Link href="/dashboard/admin/">Back to verification queue</Link>
      </p>
      <DashboardState loading={loading} error={error} />

      {school && (
        <>
          <div className="dash-state" role="note">
            Private staff view. This record and its imported facts are unverified and are not
            publicly listed. Confirm the details against their sources before verifying.
          </div>

          <DashboardPanel
            title="Institution details"
            subtitle={`${school.institution_category_display} · ${school.verification_status}`}
          >
            <div className="dash-pills">
              <span className="dash-pill">Code <strong>{school.school_code}</strong></span>
              <span className="dash-pill">
                Location{" "}
                <strong>
                  {[school.city_detail?.city_name, school.state_detail?.state_name]
                    .filter(Boolean)
                    .join(", ") || "Not captured"}
                </strong>
              </span>
              <span className="dash-pill">
                Established <strong>{displayValue(school.established_year)}</strong>
              </span>
              <span className="dash-pill">
                Ownership <strong>{displayValue(college?.ownership_type_display ?? college?.ownership_type)}</strong>
              </span>
              <span className="dash-pill">
                Affiliation <strong>{displayValue(college?.university_affiliation)}</strong>
              </span>
              <span className="dash-pill">
                Accreditation <strong>{displayValue(college?.naac_grade_display ?? college?.naac_grade)}</strong>
              </span>
              <span className="dash-pill">
                Approvals <strong>{displayValue(college?.approval_bodies)}</strong>
              </span>
              <span className="dash-pill">
                Website{" "}
                <strong>
                  {school.website ? (
                    <a href={school.website} target="_blank" rel="noreferrer">{school.website}</a>
                  ) : "Not captured"}
                </strong>
              </span>
            </div>
            {school.about && <p>{school.about}</p>}
            <p>{school.address || "Address not captured"}</p>
            <p>
              Contact: {school.phone || "Phone not captured"} · {school.email || "Email not captured"}
            </p>
          </DashboardPanel>

          <DashboardPanel
            title={`Programs (${programs.length})`}
            subtitle="Specializations, duration, eligibility, entrance exams, and imported fees are shown for review. Verify them before publishing."
          >
            {programs.length === 0 ? (
              <p className="dash-state">No active programs are available in this record.</p>
            ) : (
              <div className="dash-table-wrap">
                <table className="dash-table">
                  <thead>
                    <tr>
                      <th>Program</th>
                      <th>Degree</th>
                      <th>Specialization</th>
                      <th>Duration</th>
                      <th>Eligibility</th>
                      <th>Entrance exams</th>
                      <th>Fees</th>
                    </tr>
                  </thead>
                  <tbody>
                    {programs.map((program) => (
                      <tr key={program.program_id}>
                        <td>{program.program_name}</td>
                        <td>{program.degree_type_display || displayValue(program.degree_type)}</td>
                        <td>
                          {(program.specializations?.length
                            ? program.specializations
                            : program.specialization ? [program.specialization] : []
                          ).join(", ") || "Not captured"}
                        </td>
                        <td>
                          {program.duration_years
                            ? `${program.duration_years} years`
                            : "Not captured"}
                        </td>
                        <td>{program.eligibility_criteria || "Not captured"}</td>
                        <td>
                          {(program.entrance_exams?.length
                            ? program.entrance_exams
                            : program.accepted_exams ? [program.accepted_exams] : []
                          ).join(", ") || "Not captured"}
                        </td>
                        <td>{feeLabel(program)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </DashboardPanel>
        </>
      )}
    </DashboardShell>
  );
}
