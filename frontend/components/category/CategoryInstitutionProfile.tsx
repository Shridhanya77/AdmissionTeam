import Link from "next/link";
import Image from "next/image";
import { Fragment } from "react";
import { CalendarDays, MapPin } from "lucide-react";
import ProfileCardActions from "@/components/category/ProfileCardActions";
import { SchoolEnquiryButton } from "@/components/SchoolProfileActions";
import SchoolEnquiryProvider from "@/components/SchoolEnquiryDialog";
import { reviews, schools, type SchoolDetail, type SchoolListItem } from "@/lib/api";
import { placeListingPath, schoolCityDirectoryPath, schoolListPath, schoolSearchPath } from "@/lib/school-urls";
import { buildProfileGalleryPhotos } from "@/lib/profile-media";
import { isLogoSchoolMedia, publicSchoolImageUrl, schoolCoverImageUrl } from "@/lib/school-media";
import ReadMore from "@/components/ReadMore";
import SchoolFeesAndGrades from "@/components/SchoolFeesAndGrades";
import { publicBrandText } from "@/lib/site";
import { collegeDirectoryPath } from "@/lib/college-urls";
import InstitutionProfileFAQs from "@/components/category/InstitutionProfileFAQs";
import ProfileSectionSidebar from "@/components/category/ProfileSectionSidebar";
import DirectoryMapPreview from "@/components/category/DirectoryMapPreview";
import ManagedCmsText from "@/components/contact/ManagedCmsText";
import ProfileSuggestions from "@/components/ProfileSuggestions";
import SchoolClaimAction from "@/components/SchoolClaimAction";

type Fact = { label: string; value: string };
type Block =
  | { kind: "text"; text: string }
  | { kind: "list"; items: string[] }
  | { kind: "facts"; rows: Fact[] }
  | { kind: "photos"; items: { src: string; alt: string; caption: string }[] };

type ProfileSection = { id: string; title: string; blocks: Block[] };

const NOT_AVAILABLE = "Not available";

function money(value: string | number | null | undefined) {
  if (value == null || value === "") return null;
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount <= 0) return null;
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(amount);
}

function clean(value: string | null | undefined) {
  const text = value?.trim();
  return text ? publicBrandText(text) : null;
}

function genderLabel(value: string) {
  const normalized = value.trim().toLowerCase().replace(/[\s_-]+/g, "");
  if (normalized === "coed") return "Co-Ed";
  if (normalized === "boys" || normalized === "boysonly") return "Boys Only";
  if (normalized === "girls" || normalized === "girlsonly") return "Girls Only";
  return value;
}

function section(id: string, title: string, blocks: Block[]): ProfileSection {
  const filled = blocks.filter((block) => {
    if (block.kind === "text") return Boolean(block.text.trim());
    if (block.kind === "list") return block.items.length > 0;
    if (block.kind === "facts") return block.rows.length > 0;
    return block.items.length > 0;
  });
  return { id, title, blocks: filled };
}

