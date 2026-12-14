"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import {
  Building2,
  ClipboardCheck,
  FileText,
  FlaskConical,
  GraduationCap,
  Images,
  IndianRupee,
  LayoutDashboard,
  Loader2,
  LogOut,
  Mail,
  ShieldCheck,
  Star,
  UserRound,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import {
  apiErrorMessage,
  dashboards,
  schools,
  subscriptions,
  type CompletionSection,
  type ApplicationStatus,
  type CollegeDashboardData,
  type CollegeProfileChangeInput,
  type EnquiryStatus,
  type SchoolAdmissionResourceRecord,
  type SchoolDashboardData,
  type SchoolGradeRecord,
  type SchoolPortalUpdate,
} from "@/lib/api";
import { isValidEmailAddress, normalizePhoneNumber } from "@/lib/contact-validation";
import { useDashboardData } from "@/components/dashboard/DashboardShell";
import { usePreservedSidebarScroll } from "@/lib/use-preserved-sidebar-scroll";
import { useToast } from "@/components/ui/Toast";
import { schoolProfilePathFromSlugs, toSeoSlug } from "@/lib/seo-slugs";
import { gradeSelectOptions, gradeSelectionIds } from "@/lib/grade-labels";
import {
  FEE_STREAMS,
  feeStreamLabel,
  isSeniorSecondaryGrade,
  type FeeStreamCode,
} from "@/lib/fee-streams";
import { SITE_URL } from "@/lib/site";

const APPLICATION_STATUS_LABELS: Record<ApplicationStatus, string> = {
  SUBMITTED: "Enquiry submitted",
  RECEIVED: "Application received",
  UNDER_REVIEW: "Under review",
  DOCUMENTS_REQUIRED: "Documents required",
  INTERACTION_SCHEDULED: "Interaction scheduled",
  INTERACTION_COMPLETED: "Interaction completed",
  OFFERED: "Admission offered",
  ACCEPTED: "Admission accepted",
  REJECTED: "Admission rejected",
  WITHDRAWN: "Withdrawn",
};

const STATUS_LABELS: Record<string, string> = {
  NEW: "New",
  ASSIGNED: "Assigned",
  IN_PROGRESS: "In progress",
  CALL_BACK: "Follow-up",
  CONVERTED: "Converted",
  CLOSED_LOST: "Closed",
  SPAM: "Spam",
};

const CAMPUS_GROUPS = [
  { key: "ACADEMIC", label: "Classrooms & laboratories", hint: "Add each classroom, laboratory, or academic space." },
  { key: "SPORTS", label: "Sports", hint: "Indoor sports, outdoor sports, grounds, and courts." },
  { key: "ACCOMMODATION", label: "Hostel", hint: "Hostel capacity only. Do not record which student is in which room." },
  { key: "DINING", label: "Dining", hint: "Dining halls, seating, and meal arrangements." },
  { key: "HEALTH", label: "Healthcare", hint: "Medical room and staff availability. Do not enter private medical records." },
  { key: "SAFETY", label: "Safety", hint: "Facilities parents should know about. Do not publish internal security procedures." },
  { key: "TRANSPORT", label: "Transport", hint: "Vehicles and routes. Do not enter student assignments or driver personal details." },
  { key: "TECHNOLOGY", label: "Student services", hint: "Library, Wi-Fi, counselling, laundry, and other campus services." },
] as const;

type SectionId =
  | "overview"
  | "completion"
  | "profile"
  | "grades"
  | "facilities"
  | "fees"
  | "gallery"
  | "resources"
  | "reviews"
  | "enquiries"
  | "plans"
  | "subscription"
  | "payments"
  | "account";

const NAV: { id: SectionId; label: string; Icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Dashboard", Icon: LayoutDashboard },
  { id: "completion", label: "Profile completion", Icon: ClipboardCheck },
  { id: "profile", label: "School profile", Icon: Building2 },
  { id: "grades", label: "Grades offered", Icon: GraduationCap },
  { id: "facilities", label: "Facilities", Icon: FlaskConical },
  { id: "fees", label: "Fees & admissions", Icon: IndianRupee },
  { id: "gallery", label: "Photographs", Icon: Images },
  { id: "resources", label: "Brochure & documents", Icon: FileText },
  { id: "reviews", label: "Reviews", Icon: Star },
  { id: "enquiries", label: "Admission leads", Icon: Mail },
  { id: "plans", label: "Subscription plans", Icon: IndianRupee },
  { id: "subscription", label: "My subscription", Icon: ShieldCheck },
  { id: "payments", label: "Payment history", Icon: ClipboardCheck },
  { id: "account", label: "Account settings", Icon: UserRound },
];

const SECTION_COPY: Partial<Record<SectionId, string>> = {
  overview: "A quick view of your school profile, admissions activity, and next steps.",
  completion: "Review what is published, awaiting approval, or still missing.",
  profile: "Maintain the core information shown to parents.",
  grades: "Manage the classes your school offers and their available seats.",
  facilities: "Choose the facilities available at your school. These details help families understand your campus.",
  fees: "Propose fee updates. A Super Admin must approve them before they appear publicly.",
  gallery: "Preview and manage the logo, cover image, and school photographs.",
  resources: "Share a school brochure and make admission requirements clear.",
  reviews: "View parent feedback and track its moderation status.",
  enquiries: "Review admission enquiries and follow their progress.",
  plans: "Compare plans available to your school.",
  subscription: "Review your current subscription.",
  payments: "Review subscription payment history.",
  account: "Manage your school administrator account.",
};

function statusLabel(status: string) {
  if (status === "published") return "Published";
  if (status === "awaiting_approval") return "Awaiting approval";
  if (status === "needs_correction") return "Needs correction";
  if (status === "optional") return "Optional";
  return "Missing";
}