export default async function CategoryInstitutionProfile({
  school,
  initialEnquiryOpen = false,
  initialSection = "overview",
}: {
  school: SchoolDetail;
  initialEnquiryOpen?: boolean;
  initialSection?: string;
}) {
  const category = school.institution_category;
  const isBoardingSchool = category === "BOARDING_SCHOOL";
  const contactDetailsVisible = school.contact_details_visible === true;
  const categoryLabel = school.institution_category_display || "Institution";
  const schoolImage = publicSchoolImageUrl(school.school_logo_url);
  const placeFilters = {
    country: school.country_detail?.slug,
    state: school.state_detail?.slug,
    city: school.city_detail?.slug,
  };
  const categoryHref = category === "MANAGEMENT_COLLEGE"
    ? collegeDirectoryPath("MANAGEMENT", placeFilters)
    : category === "ENGINEERING_COLLEGE"
      ? collegeDirectoryPath("ENGINEERING", placeFilters)
      : schoolCityDirectoryPath(
          school.state_detail.slug || school.state_detail.state_name,
          school.city_detail.slug || school.city_detail.city_name,
          school.country_detail.slug || "india",
        );
  const place = [school.location_detail?.location_name, school.city_detail.city_name, school.state_detail.state_name].filter(Boolean).join(", ");
  const mapQuery = school.lat != null && school.lng != null
    ? `${school.lat},${school.lng}`
    : [school.address, place].filter(Boolean).join(", ");
  const programs = school.college_programs ?? [];
  const placements = (school.college_placements ?? []).filter((row) =>
    row.highest_package_lpa || row.average_package_lpa || row.median_package_lpa || row.placement_percentage || row.total_offers || row.total_recruiters || row.top_recruiters,
  );
  const accreditations = school.accreditations ?? [];
  const boarding = school.boarding_profile;
  const photos = category === "BOARDING_SCHOOL"
    ? buildProfileGalleryPhotos(school)
    : school.photos_detail ?? [];
  const facilities = school.facilities_detail ?? [];
  const grades = school.grades_offered_detail ?? [];
  const boards = school.boards_detail ?? [];
  const resources = school.admission_resources_detail ?? [];
  let similar: SchoolListItem[] = [];
  let reviewLines: string[] = [];
  try {
    const reviewPage = await reviews.forSchool(school.school_id);
    reviewLines = reviewPage.results
      .filter((review) => review.status === "APPROVED" && review.body?.trim())
      .slice(0, 4)
      .map((review) => `${review.author_name ? `${review.author_name}: ` : ""}${review.body}`);
  } catch {
    reviewLines = [];
  }
  if (category === "BOARDING_SCHOOL" || category === "MANAGEMENT_COLLEGE" || category === "ENGINEERING_COLLEGE") {
    try {
      const page = await schools.list({
        institution_category: category,
        ...(school.city ? { city: school.city } : { state: school.state }),
        ...(school.school_type ? { school_type: [school.school_type] } : {}),
        ordering: "-review_count",
        page_size: 6,
      });
      similar = page.results
        .filter((item) => item.school_id !== school.school_id)
        .filter((item) => !item.institution_category || item.institution_category === category)
        .slice(0, 4);
    } catch {
      similar = [];
    }
  }

  const facilityLines = (pattern: RegExp) => facilities
    .filter((facility) => pattern.test(`${facility.category} ${facility.facility_name}`))
    .map((facility) => facility.description ? `${facility.facility_name} — ${facility.description}` : facility.facility_name);
  const otherFacilities = facilities.filter((facility) => !/sport|transport|medical|health|safety|hostel/i.test(`${facility.category} ${facility.facility_name}`));

  const feeRows: Fact[] = [];
  programs.forEach((program) => {
    const annual = money(program.annual_tuition_fee);
    const total = money(program.total_course_fee);
    if (annual) feeRows.push({ label: `${program.program_name} annual tuition`, value: annual });
    if (total) feeRows.push({ label: `${program.program_name} total fee`, value: total });
  });
  const exams = [...new Set(programs.flatMap((program) => program.entrance_exams ?? []))];
  const eligibility = programs.map((program) => clean(program.eligibility_criteria)).filter((item): item is string => Boolean(item));
  const programFacts: Fact[] = programs.flatMap((program) => {
    const rows: Fact[] = [{ label: program.program_name, value: program.degree_type_display || "Programme" }];
    if (program.duration_years) rows.push({ label: "Duration", value: `${program.duration_years} years` });
    if (program.seats_available != null) rows.push({ label: "Published intake", value: String(program.seats_available) });
    return rows;
  });
  const cutoffLines = programs.flatMap((program) => (program.cutoffs ?? []).map((cutoff) => {
    const parts = [program.program_name, cutoff.exam_name, cutoff.academic_year_code, cutoff.category, cutoff.quota].filter(Boolean);
    if (cutoff.closing_rank != null) parts.push(`closing rank ${cutoff.closing_rank}`);
    if (cutoff.opening_rank != null) parts.push(`opening rank ${cutoff.opening_rank}`);
    return parts.join(" · ");
  }));

  const college = category !== "BOARDING_SCHOOL";
  const sections: ProfileSection[] = [
    section("gallery", "Gallery", [
      { kind: "photos", items: photos.map((photo) => ({ src: photo.photo_url, alt: photo.alt_text || school.school_name, caption: photo.caption || "" })) },
      { kind: "list", items: (school.videos_detail ?? []).map((video) => video.caption || video.video_url) },
    ]),
    section("boards", college ? "Affiliation" : "Education boards", [
      { kind: "list", items: boards.map((board) => board.board_name) },
      { kind: "text", text: clean(school.college_detail?.university_affiliation) || "" },
    ]),
    section("academics", college ? "Programmes" : "Classes and academics", college
      ? [{ kind: "facts", rows: programFacts }]
      : [{ kind: "list", items: grades.map((grade) => grade.seats_available != null ? `${grade.grade_name} · ${grade.seats_available} seats published` : grade.grade_name) }]),
    ...(!college ? [
      section("specializations", "Academic streams", [
        { kind: "list", items: programs.flatMap((program) => program.specializations ?? []) },
      ]),
    ] : []),
    section("faculty", "Faculty", [
      { kind: "facts", rows: [
        school.principal_name ? { label: college ? "Principal / Director" : "Principal", value: school.principal_name } : null,
        school.student_teacher_ratio != null ? { label: "Student-teacher ratio", value: `${school.student_teacher_ratio}:1` } : null,
      ].filter((row): row is Fact => Boolean(row)) },
    ]),
    section("fees", "Fees", [{ kind: "facts", rows: feeRows }]),
    section("exams", "Entrance examinations and cutoffs", [
      { kind: "list", items: exams },
      { kind: "list", items: cutoffLines },
    ]),
    section("admissions", "Admissions", [
      { kind: "list", items: eligibility },
      { kind: "list", items: resources.map((resource) => resource.title) },
      { kind: "text", text: school.admission_open == null ? "" : school.admission_open ? "Admission is recorded as open." : "Admission is recorded as closed." },
    ]),
    section("accreditation", "Accreditation and rankings", [
      { kind: "list", items: accreditations.map((row) => [row.body, row.kind, row.grade_or_status, row.rank_band ? `band ${row.rank_band}` : "", row.rank_value != null ? `rank ${row.rank_value}` : "", row.rank_year ? String(row.rank_year) : "", row.program_name].filter(Boolean).join(" · ")) },
    ]),
    section("placements", "Placements", [
      { kind: "facts", rows: placements.flatMap((row) => [
        row.academic_year_code ? { label: "Year", value: row.academic_year_code } : null,
        row.highest_package_lpa ? { label: "Highest package", value: `${row.highest_package_lpa} LPA` } : null,
        row.average_package_lpa ? { label: "Average package", value: `${row.average_package_lpa} LPA` } : null,
        row.median_package_lpa ? { label: "Median package", value: `${row.median_package_lpa} LPA` } : null,
        row.placement_percentage ? { label: "Placement percentage", value: `${row.placement_percentage}%` } : null,
        row.total_offers != null ? { label: "Offers", value: String(row.total_offers) } : null,
        row.total_recruiters != null ? { label: "Recruiters", value: String(row.total_recruiters) } : null,
        row.top_recruiters ? { label: "Named recruiters", value: row.top_recruiters } : null,
      ].filter((item): item is Fact => Boolean(item))) },
    ]),
    section("hostel", "Hostel and accommodation", [
      { kind: "facts", rows: [
        boarding?.hostel_available == null ? null : { label: "Hostel", value: boarding.hostel_available ? "Available" : "Not available" },
        boarding?.hostel_capacity ? { label: "Capacity", value: String(boarding.hostel_capacity) } : null,
        boarding?.accommodation_notes ? { label: "Accommodation", value: boarding.accommodation_notes } : null,
        boarding?.boarding_pattern ? { label: "Boarding pattern", value: boarding.boarding_pattern } : null,
        school.college_detail?.hostel_available == null ? null : { label: "Hostel", value: school.college_detail.hostel_available ? "Recorded as available" : "Recorded as not available" },
      ].filter((row): row is Fact => Boolean(row)) },
    ]),
    section("meals", "Meals", [
      { kind: "facts", rows: [
        boarding?.meals_provided == null ? null : { label: "Meals", value: boarding.meals_provided ? "Provided" : "Not provided" },
        boarding?.meals_notes ? { label: "Notes", value: boarding.meals_notes } : null,
      ].filter((row): row is Fact => Boolean(row)) },
    ]),
    section("sports", "Sports and student life", [{ kind: "list", items: facilityLines(/sport|club|activit/i) }]),
    section("infrastructure", category === "ENGINEERING_COLLEGE" ? "Laboratories and infrastructure" : "Infrastructure", [
      { kind: "list", items: otherFacilities.map((facility) => facility.description ? `${facility.facility_name} — ${facility.description}` : facility.facility_name) },
      { kind: "text", text: school.college_detail?.campus_size_acres ? `Campus area ${school.college_detail.campus_size_acres} acres` : "" },
    ]),
    section("safety", "Health and safety", [
      { kind: "facts", rows: [
        boarding?.medical_support_available == null ? null : { label: "Medical support", value: boarding.medical_support_available ? "Available" : "Not available" },
        boarding?.safety_notes ? { label: "Safety", value: boarding.safety_notes } : null,
      ].filter((row): row is Fact => Boolean(row)) },
      { kind: "list", items: facilityLines(/medical|health|safety|security/i) },
    ]),
    section("transport", "Transport", [{ kind: "list", items: facilityLines(/transport|bus/i) }]),
    section("reviews", "Testimonials", [{ kind: "list", items: reviewLines }]),
  ];

  const typeValue = school.school_types_detail.map((item) => item.type_name).join(", ") || (college ? categoryLabel : null);
  const classValue = college
    ? (programs.length ? `${programs.length} published` : null)
    : (grades.length ? grades.map((grade) => grade.grade_name).slice(0, 3).join(", ") : null);
  const stats: Fact[] = [
    { label: college ? "Institution" : "School type", value: typeValue || NOT_AVAILABLE },
    { label: "Student body", value: isBoardingSchool && school.gender ? genderLabel(school.gender) : NOT_AVAILABLE },
    { label: college ? "Programmes" : "Classes offered", value: classValue || NOT_AVAILABLE },
    { label: "Student : teacher", value: school.student_teacher_ratio != null ? `${school.student_teacher_ratio} : 1` : NOT_AVAILABLE },
    {
      label: "Profile views",
      value: (school.display_view_count ?? school.actual_view_count ?? 0).toLocaleString("en-IN"),
    },
    {
      label: "Reviews",
      value: `${school.display_review_count ?? school.review_count ?? 0}${school.average_rating != null ? ` · ${Number(school.average_rating).toFixed(1)} rating` : ""}`,
    },
    ...(isBoardingSchool && boarding?.boarding_pattern
      ? [{ label: "Boarding", value: boarding.boarding_pattern }]
      : []),
  ].filter((stat) => !isBoardingSchool || stat.value !== NOT_AVAILABLE);
  const quickFacts: Fact[] = [
    { label: "Category", value: categoryLabel },
    { label: "Location", value: place || NOT_AVAILABLE },
    { label: "Established", value: school.established_year ? String(school.established_year) : NOT_AVAILABLE },
    { label: "Ownership", value: clean(school.college_detail?.ownership_type_display) || NOT_AVAILABLE },
    { label: "Boarding", value: boarding?.boarding_pattern || NOT_AVAILABLE },
    { label: "Affiliation", value: clean(school.college_detail?.university_affiliation) || (boards[0]?.board_name ?? NOT_AVAILABLE) },
  ].filter((fact) => !isBoardingSchool || fact.value !== NOT_AVAILABLE);
  const visibleSections = isBoardingSchool
    ? sections.filter((item) => item.id === "fees" || item.blocks.length > 0)
    : sections;
  const sectionLinks = [
    { id: "about", sectionSlug: "overview", label: "Overview" },
    ...visibleSections.map((item) => ({
      id: item.id,
      sectionSlug: item.id === "gallery" ? "media" : item.id,
      label: item.id === "gallery" ? "Images" : item.title,
    })),
    { id: "faq", label: "FAQs" },
    { id: "similar", label: "Similar institutions" },
  ];
  const heroBadges = [...new Set([
    ...boards.map((board) => board.board_name),
    school.verification_status === "Verified" ? "Verified" : "",
  ].filter(Boolean))];
  const image = category === "BOARDING_SCHOOL"
    ? schoolCoverImageUrl(school)
    : school.school_image_url || school.photos_detail?.[0]?.photo_url || "";
  const breadcrumbs = (
    <nav className="at-crumbs" aria-label="Breadcrumb">
      <Link href="/">Home</Link>
      <span aria-hidden="true">/</span>
      <Link href={categoryHref}>{categoryLabel}</Link>
      {school.state_detail?.slug && (
        <>
          <span aria-hidden="true">/</span>
          <Link href={placeListingPath({
            countrySlug: school.country_detail?.slug || "india",
            stateSlug: school.state_detail.slug,
            category: isBoardingSchool ? "residential-school" : null,
          })}>
            {school.state_detail.state_name}
          </Link>
        </>
      )}
      <span aria-hidden="true">/</span>
      <span aria-current="page">{school.school_name}</span>
    </nav>
  );
  const aboutText = clean(school.about) || clean(school.tagline);

  return (
    <SchoolEnquiryProvider school={school} initialOpen={initialEnquiryOpen}>
      <main className={isBoardingSchool ? "at-dossier at-dossier--boarding" : "at-dossier"}>
        <div className="at-dossier__stage">
          <aside className="at-dossier__section-sidebar">
            <ProfileSectionSidebar
              items={sectionLinks}
              institutionName={school.school_name}
              logoUrl={schoolImage || undefined}
              profilePath={schoolListPath(school)}
              initialSection={initialSection}
            />
          </aside>
          <div>
            {isBoardingSchool && breadcrumbs}
            <header className="at-dossier__hero">
              {!isBoardingSchool && breadcrumbs}
              {isBoardingSchool && (
                <div className="at-dossier__hero-content">
                  <div className="at-dossier__identity">
                    {schoolImage && (
                      <div className="at-dossier__logo-frame">
                        <Image
                          src={schoolImage}
                          alt={`${school.school_name} logo`}
                          width={92}
                          height={92}
                          unoptimized
                        />
                      </div>
                    )}
                    <div className="at-dossier__identity-copy">
                      <p className="at-dossier__eyebrow">{categoryLabel}</p>
                      <h1>{school.school_name}</h1>
                      <div className="at-dossier__hero-meta">
                        {place && <span><MapPin size={16} aria-hidden="true" />{place}</span>}
                        {school.established_year && (
                          <span><CalendarDays size={16} aria-hidden="true" />Established {school.established_year}</span>
                        )}
                      </div>
                      {heroBadges.length > 0 && (
                        <ul className="at-dossier__badges" aria-label="School details">
                          {heroBadges.map((badge) => <li key={badge}>{badge}</li>)}
                        </ul>
                      )}
                      <SchoolEnquiryButton className="at-dossier__enquire">Enquire now</SchoolEnquiryButton>
                    </div>
                  </div>
                  <div className="at-dossier__hero-cover">
                    {image && (
                      <Image
                        src={image}
                        alt={`${school.school_name} campus`}
                        fill
                        priority
                        sizes="(max-width: 640px) 100vw, 45vw"
                        unoptimized
                      />
                    )}
                  </div>
                </div>
              )}
            </header>
            <section className="at-dossier__band" aria-label="Published highlights">
              {stats.map((stat) => (
                <div key={stat.label}>
                  <span>{stat.label}</span>
                  <strong>{stat.value}</strong>
                </div>
              ))}
            </section>
            <article className="at-dossier__about" id="about">
              <div className="at-dossier__section-heading">
                <p className="at-dossier__eyebrow">School overview</p>
                <ManagedCmsText fieldKey="detail-about-heading" fallback="About {name}" name={school.school_name} as="h2" />
              </div>
              {school.verification_status === "Verified" && <p className="at-dossier__pill">Verified</p>}
              {aboutText ? (
                isBoardingSchool
                  ? <ReadMore text={aboutText} limit={420} />
                  : <p>{aboutText}</p>
              ) : (
                <p className="at-dossier__missing">An introduction is not published yet.</p>
              )}
            </article>
            {visibleSections.map((item) => {
              if (isBoardingSchool && item.id === "fees") {
                return (
                  <SchoolFeesAndGrades
                    key={item.id}
                    schoolId={school.school_id}
                    grades={grades.map(({ grade_id, grade_name, grade_code, sort_order }) => ({
                      grade_id,
                      grade_name,
                      grade_code,
                      sort_order,
                    }))}
                    boards={boards}
                    selectedBoardId={school.board_detail?.board_id}
                    profilePath={schoolListPath(school)}
                    schoolName={school.school_name}
                  />
                );
              }

              return (
                <Fragment key={item.id}>
                  <section id={item.id} className="at-dossier__section">
                    <h2>{item.id === "gallery" ? `Gallery of ${school.school_name}` : `${item.title} at ${school.school_name}`}</h2>
                    {item.blocks.length === 0 && <p className="at-dossier__missing">{NOT_AVAILABLE}</p>}
                    {item.blocks.map((block, index) => {
                      if (block.kind === "text") return <p key={index}>{block.text}</p>;
                      if (block.kind === "list") {
                        return <ul key={index}>{block.items.map((entry) => <li key={entry}>{entry}</li>)}</ul>;
                      }
                      if (block.kind === "photos") {
                        return (
                          <div className="at-dossier__gallery" key={index}>
                            {block.items.map((photo) => (
                              <figure key={photo.src}>
                                <div className="at-dossier__gallery-image">
                                  <Image
                                    src={photo.src}
                                    alt={photo.alt}
                                    width={800}
                                    height={500}
                                    unoptimized
                                  />
                                  {category === "BOARDING_SCHOOL" && !isLogoSchoolMedia(`${photo.src} ${photo.caption}`) && (
                                    <Image
                                      className="at-dossier__watermark at-dossier__watermark--gallery"
                                      src="/branding/admissionteam-logo.png"
                                      alt=""
                                      width={2000}
                                      height={683}
                                      aria-hidden="true"
                                      unoptimized
                                    />
                                  )}
                                </div>
                                {photo.caption && <figcaption>{photo.caption}</figcaption>}
                              </figure>
                            ))}
                          </div>
                        );
                      }
                      return (
                        <dl className="at-dossier__metrics" key={index}>
                          {block.rows.map((row) => (
                            <div key={`${row.label}-${row.value}`}>
                              <dt>{row.label}</dt>
                              <dd>{row.value}</dd>
                            </div>
                          ))}
                        </dl>
                      );
                    })}
                  </section>
                </Fragment>
              );
            })}
            {!college && (
              <>
                <section className="at-dossier__section" id="location">
                  <h2>Location &amp; address</h2>
                  <p>{school.address || NOT_AVAILABLE}</p>
                  <p>{place || NOT_AVAILABLE}</p>
                  <DirectoryMapPreview
                    variant="profile"
                    institutionName={school.school_name}
                    query={mapQuery}
                  />
                </section>
              </>
            )}
            {!college && (
              <SchoolClaimAction
                institutionId={school.school_id}
                institutionName={school.school_name}
                institutionType="SCHOOL"
              />
            )}
            <InstitutionProfileFAQs
              institutionName={school.school_name}
              city={place || "India"}
              institutionType={college ? "COLLEGE" : "SCHOOL"}
              collegeCategory={
                category === "ENGINEERING_COLLEGE"
                  ? "ENGINEERING"
                  : category === "MANAGEMENT_COLLEGE"
                    ? "MANAGEMENT"
                    : undefined
              }
              stateId={school.state}
              cityId={school.city}
              boardId={school.board ?? undefined}
              schoolTypeId={school.school_type ?? undefined}
            />
            <ProfileSuggestions
              eyebrow={category === "BOARDING_SCHOOL" ? "Boarding schools" : category === "ENGINEERING_COLLEGE" ? "Engineering colleges" : "Management colleges"}
              title={category === "BOARDING_SCHOOL" ? "Similar boarding schools" : category === "ENGINEERING_COLLEGE" ? "Popular engineering colleges" : "Similar management colleges"}
              kind="school"
              excludeId={school.school_id}
              loadMatches={false}
              searchHref={category === "BOARDING_SCHOOL"
                ? schoolSearchPath
                : (term) => `${collegeDirectoryPath(category === "ENGINEERING_COLLEGE" ? "ENGINEERING" : "MANAGEMENT")}?search=${encodeURIComponent(term)}`}
            />
            <section className="at-dossier__section" id="similar">
              <ManagedCmsText fieldKey="detail-related-heading" fallback="Similar institutions to {name}" name={school.school_name} as="h2" />
              {similar.length === 0 ? <p className="at-dossier__missing">{NOT_AVAILABLE}</p> : (
                <div className="at-places__grid">
                  {similar.map((item) => (
                    <Link key={item.school_id} className="at-place" href={schoolListPath(item)}>
                      <strong>{item.school_name}</strong>
                      <span>{[item.city_name, item.state_name].filter(Boolean).join(", ")}</span>
                    </Link>
                  ))}
                </div>
              )}
            </section>
          </div>
          <aside className="at-dossier__card">
            {isBoardingSchool ? <h2>Contact & enquiries</h2> : <h1>{school.school_name}</h1>}
            <ul className="at-dossier__contact">
              {(place || !isBoardingSchool) && <li>{place || NOT_AVAILABLE}</li>}
              {(school.address || !isBoardingSchool) && <li>{school.address || NOT_AVAILABLE}</li>}
              {contactDetailsVisible && school.phone && (
                <li><a href={`tel:${school.phone}`}>{school.phone}</a></li>
              )}
              {contactDetailsVisible && school.email && (
                <li><a href={`mailto:${school.email}`}>{school.email}</a></li>
              )}
              {(school.website || !isBoardingSchool) && (
                <li>
                  {school.website ? <a href={school.website}>{school.website.replace(/^https?:\/\//, "")}</a> : NOT_AVAILABLE}
                </li>
              )}
            </ul>
            <DirectoryMapPreview
              variant="profile"
              institutionName={school.school_name}
              query={mapQuery}
            />
            <ProfileCardActions school={school} />
            <ManagedCmsText fieldKey="detail-facts-heading" fallback="Quick facts" as="h2" />
            <dl className="at-dossier__quick">
              {quickFacts.map((fact) => (
                <div key={fact.label}>
                  <dt>{fact.label}</dt>
                  <dd>{fact.value}</dd>
                </div>
              ))}
            </dl>
          </aside>
        </div>
      </main>
    </SchoolEnquiryProvider>
  );
}