function SchoolAdminConsoleContent() {
  const { status, user, logout } = useAuth();
  const { data, loading, error, reload } = useDashboardData(dashboards.school);
  const pathname = usePathname();
  const router = useRouter();
  const pathParts = pathname.split("/").filter(Boolean);
  const routeSection = pathParts[2];
  const routeSubsection = pathParts[3]?.replace(/-/g, "_").toUpperCase();
  const [section, setSection] = useState<SectionId>(
    NAV.some((item) => item.id === routeSection) ? routeSection as SectionId : "overview",
  );
  const [campusGroup, setCampusGroup] = useState<string>(routeSubsection || "ACADEMIC");
  const [notice, setNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { toast } = useToast();
  const sidebarNavRef = useRef<HTMLElement | null>(null);

  usePreservedSidebarScroll(
    sidebarNavRef,
    "boardingedu:school-admin-sidebar",
    `${pathname}:${section}:${status}`,
  );

  useEffect(() => {
    const nextSection = NAV.find((item) => item.id === routeSection)?.id ?? "overview";
    setSection(nextSection);
    if (nextSection === "facilities") {
      setCampusGroup(CAMPUS_GROUPS.find((item) => item.key === routeSubsection)?.key ?? "ACADEMIC");
    }
  }, [routeSection, routeSubsection]);

  useEffect(() => {
    if (status === "guest") {
      window.location.assign("/login/?next=/dashboard/school/");
    }
  }, [status]);

  if (status !== "authenticated" || !user) {
    return (
      <main className="sa-app">
        <p className="sa-state"><Loader2 className="spin" size={18} /> Checking your session…</p>
      </main>
    );
  }

  if (user.role !== "SCHOOL_ADMIN") {
    return (
      <main className="sa-app">
        <p className="sa-state">This panel is for school administrators.</p>
      </main>
    );
  }

  async function run(action: () => Promise<void>, success: string) {
    setBusy(true);
    setFormError(null);
    setNotice(null);
    try {
      await action();
      setNotice(success);
      toast(success, "success");
      reload();
    } catch (reason) {
      const message = apiErrorMessage(reason);
      setFormError(message);
      toast(message, "danger");
    } finally {
      setBusy(false);
    }
  }

  function navigateSection(next: SectionId, group?: string) {
    setSection(next);
    if (group && next === "facilities") setCampusGroup(group);
    const path = next === "overview"
      ? "/dashboard/school/"
      : `/dashboard/school/${toSeoSlug(next)}/${group ? `${toSeoSlug(group)}/` : ""}`;
    router.push(path);
  }

  const school = data?.school;
  const publicHref = school
    ? new URL(schoolProfilePathFromSlugs({
        countrySlug: school.country_slug,
        stateSlug: school.state_slug,
        citySlug: school.city_slug,
        schoolSlug: school.slug,
        schoolName: school.school_name,
        schoolTypes: school.school_types_detail,
      }), SITE_URL).toString()
    : SITE_URL;

  return (
    <main className="sa-app">
      <aside className="sa-sidebar">
        <div className="sa-brand">
          <strong>AdmissionTeam</strong>
          <span>School admin</span>
        </div>
        <nav aria-label="School administration" ref={sidebarNavRef}>
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={section === item.id ? "is-active" : ""}
              aria-current={section === item.id ? "page" : undefined}
              onClick={() => {
                navigateSection(item.id);
                setNotice(null);
                setFormError(null);
              }}
            >
              <item.Icon size={16} aria-hidden />
              {item.label}
            </button>
          ))}
        </nav>
        <div className="sa-sidebar__foot">
          <span>{user.first_name || user.username}</span>
          <button type="button" onClick={() => logout()}>
            <LogOut size={14} aria-hidden /> Sign out
          </button>
        </div>
      </aside>

      <section className="sa-main">
        <header className="sa-top">
          <div>
            <p className="sa-kicker">{data?.academic_year || "School workspace"}</p>
            <h1>{school?.school_name ?? "Your school"}</h1>
            <p>
              {school ? `${school.city_name}, ${school.state_name}` : "Manage the information parents see."}
              {school?.school_code ? ` · ${school.school_code}` : ""}
            </p>
            {school && (school.school_image_url || school.school_logo_url || data?.photos[0]?.photo_url) && (
              <div className="sa-top__media" aria-label="School photographs">
                {(school.school_image_url || data?.photos[0]?.photo_url) && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    className="sa-top__cover"
                    src={school.school_image_url || data?.photos[0]?.photo_url}
                    alt={`${school.school_name} cover`}
                    onError={(event) => { event.currentTarget.hidden = true; }}
                  />
                )}
                {school.school_logo_url && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    className="sa-top__logo"
                    src={school.school_logo_url}
                    alt={`${school.school_name} logo`}
                    onError={(event) => { event.currentTarget.hidden = true; }}
                  />
                )}
              </div>
            )}
          </div>
          {school && (
            <div className="sa-top__meta">
              <span className={`sa-badge sa-badge--${school.verification_status.toLowerCase()}`}>
                {school.verification_status === "VERIFIED"
                  ? "Verified"
                  : school.verification_status === "PENDING"
                    ? "Awaiting approval"
                    : "Needs correction"}
              </span>
              <div className="sa-complete">
                <div
                  className="sa-complete__track"
                  role="progressbar"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={Math.max(0, Math.min(100, school.profile_completeness))}
                  aria-label="Profile completeness"
                >
                  <span style={{ width: `${Math.max(0, Math.min(100, school.profile_completeness))}%` }} />
                </div>
                <strong>{school.profile_completeness}% complete</strong>
              </div>
              {school.verification_status === "VERIFIED" && (
                <Link href={publicHref}>View public profile</Link>
              )}
            </div>
          )}
        </header>

        <nav className="sa-breadcrumbs" aria-label="Breadcrumb">
          <Link href="/">Home</Link>
          <span aria-hidden>/</span>
          <Link href="/dashboard/school/">School admin</Link>
          {school && (
            <>
              <span aria-hidden>/</span>
              <span>{school.school_name}</span>
            </>
          )}
          <span aria-hidden>/</span>
          <span aria-current="page">{NAV.find((item) => item.id === section)?.label ?? "Dashboard"}</span>
        </nav>

        {loading && <p className="sa-state"><Loader2 className="spin" size={18} /> Loading your school…</p>}
        {error && (
          <p className="sa-state sa-state--error" role="alert">
            {error} <button type="button" onClick={reload}>Try again</button>
          </p>
        )}
        {notice && <p className="sa-banner" role="status">{notice}</p>}
        {formError && <p className="sa-banner sa-banner--error" role="alert">{formError}</p>}
        {data?.school.pending_profile_change && (
          <p className="sa-banner" role="status">
            Profile changes are awaiting Super Admin approval. The approved public profile remains live until they are approved.
          </p>
        )}
        {Boolean(data?.school.pending_content_change_count) && (
          <p className="sa-banner" role="status">
            {data?.school.pending_content_change_count} school update{data?.school.pending_content_change_count === 1 ? "" : "s"} awaiting Super Admin approval. Approved public information remains visible until then.
          </p>
        )}
        {data?.school.latest_content_change?.status === "REJECTED" && (
          <p className="sa-banner sa-banner--error" role="status">
            The latest {data.school.latest_content_change.content_type.toLowerCase()} update was not approved.
            {data.school.latest_content_change.review_note
              ? ` Super Admin note: ${data.school.latest_content_change.review_note}`
              : ""}
          </p>
        )}
        {data && (
          <div className="sa-section-heading">
            <div>
              <p>School workspace</p>
              <h2>{NAV.find((item) => item.id === section)?.label ?? "Dashboard"}</h2>
              <span>{SECTION_COPY[section]}</span>
            </div>
            <span className="sa-section-step">{NAV.findIndex((item) => item.id === section) + 1} of {NAV.length} sections</span>
          </div>
        )}

        {data && section === "overview" && (
          <Overview
            data={data}
            onOpen={navigateSection}
          />
        )}
        {data && section === "completion" && (
          <CompletionCentre
            data={data}
            onOpen={navigateSection}
          />
        )}
        {data && section === "profile" && (
          <ProfileEditor data={data} busy={busy} onSave={(payload) => run(() => schools.updateMine(payload).then(() => undefined), "School profile changes sent for Super Admin approval.")} />
        )}
        {data && section === "grades" && (
          <AcademicsEditor
            data={data}
            busy={busy}
            onAddGrade={(grades, seats) => run(() => dashboards.saveGrade({ grades, seats_available: seats }).then(() => undefined), "Grade changes sent for Super Admin approval.")}
            onUpdateGrade={(id, seats) => run(() => dashboards.updateGrade(id, { seats_available: seats }).then(() => undefined), "Seat changes sent for Super Admin approval.")}
            onRemoveGrade={(id) => {
              if (!window.confirm("Remove this grade from the school?")) return;
              void run(() => dashboards.removeGrade(id).then(() => undefined), "Grade removal sent for Super Admin approval.");
            }}
          />
        )}
        {data && section === "facilities" && (
          <FacilitiesEditor
            data={data}
            group={campusGroup}
            busy={busy}
            onGroup={(group) => navigateSection("facilities", group)}
            onSave={(payload) => run(() => dashboards.saveFacility(payload).then(() => undefined), "Facility changes sent for Super Admin approval.")}
          />
        )}
        {data && section === "fees" && (
          <FeesEditor
            data={data}
            busy={busy}
            onAdd={(payload) => run(() => dashboards.saveFeeItem(payload).then(() => undefined), "Fee changes sent for Super Admin approval.")}
            onAmount={(id, amount, stream) => run(() => dashboards.updateFeeItem(id, { amount, stream }).then(() => undefined), "Fee changes sent for Super Admin approval.")}
            onPublish={(id, published) => {
              const message = published
                ? "Send a fee publication request to the Super Admin for approval?"
                : "Send a fee removal request to the Super Admin for approval?";
              if (!window.confirm(message)) return;
              void run(() => dashboards.publishFees(id, published).then(() => undefined), published ? "Fee publication request sent for Super Admin approval." : "Fee removal request sent for Super Admin approval.");
            }}
          />
        )}
        {data && section === "gallery" && (
          <GalleryEditor
            data={data}
            busy={busy}
            onSaveProfile={(payload) => run(() => schools.updateMine(payload).then(() => undefined), "Logo and cover changes sent for Super Admin approval.")}
            onAddUrl={(payload) => run(() => dashboards.savePhoto(payload).then(() => undefined), "Photograph sent for Super Admin approval.")}
            onUpload={(file, category, caption) => run(() => dashboards.uploadPhoto(file, category, caption).then(() => undefined), "Photograph sent for Super Admin approval.")}
            onRemove={(id) => {
              if (!window.confirm("Remove this photograph from the school gallery?")) return;
              void run(() => dashboards.removePhoto(id).then(() => undefined), "Photograph removal sent for Super Admin approval.");
            }}
          />
        )}
        {data && section === "resources" && (
          <AdmissionResourcesEditor
            data={data}
            busy={busy}
            onAdd={(payload) => run(() => dashboards.saveAdmissionResource(payload).then(() => undefined), "Document sent for Super Admin approval.")}
            onRemove={(id) => {
              if (!window.confirm("Remove this brochure or admission requirement?")) return;
              void run(() => dashboards.removeAdmissionResource(id).then(() => undefined), "Document removal sent for Super Admin approval.");
            }}
          />
        )}
        {data && section === "reviews" && <ReviewsEditor data={data} />}
        {data && section === "enquiries" && (
          <EnquiryBoard
            data={data}
            busy={busy}
            onUpgrade={() => navigateSection("plans")}
            onStatus={(id, next) => run(() => dashboards.updateEnquiryStatus(id, next).then(() => undefined), "Enquiry status updated.")}
            onApplication={(id, payload) => run(() => dashboards.updateApplicationStatus(id, payload).then(() => undefined), "Parent application status updated.")}
          />
        )}
        {data && section === "plans" && (
          <PlanList onPurchased={() => { navigateSection("subscription"); reload(); }} />
        )}
        {data && (section === "subscription" || section === "payments") && (
          <SubscriptionAccount mode={section} onUpgrade={() => navigateSection("plans")} />
        )}
        {section === "account" && <AccountSettings />}
      </section>
    </main>
  );
}

function Overview({
  data,
  onOpen,
}: {
  data: SchoolDashboardData;
  onOpen: (section: SectionId, group?: string) => void;
}) {
  const [activityMonths, setActivityMonths] = useState<3 | 6 | 12>(6);
  const [monthlyActivity, setMonthlyActivity] = useState(data.monthly_activity);
  const [activityError, setActivityError] = useState<string | null>(null);
  const [activityLoading, setActivityLoading] = useState(false);

  useEffect(() => {
    if (activityMonths === 6) {
      setMonthlyActivity(data.monthly_activity);
      setActivityError(null);
      return;
    }
    let active = true;
    setActivityLoading(true);
    setMonthlyActivity([]);
    dashboards.school(activityMonths)
      .then((response) => {
        if (active) {
          setMonthlyActivity(response.monthly_activity);
          setActivityError(null);
        }
      })
      .catch((reason: unknown) => {
        if (active) setActivityError(apiErrorMessage(reason));
      })
      .finally(() => {
        if (active) setActivityLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activityMonths, data.monthly_activity]);

  const maxEnquiry = Math.max(1, ...Object.values(data.enquiry_status));
  const maxMonthlyActivity = Math.max(
    1,
    ...monthlyActivity.flatMap((month) => [month.enquiries, month.reviews]),
  );
  const tasks = data.completion.sections
    .flatMap((section) => section.items.filter((item) => item.status === "missing").map((item) => ({ ...item, section: section.key })))
    .slice(0, 6);

  return (
    <div className="sa-grid">
      <div className="sa-kpis">
        <Kpi label="Admission enquiries" value={data.stats.enquiries_total} hint={`${data.stats.enquiries_new} new`} tone="blue" />
        <Kpi label="This month" value={data.stats.enquiries_this_month} hint={`${data.stats.enquiries_converted} converted`} tone="gold" />
        <Kpi label="Classrooms recorded" value={data.metrics.classrooms} hint={`${data.metrics.laboratories} laboratories`} />
        <Kpi label="Sports facilities" value={data.metrics.sports_facilities} hint={`${data.metrics.academic_facilities} academic facilities`} />
        <Kpi label="Hostel capacity" value={data.metrics.hostel_capacity} hint="From accommodation facilities" />
        <Kpi label="Photographs" value={data.metrics.photographs} hint="School gallery" />
        <Kpi
          label="Published reviews"
          value={data.stats.reviews_published}
          hint={data.stats.average_rating === null ? "No published ratings yet" : `${data.stats.average_rating.toFixed(1)} average rating`}
        />
      </div>

      <div className="sa-split">
        <article className="sa-card">
          <header><h2>Enquiries</h2><button type="button" onClick={() => onOpen("enquiries")}>Open</button></header>
          {data.panel_access === "pending" ? (
            <p>Enquiry details open after AdmissionTeam verifies the school. You can still complete the profile now.</p>
          ) : (
            <div className="sa-bars" aria-label="Enquiries by status">
              {Object.entries(data.enquiry_status).map(([code, count]) => (
                <div key={code}>
                  <span>{STATUS_LABELS[code] ?? code}</span>
                  <div><i style={{ width: `${Math.max(4, (count / maxEnquiry) * 100)}%` }} /></div>
                  <strong>{count}</strong>
                </div>
              ))}
            </div>
          )}
        </article>
        <article className="sa-card sa-card--score">
          <header><h2>Profile completion</h2><button type="button" onClick={() => onOpen("completion")}>Review</button></header>
          <div className="sa-donut" style={{ ["--score" as string]: `${data.completion.score * 3.6}deg` }}>
            <strong>{data.completion.score}%</strong>
          </div>
          <ul className="sa-score-legend">
            <li><span>Missing</span><strong>{data.completion.summary.missing}</strong></li>
            <li><span>Awaiting approval</span><strong>{data.completion.summary.awaiting_approval}</strong></li>
            <li><span>Needs correction</span><strong>{data.completion.summary.needs_correction}</strong></li>
            <li><span>Published</span><strong>{data.completion.summary.published}</strong></li>
          </ul>
        </article>
      </div>

      <article className="sa-card sa-analytics">
        <header>
          <div>
            <h2>School activity</h2>
            <p>Enquiries and reviews recorded in the last {activityMonths} calendar months.</p>
          </div>
          <label className="sa-analytics__range">
            <span className="sr-only">Activity date range</span>
            <select
              value={activityMonths}
              onChange={(event) => {
                const months = Number(event.target.value);
                if (months === 3 || months === 6 || months === 12) setActivityMonths(months);
              }}
              aria-label="Activity date range"
            >
              <option value={3}>Last 3 months</option>
              <option value={6}>Last 6 months</option>
              <option value={12}>Last 12 months</option>
            </select>
          </label>
        </header>
        {activityLoading && <p role="status">Loading activity…</p>}
        {activityError && <p className="sa-state sa-state--error" role="alert">{activityError}</p>}
        <div className="sa-monthly-chart" role="group" aria-label="Monthly school enquiries and reviews">
          {monthlyActivity.map((month) => (
            <div className="sa-monthly-chart__month" key={month.month}>
              <div className="sa-monthly-chart__bars">
                <span
                  className="sa-monthly-chart__bar sa-monthly-chart__bar--enquiries"
                  style={{ height: `${(month.enquiries / maxMonthlyActivity) * 100}%` }}
                  title={`${month.enquiries} enquiries`}
                />
                <span
                  className="sa-monthly-chart__bar sa-monthly-chart__bar--reviews"
                  style={{ height: `${(month.reviews / maxMonthlyActivity) * 100}%` }}
                  title={`${month.reviews} reviews`}
                />
              </div>
              <small>{new Date(`${month.month}T00:00:00`).toLocaleDateString("en-IN", { month: "short" })}</small>
              <span className="sa-monthly-chart__values">
                <span>{month.enquiries} enquiries</span>
                <span>{month.reviews} reviews</span>
              </span>
            </div>
          ))}
        </div>
        <p className="sa-analytics__note">
          This view uses recorded enquiry and review data. School-profile visits are not tracked.
        </p>
      </article>

      <div className="sa-split">
        <article className="sa-card">
          <header><h2>What still needs attention</h2></header>
          {tasks.length === 0 ? <p>Required profile sections are filled in.</p> : (
            <ul className="sa-tasks">
              {tasks.map((task) => (
                <li key={`${task.section}-${task.key}`}>
                  <div>
                    <strong>{task.label}</strong>
                    <span>{task.detail}</span>
                  </div>
                  <button type="button" onClick={() => onOpen(destination(task.section), campusKey(task.section))}>Fix</button>
                </li>
              ))}
            </ul>
          )}
        </article>
        <article className="sa-card">
          <header><h2>Quick actions</h2></header>
          <div className="sa-actions">
            <button type="button" onClick={() => onOpen("profile")}>Edit school profile</button>
            <button type="button" onClick={() => onOpen("facilities", "ACADEMIC")}>Add classroom or lab</button>
            <button type="button" onClick={() => onOpen("facilities", "SPORTS")}>Add sports facility</button>
            <button type="button" onClick={() => onOpen("fees")}>Update fees</button>
            <button type="button" onClick={() => onOpen("gallery")}>Upload photographs</button>
            <button type="button" onClick={() => onOpen("facilities", "ACCOMMODATION")}>Manage hostel</button>
            <button type="button" onClick={() => onOpen("facilities", "DINING")}>Manage meals</button>
            <button type="button" onClick={() => onOpen("grades")}>Manage grades</button>
            <button type="button" onClick={() => onOpen("resources")}>Add brochure or documents</button>
            <button type="button" onClick={() => onOpen("reviews")}>Track reviews</button>
            <button type="button" onClick={() => onOpen("enquiries")}>View enquiries</button>
          </div>
        </article>
      </div>
    </div>
  );
}

function CompletionCentre({
  data,
  onOpen,
}: {
  data: SchoolDashboardData;
  onOpen: (section: SectionId, group?: string) => void;
}) {
  return (
    <div className="sa-stack">
      <article className="sa-card">
        <header>
          <h2>Profile completion & verification</h2>
        </header>
        <p>
          {data.school.verification_status === "VERIFIED"
            ? "Filled sections are on the public profile. Empty sections are missing, not marked unavailable."
            : data.school.verification_status === "PENDING"
              ? "Your changes are saved. They become public after AdmissionTeam approves the school."
              : "Finish the missing sections. The school stays off the public site until AdmissionTeam approves it."}
        </p>
      </article>
      {data.completion.sections.map((section) => (
        <SectionCard key={section.key} section={section} onOpen={onOpen} />
      ))}
    </div>
  );
}

function SectionCard({
  section,
  onOpen,
}: {
  section: CompletionSection;
  onOpen: (section: SectionId, group?: string) => void;
}) {
  return (
    <article className="sa-card">
      <header>
        <h2>{section.label}</h2>
        <span className={`sa-pill sa-pill--${section.status}`}>{section.score}% · {statusLabel(section.status)}</span>
      </header>
      <ul className="sa-check">
        {section.items.map((item) => (
          <li key={item.key} className={`is-${item.status}`}>
            <div>
              <strong>{item.label}</strong>
              <span>{item.detail}</span>
            </div>
            <em>{statusLabel(item.status)}</em>
          </li>
        ))}
      </ul>
      <button type="button" onClick={() => onOpen(destination(section.key), campusKey(section.key))}>
        Open this section
      </button>
    </article>
  );
}

function ProfileEditor({
  data,
  busy,
  onSave,
}: {
  data: SchoolDashboardData;
  busy: boolean;
  onSave: (payload: SchoolPortalUpdate) => void;
}) {
  const school = data.school;
  const [draft, setDraft] = useState({
    short_name: school.short_name,
    tagline: school.tagline,
    about: school.about,
    website: school.website,
    phone: school.phone,
    email: school.email,
    principal_name: school.principal_name,
    address: school.address,
    pincode: school.pincode,
    established_year: school.established_year ? String(school.established_year) : "",
    student_teacher_ratio:
      school.student_teacher_ratio != null
        ? String(school.student_teacher_ratio)
        : "",
    school_logo_url: school.school_logo_url,
    school_image_url: school.school_image_url,
    admission_open: school.admission_open,
    gender: school.gender,
    boards: school.boards,
    school_types: school.school_type_ids,
  });

  const [localError, setLocalError] = useState<string | null>(null);

  function save(event: FormEvent) {
    event.preventDefault();
    if (draft.email && !isValidEmailAddress(draft.email)) {
      setLocalError("Enter a valid school email address.");
      return;
    }
    const phone = draft.phone.trim() ? normalizePhoneNumber(draft.phone) : "";
    if (phone === null) {
      setLocalError("Enter the school country code followed by exactly 10 phone number digits.");
      return;
    }
    if (draft.boards.length === 0 || draft.school_types.length === 0) {
      setLocalError("Choose at least one school type and one education board.");
      return;
    }
    if (
      draft.student_teacher_ratio &&
      (!/^\d+$/.test(draft.student_teacher_ratio) ||
        Number(draft.student_teacher_ratio) < 1 ||
        Number(draft.student_teacher_ratio) > 32767)
    ) {
      setLocalError("Enter a whole-number student-teacher ratio from 1 to 32767.");
      return;
    }
    setLocalError(null);
    onSave({
      short_name: draft.short_name,
      tagline: draft.tagline,
      about: draft.about,
      website: draft.website,
      phone,
      email: draft.email.trim(),
      principal_name: draft.principal_name,
      address: draft.address,
      pincode: draft.pincode,
      established_year: draft.established_year ? Number(draft.established_year) : null,
      student_teacher_ratio: draft.student_teacher_ratio
        ? Number(draft.student_teacher_ratio)
        : null,
      school_logo_url: draft.school_logo_url,
      school_image_url: draft.school_image_url,
      admission_open: draft.admission_open,
      gender: draft.gender,
      boards: draft.boards,
      school_types: draft.school_types,
    });
  }

  return (
    <form className="sa-card sa-form" onSubmit={save}>
      <header><h2>School profile</h2></header>
      <p>School name and code stay with AdmissionTeam. Save this section before leaving it. Empty fields stay missing — they are not marked unavailable.</p>
      {localError && <p className="sa-banner sa-banner--error" role="alert">{localError}</p>}
      <div className="sa-form-grid">
        <label>Short name<input value={draft.short_name} onChange={(event) => setDraft({ ...draft, short_name: event.target.value })} /></label>
        <label>Year established<input inputMode="numeric" value={draft.established_year} onChange={(event) => setDraft({ ...draft, established_year: event.target.value })} /></label>
        <label>Students per teacher
          <input
            type="number"
            min="1"
            max="32767"
            step="1"
            value={draft.student_teacher_ratio}
            onChange={(event) => setDraft({ ...draft, student_teacher_ratio: event.target.value })}
          />
          <small>Displayed to families as N:1.</small>
        </label>
        <label className="sa-span">Tagline<input value={draft.tagline} maxLength={200} onChange={(event) => setDraft({ ...draft, tagline: event.target.value })} /></label>
        <label className="sa-span">Description<textarea rows={5} value={draft.about} onChange={(event) => setDraft({ ...draft, about: event.target.value })} /></label>
        <label>Phone<input value={draft.phone} onChange={(event) => setDraft({ ...draft, phone: event.target.value })} placeholder="+91 98765 43210" /></label>
        <label>Email<input type="email" value={draft.email} onChange={(event) => setDraft({ ...draft, email: event.target.value })} /></label>
        <label>Website<input value={draft.website} onChange={(event) => setDraft({ ...draft, website: event.target.value })} /></label>
        <label>Principal<input value={draft.principal_name} onChange={(event) => setDraft({ ...draft, principal_name: event.target.value })} /></label>
        <label className="sa-span">Address<input value={draft.address} onChange={(event) => setDraft({ ...draft, address: event.target.value })} /></label>
        <label>Postal code<input value={draft.pincode} onChange={(event) => setDraft({ ...draft, pincode: event.target.value })} /></label>
        <label>Admissions
          <select value={draft.admission_open ? "open" : "closed"} onChange={(event) => setDraft({ ...draft, admission_open: event.target.value === "open" })}>
            <option value="open">Open</option>
            <option value="closed">Closed</option>
          </select>
        </label>
        <fieldset className="sa-span">
          <legend>Gender</legend>
          {[["COED", "Co-ed"], ["BOYS", "Boys"], ["GIRLS", "Girls"]].map(([value, label]) => (
            <label key={value} className="sa-checkline">
              <input type="radio" name="gender" checked={draft.gender === value} onChange={() => setDraft({ ...draft, gender: value })} />
              {label}
            </label>
          ))}
        </fieldset>
        <fieldset>
          <legend>School type</legend>
          {data.catalog.school_types.map((item) => (
            <label key={item.school_type_id} className="sa-checkline">
              <input
                type="checkbox"
                checked={draft.school_types.includes(item.school_type_id)}
                onChange={() => setDraft({
                  ...draft,
                  school_types: toggle(draft.school_types, item.school_type_id),
                })}
              />
              {item.type_name}
            </label>
          ))}
        </fieldset>
        <fieldset>
          <legend>Education boards</legend>
          {data.catalog.boards.map((item) => (
            <label key={item.board_id} className="sa-checkline">
              <input
                type="checkbox"
                checked={draft.boards.includes(item.board_id)}
                onChange={() => setDraft({ ...draft, boards: toggle(draft.boards, item.board_id) })}
              />
              {item.board_name}
            </label>
          ))}
        </fieldset>
      </div>
      <button className="sa-primary" type="submit" disabled={busy}>Save profile</button>
    </form>
  );
}

function AcademicsEditor({
  data,
  busy,
  onAddGrade,
  onUpdateGrade,
  onRemoveGrade,
}: {
  data: SchoolDashboardData;
  busy: boolean;
  onAddGrade: (grades: string[], seats: number | null) => void;
  onUpdateGrade: (id: string, seats: number | null) => void;
  onRemoveGrade: (id: string) => void;
}) {
  const gradeOptions = gradeSelectOptions(data.catalog.grades);
  const [grade, setGrade] = useState(gradeOptions[0]?.grade_id ?? "");
  const [seats, setSeats] = useState("");
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [rowError, setRowError] = useState<string | null>(null);
  const offered = new Set(data.grades.map((row) => row.grade));
  const gradesToAdd = gradeSelectionIds(data.catalog.grades, grade).filter(
    (gradeId) => !offered.has(gradeId),
  );

  function draftFor(row: SchoolGradeRecord) {
    return drafts[row.school_grade_id] ?? (row.seats_available === null ? "" : String(row.seats_available));
  }

  function commitSeats(row: SchoolGradeRecord) {
    const raw = draftFor(row).trim();
    if (raw === "") {
      setRowError(null);
      onUpdateGrade(row.school_grade_id, null);
      return;
    }
    const value = Number(raw);
    if (!Number.isInteger(value) || value < 0) {
      setRowError("Seats must be a whole number of 0 or more. Leave the field blank if they are not decided yet.");
      return;
    }
    setRowError(null);
    onUpdateGrade(row.school_grade_id, value);
  }

  return (
    <div className="sa-stack">
      <article className="sa-card">
        <header><h2>Grades offered</h2></header>
        <p>Seats are the intake for each class. Leave a seat count blank if it is not decided yet, then save the row.</p>
        <form
          className="sa-inline"
          onSubmit={(event) => {
            event.preventDefault();
            if (!gradesToAdd.length) return;
            onAddGrade(gradesToAdd, seats ? Number(seats) : null);
            setSeats("");
          }}
        >
          <select value={grade} onChange={(event) => setGrade(event.target.value)}>
            {gradeOptions.map((item) => (
              <option key={item.grade_id} value={item.grade_id}>{item.grade_name}</option>
            ))}
          </select>
          <input inputMode="numeric" placeholder="Seats" value={seats} onChange={(event) => setSeats(event.target.value)} />
          <button className="sa-primary" type="submit" disabled={busy || !gradesToAdd.length}>Add grade</button>
        </form>
        {rowError && <p className="sa-banner sa-banner--error" role="alert">{rowError}</p>}
        <table className="sa-table">
          <thead><tr><th>Grade</th><th>Seats</th><th /></tr></thead>
          <tbody>
            {data.grades.length === 0 && <tr><td colSpan={3}>No grades recorded yet.</td></tr>}
            {data.grades.map((row) => (
              <tr key={row.school_grade_id}>
                <td>{row.grade_name}</td>
                <td>
                  <input
                    className="sa-seat"
                    inputMode="numeric"
                    placeholder="—"
                    aria-label={`Seats for ${row.grade_name}`}
                    value={draftFor(row)}
                    onChange={(event) => setDrafts({ ...drafts, [row.school_grade_id]: event.target.value })}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        commitSeats(row);
                      }
                    }}
                  />
                </td>
                <td className="sa-table__actions">
                  <button type="button" className="sa-mini sa-mini--go" disabled={busy} onClick={() => commitSeats(row)}>Save</button>
                  <button type="button" className="sa-mini" disabled={busy} onClick={() => onRemoveGrade(row.school_grade_id)}>Remove</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>
    </div>
  );
}

function FacilitiesEditor({
  data,
  group,
  busy,
  onGroup,
  onSave,
}: {
  data: SchoolDashboardData;
  group: string;
  busy: boolean;
  onGroup: (group: string) => void;
  onSave: (payload: { facility: string; quantity_or_capacity: number | null; description: string; available: boolean }) => void;
}) {
  const choices = data.catalog.facilities.filter((item) => item.category === group);
  const rows = data.facilities.filter((item) => item.category === group);
  const current = CAMPUS_GROUPS.find((item) => item.key === group) ?? CAMPUS_GROUPS[0];

  return (
    <article className="sa-card sa-facilities">
      <div className="sa-pills" role="tablist" aria-label="Facility category">
        {CAMPUS_GROUPS.map((item) => (
          <button
            key={item.key}
            type="button"
            role="tab"
            aria-selected={group === item.key}
            className={group === item.key ? "is-active" : ""}
            onClick={() => onGroup(item.key)}
          >
            {item.label}
          </button>
        ))}
      </div>
      <p>{current.hint}</p>
      {choices.length === 0 ? (
        <p>No {current.label.toLowerCase()} options are in the master list yet. A platform admin can add them in Django admin.</p>
      ) : (
        <div className="sa-facility-list">
          {choices.map((item) => {
            const saved = rows.find((row) => row.facility === item.facility_id);
            const updateAvailability = (available: boolean) => {
              if (busy || saved?.available === available) return;
              onSave({
                facility: item.facility_id,
                quantity_or_capacity: saved?.quantity_or_capacity ?? null,
                description: saved?.description ?? "",
                available,
              });
            };

            return (
              <article className="sa-facility-choice" key={item.facility_id}>
                <span>{item.facility_name}</span>
                <div className="sa-facility-choice__actions" role="group" aria-label={`${item.facility_name} availability`}>
                  <button
                    type="button"
                    className={saved?.available ? "is-active is-yes" : ""}
                    aria-pressed={saved?.available === true}
                    disabled={busy}
                    onClick={() => updateAvailability(true)}
                  >
                    Yes
                  </button>
                  <button
                    type="button"
                    className={saved && !saved.available ? "is-active is-no" : ""}
                    aria-pressed={saved !== undefined && !saved.available}
                    disabled={busy}
                    onClick={() => updateAvailability(false)}
                  >
                    No
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </article>
  );
}

function FeesEditor({
  data,
  busy,
  onAdd,
  onAmount,
  onPublish,
}: {
  data: SchoolDashboardData;
  busy: boolean;
  onAdd: (payload: { fee_structure?: string; item_name: string; item_category: string; payment_frequency: string; amount: string; grade?: string; stream?: string }) => void;
  onAmount: (id: string, amount: string, stream: string) => void;
  onPublish: (id: string, published: boolean) => void;
}) {
  const [name, setName] = useState("");
  const [category, setCategory] = useState(data.catalog.fee_categories[0]?.value ?? "TUITION");
  const [frequency, setFrequency] = useState("ANNUAL");
  const [amount, setAmount] = useState("");
  const [grade, setGrade] = useState("");
  const [stream, setStream] = useState<FeeStreamCode | "COMMON">("COMMON");
  const structureId = data.fees[0]?.fee_structure_id;
  const selectedGrade = data.catalog.grades.find((item) => item.grade_id === grade);
  const gradeHasStreams = isSeniorSecondaryGrade(selectedGrade);

  return (
    <div className="sa-stack">
      <article className="sa-card">
        <header><h2>Add a fee</h2></header>
        <p>New structures stay unpublished until you choose to publish them. Published amounts are what parents see.</p>
        <form
          className="sa-inline"
          onSubmit={(event) => {
            event.preventDefault();
            onAdd({
              fee_structure: structureId,
              item_name: name,
              item_category: category,
              payment_frequency: frequency,
              amount,
              grade: grade || undefined,
              stream: gradeHasStreams && stream !== "COMMON" ? stream : "",
            });
            setName("");
            setAmount("");
          }}
        >
          <input placeholder="Fee name" value={name} onChange={(event) => setName(event.target.value)} required />
          <select value={category} onChange={(event) => setCategory(event.target.value)}>
            {data.catalog.fee_categories.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
          <select value={frequency} onChange={(event) => setFrequency(event.target.value)}>
            {data.catalog.fee_frequencies.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
          <select
            value={grade}
            onChange={(event) => {
              setGrade(event.target.value);
              setStream("COMMON");
            }}
          >
            <option value="">All grades</option>
            {data.catalog.grades.map((item) => <option key={item.grade_id} value={item.grade_id}>{item.grade_name}</option>)}
          </select>
          {gradeHasStreams && (
            <select
              aria-label="Fee stream"
              value={stream}
              onChange={(event) => setStream(event.target.value as FeeStreamCode | "COMMON")}
            >
              <option value="COMMON">Common to all streams</option>
              {FEE_STREAMS.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </select>
          )}
          <input inputMode="decimal" placeholder="Amount" value={amount} onChange={(event) => setAmount(event.target.value)} required />
          <button className="sa-primary" type="submit" disabled={busy}>Add fee</button>
        </form>
      </article>
      {data.fees.length === 0 && <article className="sa-card"><p>No fee structure yet. Adding a fee creates one for the current academic year.</p></article>}
      {data.fees.map((structure) => (
        <article className="sa-card" key={structure.fee_structure_id}>
          <header>
            <h2>{structure.year_code} · {structure.structure_name}</h2>
            <button type="button" onClick={() => onPublish(structure.fee_structure_id, !structure.published)}>
              {structure.published ? "Unpublish" : "Publish"}
            </button>
          </header>
          <table className="sa-table">
            <thead><tr><th>Fee</th><th>Grade</th><th>Stream</th><th>Amount</th><th /></tr></thead>
            <tbody>
              {structure.items.map((item) => (
                <FeeRow key={item.fee_item_id} item={item} busy={busy} onAmount={onAmount} />
              ))}
            </tbody>
          </table>
        </article>
      ))}
    </div>
  );
}

function FeeRow({
  item,
  busy,
  onAmount,
}: {
  item: SchoolDashboardData["fees"][number]["items"][number];
  busy: boolean;
  onAmount: (id: string, amount: string, stream: string) => void;
}) {
  const [amount, setAmount] = useState(item.amount ?? "");
  const [stream, setStream] = useState<FeeStreamCode | "">(item.stream);
  const gradeHasStreams = isSeniorSecondaryGrade({
    grade_name: item.grade_name,
    grade_code: item.grade_code,
  });
  return (
    <tr>
      <td>{item.item_name}<span className="sa-muted">{item.item_category}</span></td>
      <td>{item.grade_name}</td>
      <td>
        {gradeHasStreams ? (
          <select
            aria-label={`Stream for ${item.item_name}`}
            value={stream}
            onChange={(event) => setStream(event.target.value as FeeStreamCode | "")}
          >
            <option value="">Common to all streams</option>
            {FEE_STREAMS.map((item) => (
              <option key={item.value} value={item.value}>{item.label}</option>
            ))}
          </select>
        ) : (
          feeStreamLabel(item.stream) || "—"
        )}
      </td>
      <td><input value={amount} onChange={(event) => setAmount(event.target.value)} /></td>
      <td><button type="button" disabled={busy} onClick={() => onAmount(item.fee_item_id, amount, stream)}>Save</button></td>
    </tr>
  );
}

function GalleryEditor({
  data,
  busy,
  onSaveProfile,
  onAddUrl,
  onUpload,
  onRemove,
}: {
  data: SchoolDashboardData;
  busy: boolean;
  onSaveProfile: (payload: SchoolPortalUpdate) => void;
  onAddUrl: (payload: { photo_url: string; caption: string; category: string }) => void;
  onUpload: (file: File, category: string, caption: string) => void;
  onRemove: (id: string) => void;
}) {
  const [logo, setLogo] = useState(data.school.school_logo_url);
  const [cover, setCover] = useState(data.school.school_image_url);
  const [url, setUrl] = useState("");
  const [caption, setCaption] = useState("");
  const [category, setCategory] = useState(data.catalog.photo_categories[0]?.value ?? "CAMPUS");

  return (
    <div className="sa-stack">
      <article className="sa-card">
        <header><h2>Logo and cover</h2></header>
        <div className="sa-form-grid">
          <label>Logo URL<input value={logo} onChange={(event) => setLogo(event.target.value)} /></label>
          <label>Cover URL<input value={cover} onChange={(event) => setCover(event.target.value)} /></label>
        </div>
        <button className="sa-primary" type="button" disabled={busy} onClick={() => onSaveProfile({ ...profilePayload(data), school_logo_url: logo, school_image_url: cover })}>
          Save logo and cover
        </button>
      </article>
      <article className="sa-card">
        <header><h2>Gallery</h2></header>
        <form
          className="sa-inline"
          onSubmit={(event) => {
            event.preventDefault();
            const file = (event.currentTarget.elements.namedItem("image") as HTMLInputElement).files?.[0];
            if (file) onUpload(file, category, caption);
            else if (url) onAddUrl({ photo_url: url, caption, category });
            setUrl("");
            setCaption("");
            event.currentTarget.reset();
          }}
        >
          <input name="image" type="file" accept="image/jpeg,image/png,image/webp,image/gif" />
          <input placeholder="or paste an image URL" value={url} onChange={(event) => setUrl(event.target.value)} />
          <input placeholder="Caption" value={caption} onChange={(event) => setCaption(event.target.value)} />
          <select value={category} onChange={(event) => setCategory(event.target.value)}>
            {data.catalog.photo_categories.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
          <button className="sa-primary" type="submit" disabled={busy}>Add photograph</button>
        </form>
        <div className="sa-gallery">
          {data.photos.length === 0 && <p>No gallery photographs yet.</p>}
          {data.photos.map((photo) => (
            <figure key={photo.photo_id}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={photo.photo_url} alt={photo.alt_text || photo.caption || "School photograph"} />
              <figcaption>
                <span>{photo.caption || photo.category}</span>
                <button type="button" onClick={() => onRemove(photo.photo_id)}>Remove</button>
              </figcaption>
            </figure>
          ))}
        </div>
      </article>
    </div>
  );
}

function AdmissionResourcesEditor({
  data,
  busy,
  onAdd,
  onRemove,
}: {
  data: SchoolDashboardData;
  busy: boolean;
  onAdd: (payload: {
    resource_type: "BROCHURE" | "REQUIRED_DOCUMENT";
    title: string;
    description: string;
    document_url: string;
    file: File | null;
  }) => void;
  onRemove: (id: string) => void;
}) {
  const [resourceType, setResourceType] = useState<"BROCHURE" | "REQUIRED_DOCUMENT">("BROCHURE");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [documentUrl, setDocumentUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);
  const brochures = data.admission_resources.filter((item) => item.resource_type === "BROCHURE");
  const requiredDocuments = data.admission_resources.filter((item) => item.resource_type === "REQUIRED_DOCUMENT");

  function addResource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (file && documentUrl.trim()) {
      setRowError("Choose a PDF upload or a document URL, not both.");
      return;
    }
    if (resourceType === "BROCHURE" && !file && !documentUrl.trim()) {
      setRowError("Add a brochure PDF or a public PDF URL.");
      return;
    }
    setRowError(null);
    onAdd({
      resource_type: resourceType,
      title: title.trim(),
      description: description.trim(),
      document_url: documentUrl.trim(),
      file,
    });
    setTitle("");
    setDescription("");
    setDocumentUrl("");
    setFile(null);
    event.currentTarget.reset();
  }

  function resourceList(label: string, rows: SchoolAdmissionResourceRecord[]) {
    return (
      <article className="sa-card">
        <header><h2>{label}</h2><span className="sa-pill">{rows.length}</span></header>
        {rows.length === 0 ? (
          <p>Nothing added yet.</p>
        ) : (
          <ul className="sa-resource-list">
            {rows.map((item) => (
              <li key={item.resource_id}>
                <div>
                  <strong>{item.title}</strong>
                  {item.description && <p>{item.description}</p>}
                  {item.document_url ? (
                    <a href={item.document_url} target="_blank" rel="noopener noreferrer">Open document</a>
                  ) : (
                    <span className="sa-muted">Checklist item only</span>
                  )}
                </div>
                <button
                  type="button"
                  className="sa-mini"
                  disabled={busy}
                  onClick={() => onRemove(item.resource_id)}
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
        )}
      </article>
    );
  }

  return (
    <div className="sa-stack">
      <article className="sa-card">
        <header><h2>Add brochure or admission requirement</h2></header>
        <p>Upload a public PDF or paste a public link. Required documents can also be added as checklist items without a file.</p>
        <form className="sa-inline sa-resource-form" onSubmit={addResource}>
          <select
            value={resourceType}
            onChange={(event) => setResourceType(event.target.value as "BROCHURE" | "REQUIRED_DOCUMENT")}
          >
            <option value="BROCHURE">School brochure</option>
            <option value="REQUIRED_DOCUMENT">Required admission document</option>
          </select>
          <input
            maxLength={180}
            placeholder={resourceType === "BROCHURE" ? "Brochure title" : "Document name, e.g. Birth certificate"}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            required
          />
          <input
            maxLength={500}
            placeholder="Notes or instructions (optional)"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
          <input
            type="file"
            accept="application/pdf,.pdf"
            aria-label="Upload a PDF"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <input
            type="url"
            placeholder="or paste a public PDF URL"
            value={documentUrl}
            onChange={(event) => setDocumentUrl(event.target.value)}
          />
          <button className="sa-primary" type="submit" disabled={busy}>Add resource</button>
        </form>
        {rowError && <p className="sa-banner sa-banner--error" role="alert">{rowError}</p>}
      </article>
      {resourceList("School brochures", brochures)}
      {resourceList("Required admission documents", requiredDocuments)}
    </div>
  );
}

function ReviewsEditor({ data }: { data: SchoolDashboardData }) {
  const [status, setStatus] = useState("ALL");
  const [query, setQuery] = useState("");
  const rows = data.reviews.filter((review) => {
    const matchesStatus = status === "ALL" || review.status === status;
    const haystack = `${review.author_name} ${review.title} ${review.body}`.toLowerCase();
    return matchesStatus && haystack.includes(query.trim().toLowerCase());
  });

  return (
    <div className="sa-stack">
      <article className="sa-card">
        <header><h2>Review activity</h2><span className="sa-pill">Read only</span></header>
        <p>Use this section to view feedback and track moderation. Only AdmissionTeam staff can approve or reject reviews.</p>
        <div className="sa-review-summary">
          <div><span>Approved</span><strong>{data.stats.reviews_published}</strong></div>
          <div><span>Awaiting moderation</span><strong>{data.stats.reviews_pending}</strong></div>
          <div><span>Average rating</span><strong>{data.stats.average_rating === null ? "—" : `${data.stats.average_rating.toFixed(1)} / 5`}</strong></div>
        </div>
      </article>
      <article className="sa-card">
        <header><h2>Parent reviews</h2><span className="sa-muted">Most recent 100</span></header>
        <div className="sa-review-filters">
          <input
            type="search"
            placeholder="Search reviews"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter reviews by status">
            <option value="ALL">All statuses</option>
            <option value="APPROVED">Approved</option>
            <option value="PENDING">Awaiting moderation</option>
            <option value="REJECTED">Not published</option>
          </select>
        </div>
        {rows.length === 0 ? (
          <p>No reviews match these filters.</p>
        ) : (
          <div className="sa-review-list">
            {rows.map((review) => (
              <article key={review.review_id}>
                <header>
                  <div>
                    <strong>{review.author_name}</strong>
                    <span className="sa-muted">{new Date(review.created_at).toLocaleDateString()}</span>
                  </div>
                  <div className="sa-review-list__meta">
                    <span className="sa-pill">{review.rating} / 5</span>
                    <span className={`sa-pill sa-pill--${review.status.toLowerCase()}`}>
                      {review.status === "PENDING" ? "Awaiting moderation" : review.status === "APPROVED" ? "Approved" : "Not published"}
                    </span>
                    {review.is_verified && <span className="sa-pill sa-pill--verified">Verified parent</span>}
                  </div>
                </header>
                {review.title && <h3>{review.title}</h3>}
                {review.body && <p>{review.body}</p>}
              </article>
            ))}
          </div>
        )}
      </article>
    </div>
  );
}

function EnquiryBoard({
  data,
  busy,
  onStatus,
  onApplication,
  onUpgrade,
}: {
  data: SchoolDashboardData;
  busy: boolean;
  onStatus: (id: string, status: EnquiryStatus) => void;
  onApplication: (id: string, payload: { application_status: ApplicationStatus; remarks?: string; instructions?: string }) => void;
  onUpgrade: () => void;
}) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("ALL");
  const [selected, setSelected] = useState<string | null>(null);
  const locked = !data.subscription?.active;
  const rows = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return data.recent_enquiries.filter((row) => {
      if (status !== "ALL" && row.status !== status) return false;
      if (!needle) return true;
      return `${row.enquiry_code} ${row.grade_name} ${row.parent_name} ${row.child_name} ${row.parent_email}`.toLowerCase().includes(needle);
    });
  }, [data.recent_enquiries, query, status]);
  const open = rows.find((row) => row.enquiry_id === selected) ?? null;

  return (
    <div className="sa-stack">
      {locked && (
        <article className="sa-card">
          <header><h2>Contacts are locked</h2></header>
          <p>
            {data.subscription?.status === "EXPIRED"
              ? "The subscription has expired. Lead counts stay visible, but parent and student contact details are hidden until you renew."
              : "You can see that enquiries arrived. Parent names, student names, mobile numbers, and email addresses stay hidden until a subscription is active."}
          </p>
          <button className="sa-primary" type="button" onClick={onUpgrade}>
            {data.subscription?.status === "EXPIRED" ? "Renew subscription" : "Unlock leads"}
          </button>
        </article>
      )}
      <div className="sa-kpis">
        <Kpi label="Total leads" value={data.stats.enquiries_total} hint="Received by this school" />
        <Kpi label="New" value={data.enquiry_status.NEW ?? 0} hint="Not yet handled" tone="blue" />
        <Kpi label="Follow-up" value={data.enquiry_status.CALL_BACK ?? 0} hint="Call back scheduled" tone="gold" />
        <Kpi label="Converted" value={data.stats.enquiries_converted} hint="Moved forward" />
        <Kpi label="In progress" value={(data.enquiry_status.IN_PROGRESS ?? 0) + (data.enquiry_status.ASSIGNED ?? 0)} hint="Being contacted" />
        <Kpi label="Closed" value={(data.enquiry_status.CLOSED_LOST ?? 0) + (data.enquiry_status.SPAM ?? 0)} hint="Closed or spam" />
      </div>
      <article className="sa-card">
        <header>
          <h2>Admission leads</h2>
          <input
            placeholder={locked ? "Search by lead code or grade" : "Search name, email, or code"}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="ALL">All statuses</option>
            {Object.entries(STATUS_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </header>
        <table className="sa-table">
          <thead>
            <tr><th>Lead</th><th>Date</th><th>Grade</th><th>Session</th><th>Parent</th><th>Contact</th><th>Status</th></tr>
          </thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={7}>No leads match.</td></tr>}
            {rows.map((row) => (
              <tr key={row.enquiry_id}>
                <td><button type="button" onClick={() => setSelected(row.enquiry_id)}>{row.enquiry_code}</button></td>
                <td>{new Date(row.created_at).toLocaleDateString()}</td>
                <td>{row.grade_name || "—"}</td>
                <td>{row.academic_year || "—"}</td>
                <td>{row.contacts_locked ? "Locked" : row.parent_name || "—"}</td>
                <td>{row.contacts_locked ? "Locked" : row.parent_phone || row.parent_email || "—"}</td>
                <td>
                  <select
                    value={row.status}
                    disabled={busy}
                    onChange={(event) => onStatus(row.enquiry_id, event.target.value as EnquiryStatus)}
                  >
                    {Object.entries(STATUS_LABELS).map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>
      {open && (
        <article className="sa-card">
          <header><h2>Lead {open.enquiry_code}</h2></header>
          {open.contacts_locked ? (
            <p>Personal details are locked. Upgrade the subscription to see the parent, student, mobile number, and email.</p>
          ) : (
            <>
              <p>Parent: {open.parent_name || "—"}</p>
              <p>Student: {open.child_name || "—"}</p>
              <p>Mobile: {open.parent_phone ? <a href={`tel:${open.parent_phone}`}>{open.parent_phone}</a> : "—"}</p>
              <p>Email: {open.parent_email ? <a href={`mailto:${open.parent_email}`}>{open.parent_email}</a> : "—"}</p>
              <p>Message: {open.message || "—"}</p>
            </>
          )}
          <p>Grade: {open.grade_name || "—"} · Session: {open.academic_year || "—"} · Source: {open.source || "—"}</p>
          <form
            className="sa-form"
            onSubmit={(event) => {
              event.preventDefault();
              const form = new FormData(event.currentTarget);
              onApplication(open.enquiry_id, {
                application_status: String(form.get("application_status")) as ApplicationStatus,
                remarks: String(form.get("remarks") || ""),
                instructions: String(form.get("instructions") || ""),
              });
            }}
          >
            <label>
              Parent-facing status
              <select name="application_status" defaultValue={open.application_status || "SUBMITTED"}>
                {Object.entries(APPLICATION_STATUS_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label>
              Remarks for the parent
              <input name="remarks" placeholder="What should the parent know?" />
            </label>
            <label>
              Instructions
              <input name="instructions" placeholder="Documents, meeting time, or offer details" />
            </label>
            <button className="sa-btn" type="submit" disabled={busy}>Update parent application</button>
          </form>
        </article>
      )}
    </div>
  );
}

function PlanList({ onPurchased }: { onPurchased: () => void }) {
  const [plans, setPlans] = useState<Awaited<ReturnType<typeof subscriptions.plans>>>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    subscriptions.plans().then(setPlans).catch((reason) => setError(apiErrorMessage(reason)));
  }, []);

  async function buy(planId: string) {
    setBusy(true);
    setError(null);
    try {
      const order = await subscriptions.order(planId);
      await openCheckout(order);
      onPurchased();
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="sa-card">
      <header><h2>Subscription plans</h2></header>
      {error && <p role="alert">{error}</p>}
      {plans.length === 0 && !error && <p>No plans are on sale yet. AdmissionTeam adds prices from the platform admin.</p>}
      <div className="sa-kpis">
        {plans.map((plan) => (
          <article key={plan.plan_id} className="sa-kpi">
            <span>{plan.name}</span>
            <strong>{plan.currency} {plan.price}</strong>
            <em>{plan.duration_days} days{plan.lead_quota ? ` · ${plan.lead_quota} leads` : " · all leads"}</em>
            <p>{plan.description}</p>
            <button className="sa-primary" type="button" disabled={busy || !plan.lead_access} onClick={() => buy(plan.plan_id)}>
              {plan.lead_access ? "Purchase" : "No lead access"}
            </button>
          </article>
        ))}
      </div>
    </article>
  );
}

function SubscriptionAccount({ mode, onUpgrade }: { mode: "subscription" | "payments"; onUpgrade: () => void }) {
  const [record, setRecord] = useState<Awaited<ReturnType<typeof subscriptions.mine>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    subscriptions.mine().then(setRecord).catch((reason) => setError(apiErrorMessage(reason)));
  }, []);
  if (error) return <p className="sa-state sa-state--error" role="alert">{error}</p>;
  if (!record) return <p className="sa-state">Loading subscription…</p>;
  if (mode === "payments") {
    return (
      <article className="sa-card">
        <header><h2>Payment history</h2></header>
        <table className="sa-table">
          <thead><tr><th>Plan</th><th>Amount</th><th>Status</th><th>Date</th><th>Receipt</th></tr></thead>
          <tbody>
            {record.payments.length === 0 && <tr><td colSpan={5}>No payments yet.</td></tr>}
            {record.payments.map((payment) => (
              <tr key={payment.payment_id}>
                <td>{payment.plan_name}</td>
                <td>{payment.currency} {payment.amount}</td>
                <td>{payment.status}</td>
                <td>{new Date(payment.created_at).toLocaleString()}</td>
                <td>{payment.receipt_number
                  ? `${payment.receipt_number}${payment.receipt_issued_at ? ` · ${new Date(payment.receipt_issued_at).toLocaleDateString()}` : ""}`
                  : "Not issued"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>
    );
  }
  const item = record.subscription;
  return (
    <article className="sa-card">
      <header><h2>My subscription</h2></header>
      <p>Status: {item.status === "NONE" ? "No subscription" : item.status}</p>
      <p>Plan: {item.plan_name || "—"}</p>
      <p>Starts: {item.starts_at ? new Date(item.starts_at).toLocaleString() : "—"}</p>
      <p>Expires: {item.expires_at ? new Date(item.expires_at).toLocaleString() : "—"}</p>
      <p>{item.active ? "Lead contact details are available." : "Lead contact details are locked."}</p>
      {!item.active && <button className="sa-primary" type="button" onClick={onUpgrade}>Renew or upgrade</button>}
    </article>
  );
}

function AccountSettings() {
  const { user } = useAuth();
  return (
    <article className="sa-card">
      <header><h2>Account settings</h2></header>
      <p>Username: {user?.username}</p>
      <p>Email: {user?.email || "—"}</p>
      <p>Role: School administrator</p>
    </article>
  );
}

function openCheckout(order: {
  key_id: string;
  provider_order_id: string;
  amount_paise: number;
  currency: string;
  plan: { name: string };
}): Promise<void> {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>("script[data-razorpay]");
    const start = () => {
      const Razorpay = (window as unknown as { Razorpay?: new (options: Record<string, unknown>) => { open: () => void } }).Razorpay;
      if (!Razorpay) {
        reject(new Error("The payment window could not be opened."));
        return;
      }
      const checkout = new Razorpay({
        key: order.key_id,
        order_id: order.provider_order_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: "AdmissionTeam",
        description: order.plan.name,
        handler: (response: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }) => {
          subscriptions.verify(response).then(() => resolve()).catch(reject);
        },
        modal: { ondismiss: () => reject(new Error("Payment was closed before it finished.")) },
      });
      checkout.open();
    };
    if (existing) {
      start();
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.dataset.razorpay = "true";
    script.onload = start;
    script.onerror = () => reject(new Error("The payment window could not be loaded."));
    document.body.appendChild(script);
  });
}

function Kpi({ label, value, hint, tone }: { label: string; value: number | string; hint: string; tone?: "blue" | "gold" }) {
  return (
    <article className={`sa-kpi${tone ? ` sa-kpi--${tone}` : ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      <em>{hint}</em>
    </article>
  );
}

function destination(sectionKey: string): SectionId {
  if (sectionKey === "academics") return "grades";
  if (sectionKey === "fees") return "fees";
  if (sectionKey === "gallery") return "gallery";
  if (["campus", "sports", "hostel", "dining", "healthcare", "safety", "transport"].includes(sectionKey)) return "facilities";
  if (sectionKey === "publishing") return "completion";
  return "profile";
}

function campusKey(sectionKey: string) {
  return {
    campus: "ACADEMIC",
    sports: "SPORTS",
    hostel: "ACCOMMODATION",
    dining: "DINING",
    healthcare: "HEALTH",
    safety: "SAFETY",
    transport: "TRANSPORT",
  }[sectionKey];
}

function toggle(values: string[], value: string) {
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
}

function profilePayload(data: SchoolDashboardData): SchoolPortalUpdate {
  return {
    short_name: data.school.short_name,
    tagline: data.school.tagline,
    about: data.school.about,
    website: data.school.website,
    phone: data.school.phone,
    email: data.school.email,
    principal_name: data.school.principal_name,
    address: data.school.address,
    pincode: data.school.pincode,
    established_year: data.school.established_year,
    student_teacher_ratio: data.school.student_teacher_ratio,
    school_logo_url: data.school.school_logo_url,
    school_image_url: data.school.school_image_url,
    admission_open: data.school.admission_open,
    gender: data.school.gender,
    boards: data.school.boards,
    school_types: data.school.school_type_ids,
  };
}

function CollegeProfileChangeForm({
  college,
}: {
  college: CollegeDashboardData["college"];
}) {
  const [values, setValues] = useState<
    Omit<CollegeProfileChangeInput, "established_year"> & {
      established_year: string;
    }
  >(() => ({
    ...college,
    established_year:
      college.established_year == null ? "" : String(college.established_year),
  }));
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function update(
    field: Exclude<keyof CollegeProfileChangeInput, "established_year">,
    value: string,
  ) {
    setValues((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    setError("");
    try {
      const payload = {
        ...values,
        established_year: values.established_year.trim()
          ? Number(values.established_year)
          : null,
      };
      const result = await dashboards.updateCollegeProfile(payload);
      setMessage(result.detail);
    } catch (reason) {
      const detail = apiErrorMessage(reason);
      setError(detail);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="sa-card">
      <header>
        <h2>Request college profile changes</h2>
        <p>Changes stay private until a Super Admin reviews and approves them.</p>
      </header>
      <form className="sa-form-grid" onSubmit={submit}>
        <label>College name<input value={values.college_name ?? ""} onChange={(event) => update("college_name", event.target.value)} required /></label>
        <label>Phone<input value={values.phone ?? ""} onChange={(event) => update("phone", event.target.value)} /></label>
        <label>Email<input type="email" value={values.email ?? ""} onChange={(event) => update("email", event.target.value)} /></label>
        <label>Website<input type="url" value={values.website ?? ""} onChange={(event) => update("website", event.target.value)} /></label>
        <label>Address<input value={values.address ?? ""} onChange={(event) => update("address", event.target.value)} /></label>
        <label>Locality<input value={values.locality ?? ""} onChange={(event) => update("locality", event.target.value)} /></label>
        <label>PIN code<input value={values.pincode ?? ""} onChange={(event) => update("pincode", event.target.value)} /></label>
        <label>Established year<input type="number" min="1000" max="9999" value={values.established_year} onChange={(event) => setValues((current) => ({ ...current, established_year: event.target.value }))} /></label>
        <label>Logo URL<input type="url" value={values.logo_url ?? ""} onChange={(event) => update("logo_url", event.target.value)} /></label>
        <label>Cover image URL<input type="url" value={values.cover_image_url ?? ""} onChange={(event) => update("cover_image_url", event.target.value)} /></label>
        <label className="sa-form-grid__wide">About<textarea rows={5} value={values.about ?? ""} onChange={(event) => update("about", event.target.value)} /></label>
        {error && <p className="sa-state sa-state--error" role="alert">{error}</p>}
        {message && <p className="sa-state" role="status">{message}</p>}
        <button type="submit" disabled={busy}>{busy ? "Submitting…" : "Submit for approval"}</button>
      </form>
    </article>
  );
}

function CollegeAdminConsole() {
  const { user, logout } = useAuth();
  const { data, loading, error, reload } = useDashboardData(dashboards.college);
  const [refreshKey, setRefreshKey] = useState(0);

  return (
    <main className="sa-app">
      <header className="sa-header">
        <div>
          <p>COLLEGE ADMIN DASHBOARD</p>
          <h1>{data?.college.college_name ?? "College account"}</h1>
          <span>{[data?.college.city_name, data?.college.state_name].filter(Boolean).join(", ")}</span>
        </div>
        <button type="button" onClick={logout}>Sign out</button>
      </header>
      {loading && <p className="sa-state"><Loader2 className="spin" size={18} /> Loading college information…</p>}
      {error && <p className="sa-state sa-state--error" role="alert">{error} <button type="button" onClick={reload}>Retry</button></p>}
      {data && (
        <>
          <div className="sa-kpis">
            <Kpi label="Enquiries" value={data.stats.enquiries_total} hint="Total enquiries" />
            <Kpi label="New enquiries" value={data.stats.enquiries_new} hint={`${data.stats.enquiries_this_month} received this month`} tone="gold" />
            <Kpi label="Subscription" value={data.subscription.status} hint={data.subscription.expires_at ? `Expires ${new Date(data.subscription.expires_at).toLocaleDateString()}` : "Lead contacts are access-controlled"} />
          </div>
          <PlanList onPurchased={() => setRefreshKey((key) => key + 1)} />
          <SubscriptionAccount key={refreshKey} mode="subscription" onUpgrade={() => window.scrollTo({ top: 0, behavior: "smooth" })} />
          <SubscriptionAccount key={`payments-${refreshKey}`} mode="payments" onUpgrade={() => window.scrollTo({ top: 0, behavior: "smooth" })} />
          <CollegeProfileChangeForm college={data.college} />
          <article className="sa-card">
            <header><h2>Recent enquiries</h2></header>
            <div className="sa-table-wrap">
              <table className="sa-table">
                <thead><tr><th>Enquiry</th><th>Student</th><th>Parent contact</th><th>Status</th><th>Received</th></tr></thead>
                <tbody>
                  {data.recent_enquiries.length === 0 && <tr><td colSpan={5}>No enquiries yet.</td></tr>}
                  {data.recent_enquiries.map((enquiry) => (
                    <tr key={enquiry.enquiry_id}>
                      <td><strong>{enquiry.enquiry_code}</strong><small>{enquiry.message || "No message provided."}</small></td>
                      <td>{enquiry.child_name || "Not provided"}</td>
                      <td>{enquiry.contacts_locked
                        ? "Locked — subscription required"
                        : <>{enquiry.parent_name}<small>{enquiry.parent_email} {enquiry.parent_phone}</small></>}</td>
                      <td>{enquiry.status}</td>
                      <td>{new Date(enquiry.created_at).toLocaleDateString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </article>
        </>
      )}
      {!data && !loading && !error && <p className="sa-state">College information is unavailable.</p>}
      <footer className="sa-footer">Signed in as {user?.email || user?.username || "college administrator"}.</footer>
    </main>
  );
}

export default function SchoolAdminConsole() {
  const { status, user } = useAuth();
  const [ownerType, setOwnerType] = useState<"school" | "college" | null>(null);
  const [ownerError, setOwnerError] = useState<string | null>(null);
  const [lookupAttempt, setLookupAttempt] = useState(0);

  useEffect(() => {
    if (status !== "authenticated" || user?.role !== "SCHOOL_ADMIN") return;
    let active = true;
    setOwnerType(null);
    setOwnerError(null);
    subscriptions.mine()
      .then((record) => {
        if (active) setOwnerType(record.institution_type);
      })
      .catch((reason: unknown) => {
        if (active) {
          setOwnerError(apiErrorMessage(reason));
        }
      });
    return () => {
      active = false;
    };
  }, [lookupAttempt, status, user?.role]);

  if (status !== "authenticated" || !user || user.role !== "SCHOOL_ADMIN") {
    return <SchoolAdminConsoleContent />;
  }
  if (ownerError) {
    return (
      <main className="sa-app">
        <p className="sa-state sa-state--error" role="alert">{ownerError}</p>
        <button type="button" onClick={() => setLookupAttempt((attempt) => attempt + 1)}>Retry</button>
      </main>
    );
  }
  if (ownerType === null) {
    return <main className="sa-app"><p className="sa-state"><Loader2 className="spin" size={18} /> Checking institution account…</p></main>;
  }
  return ownerType === "college" ? <CollegeAdminConsole /> : <SchoolAdminConsoleContent />;
}
