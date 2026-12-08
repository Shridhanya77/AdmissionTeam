"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  Building2,
  GraduationCap,
  LoaderCircle,
  Mail,
  Phone,
  UserRound,
  Globe,
  Calendar,
  Award,
  Link as LinkIcon,
  UserCircle,
  Send,
} from "lucide-react";
import { admissions, apiErrorMessage } from "@/lib/api";
import { normalizePhoneNumber } from "@/lib/contact-validation";
import TurnstileWidget from "@/components/TurnstileWidget";
import { useToast } from "@/components/ui/Toast";
import { getCmsField, getCmsForm } from "@/lib/cms";
import { useCmsConfig } from "@/components/CmsConfigProvider";

type Role = "student" | "institution";

const STUDENT_INTERESTS = [
  "Engineering & Technology",
  "Management & Business",
  "Medical & Healthcare",
  "Arts & Humanities",
  "Science & Research",
  "Law & Public Policy",
  "Design & Media",
  "Other",
];

const STUDENT_INFO_NEEDS = [
  "College/University Information",
  "Course & Program Details",
  "Campus Photos & Videos",
  "Facilities & Infrastructure",
  "Accreditation & Affiliations",
  "Student Life Information",
  "Career & Industry Exposure",
];

const INSTITUTION_CATEGORIES = [
  "University",
  "College",
  "School",
  "Training Institute",
];

const INSTITUTION_PROGRAMS = [
  "Engineering & Technology",
  "Management & Business",
  "Medical & Healthcare",
  "Arts & Humanities",
  "Science & Research",
  "Law & Public Policy",
  "Design & Media",
  "Other",
];

const INSTITUTION_MEDIA = [
  "Campus Photos",
  "Campus Tour Videos",
  "Course Information",
  "Facilities Details",
  "Student Activities",
  "Institutional Brochure",
];

export default function ContactForm() {
  const cms = useCmsConfig();
  const studentForm = getCmsForm(cms, "student-contact");
  const institutionForm = getCmsForm(cms, "institution-contact");
  const studentField = (key: string, label: string, placeholder = "") =>
    getCmsField(studentForm, key, { label, placeholder, help_text: "", options: [] });
  const institutionField = (key: string, label: string, placeholder = "") =>
    getCmsField(institutionForm, key, { label, placeholder, help_text: "", options: [] });
  const options = (formKey: string, key: string, fallback: string[]) => {
    const form = formKey === "student-contact" ? studentForm : institutionForm;
    return getCmsField(form, key, { label: "", placeholder: "", help_text: "", options: fallback }).options;
  };
  const params = useSearchParams();
  const initialRole: Role = params.get("role") === "college" ? "institution" : "student";
  const [role, setRole] = useState<Role>(initialRole);

  const { toast } = useToast();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [turnstileToken, setTurnstileToken] = useState("");

  // Student fields
  const [student, setStudent] = useState({
    full_name: "",
    email: "",
    phone: "",
    country: "",
    education_level: "",
    interests: [] as string[],
    info_needs: [] as string[],
    preferred: "",
    message: "",
  });

  // Institution fields
  const [institution, setInstitution] = useState({
    name: "",
    established_year: "",
    accreditation: "",
    affiliations: "",
    country: "",
    city_state: "",
    website: "",
    contact_person: "",
    email: "",
    category: "",
    programs: [] as string[],
    media: [] as string[],
    about: "",
  });

  function toggleItem(list: string[], item: string): string[] {
    return list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
  }

  async function handleStudentSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    const phoneDigits = normalizePhoneNumber(student.phone);
    if (!student.full_name.trim()) {
      setError("Please enter your full name.");
      return;
    }
    if (!phoneDigits) {
      setError("Enter your country code followed by exactly 10 phone number digits.");
      return;
    }

    setSubmitting(true);
    try {
      const messageParts = [
        student.education_level ? `Education Level: ${student.education_level}` : null,
        student.interests.length ? `Areas of Interest: ${student.interests.join(", ")}` : null,
        student.info_needs.length ? `Information Needed: ${student.info_needs.join(", ")}` : null,
        student.preferred ? `Preferred Country/Institution: ${student.preferred}` : null,
        student.message ? `Questions: ${student.message}` : null,
      ].filter(Boolean);

      const result = await admissions.submitCounselling({
        parent_name: student.full_name.trim(),
        email: student.email.trim(),
        phone: phoneDigits,
        home_city: student.country.trim(),
        preferred_cities: [],
        grades: [],
        message: messageParts.join("\n") || "Student enquiry from contact page.",
        cf_turnstile_token: turnstileToken,
      });
      setSuccess(`${studentForm?.success_message || "Thank you! Your enquiry has been submitted."} Reference: ${result.reference}.`);
      toast("Your enquiry has been submitted successfully.", "success");
      setStudent({
        full_name: "",
        email: "",
        phone: "",
        country: "",
        education_level: "",
        interests: [],
        info_needs: [],
        preferred: "",
        message: "",
      });
    } catch (reason: unknown) {
      setError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleInstitutionSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    if (!institution.name.trim()) {
      setError("Please enter the institution name.");
      return;
    }
    if (!institution.contact_person.trim()) {
      setError("Please enter the contact person name.");
      return;
    }
    if (!institution.email.trim()) {
      setError("Please enter the email address.");
      return;
    }

    setSubmitting(true);
    try {
      const messageParts = [
        `Institution: ${institution.name}`,
        institution.established_year ? `Established: ${institution.established_year}` : null,
        institution.accreditation ? `Accreditation: ${institution.accreditation}` : null,
        institution.affiliations ? `Affiliations: ${institution.affiliations}` : null,
        institution.country ? `Country: ${institution.country}` : null,
        institution.city_state ? `City/State: ${institution.city_state}` : null,
        institution.website ? `Website: ${institution.website}` : null,
        institution.category ? `Category: ${institution.category}` : null,
        institution.programs.length ? `Programs: ${institution.programs.join(", ")}` : null,
        institution.media.length ? `Media: ${institution.media.join(", ")}` : null,
        institution.about ? `About: ${institution.about}` : null,
      ].filter(Boolean);

      const result = await admissions.submitCounselling({
        parent_name: institution.contact_person.trim(),
        email: institution.email.trim(),
        phone: "+0000000000",
        home_city: institution.country.trim(),
        preferred_cities: [],
        grades: [],
        message: messageParts.join("\n"),
        cf_turnstile_token: turnstileToken,
      });
      setSuccess(`${institutionForm?.success_message || "Thank you! Your institution enquiry has been submitted."} Reference: ${result.reference}.`);
      toast("Your institution enquiry has been submitted successfully.", "success");
      setInstitution({
        name: "",
        established_year: "",
        accreditation: "",
        affiliations: "",
        country: "",
        city_state: "",
        website: "",
        contact_person: "",
        email: "",
        category: "",
        programs: [],
        media: [],
        about: "",
      });
    } catch (reason: unknown) {
      setError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="st-contact">
      {/* Role Toggle */}
      <div className="st-contact__toggle" role="tablist" aria-label="Choose your profile">
        <button
          type="button"
          role="tab"
          aria-selected={role === "student"}
          className={`st-contact__tab ${role === "student" ? "is-active" : ""}`}
          onClick={() => {
            setRole("student");
            setError(null);
            setSuccess(null);
          }}
        >
          <GraduationCap size={22} aria-hidden="true" />
          Student
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={role === "institution"}
          className={`st-contact__tab ${role === "institution" ? "is-active" : ""}`}
          onClick={() => {
            setRole("institution");
            setError(null);
            setSuccess(null);
          }}
        >
          <Building2 size={22} aria-hidden="true" />
          Institution
        </button>
      </div>

      {error && <div className="form-error st-contact__error" role="alert">{error}</div>}
      {success && <div className="st-contact__success" role="status">{success}</div>}

      {/* Student Form */}
      {role === "student" && (
        <form className="st-contact__form" onSubmit={handleStudentSubmit} noValidate>
          <div className="st-contact__intro">
            <h2 className="st-contact__form-title">{studentForm?.heading || "AdmissionTeam Student Information Form"}</h2>
            <p className="st-contact__form-tagline">{studentField("tagline", "Explore Institutions. Understand Opportunities. Make Better Choices.").label}</p>
            <p className="st-contact__form-desc">
              {studentForm?.description || "Welcome to AdmissionTeam, a platform helping students explore colleges, universities, and educational institutions through verified information, campus photos, courses, facilities, and institutional insights."}
            </p>
          </div>

          <fieldset className="st-fieldset">
            <legend>{studentField("student_details", "Student Details").label}</legend>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{studentField("full_name", "Full Name").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <UserRound size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={studentField("full_name", "Full Name", "e.g. Jane Doe").placeholder}
                    value={student.full_name}
                    onChange={(e) => setStudent({ ...student, full_name: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>

              <label className="st-field">
                <span className="st-field__label">{studentField("email", "Email Address").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Mail size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="email"
                    placeholder={studentField("email", "Email Address", "e.g. jane.doe@example.com").placeholder}
                    value={student.email}
                    onChange={(e) => setStudent({ ...student, email: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>
            </div>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{studentField("phone", "Contact Number (WhatsApp)").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Phone size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="tel"
                    placeholder={studentField("phone", "Contact Number (WhatsApp)", "e.g. +91 98765 43210").placeholder}
                    value={student.phone}
                    onChange={(e) => setStudent({ ...student, phone: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>

              <label className="st-field">
                <span className="st-field__label">{studentField("country", "Country/Region").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Globe size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={studentField("country", "Country/Region", "e.g. India").placeholder}
                    value={student.country}
                    onChange={(e) => setStudent({ ...student, country: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>
            </div>

            <div className="st-radio-group">
              <span className="st-fieldset__sub">{studentField("education_level", "Current Education Level").label} <em>*</em></span>
              <div className="st-radio-grid">
                {options("student-contact", "education_level", ["High School Student", "Undergraduate Student", "Graduate Student", "Other"]).map((level) => (
                  <label key={level} className="st-radio-card">
                    <input
                      type="radio"
                      name="education_level"
                      value={level}
                      checked={student.education_level === level}
                      onChange={(e) => setStudent({ ...student, education_level: e.target.value })}
                      disabled={submitting}
                    />
                    <span>{level}</span>
                  </label>
                ))}
              </div>
            </div>
          </fieldset>

          <fieldset className="st-fieldset">
            <legend>{studentField("interests", "Areas of Interest").label}</legend>
            <div className="st-check-grid">
              {options("student-contact", "interests", STUDENT_INTERESTS).map((item) => (
                <label key={item} className="st-check-card">
                  <input
                    type="checkbox"
                    checked={student.interests.includes(item)}
                    onChange={() =>
                      setStudent({ ...student, interests: toggleItem(student.interests, item) })
                    }
                    disabled={submitting}
                  />
                  <span>{item}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="st-fieldset">
            <legend>{studentField("info_needs", "What Information Are You Looking For?").label}</legend>
            <div className="st-check-grid">
              {options("student-contact", "info_needs", STUDENT_INFO_NEEDS).map((item) => (
                <label key={item} className="st-check-card">
                  <input
                    type="checkbox"
                    checked={student.info_needs.includes(item)}
                    onChange={() =>
                      setStudent({ ...student, info_needs: toggleItem(student.info_needs, item) })
                    }
                    disabled={submitting}
                  />
                  <span>{item}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="st-fieldset">
            <legend>{studentField("additional_fields", "Additional Fields").label}</legend>
            <label className="st-field">
              <span className="st-field__label">{studentField("preferred", "Preferred Country / Institution (Optional)").label}</span>
              <span className="st-field__wrap">
                <Building2 size={18} className="st-field__icon" aria-hidden="true" />
                <input
                  type="text"
                  placeholder={studentField("preferred", "Preferred Country / Institution (Optional)", "e.g. United Kingdom, Harvard University").placeholder}
                  value={student.preferred}
                  onChange={(e) => setStudent({ ...student, preferred: e.target.value })}
                  disabled={submitting}
                />
              </span>
            </label>

            <label className="st-field">
              <span className="st-field__label">{studentField("message", "Your Questions / Requirements").label}</span>
              <span className="st-field__wrap st-field__wrap--textarea">
                <textarea
                  placeholder={studentField("message", "Your Questions / Requirements", "Explain your queries or custom requirements...").placeholder}
                  value={student.message}
                  onChange={(e) => setStudent({ ...student, message: e.target.value })}
                  disabled={submitting}
                  rows={4}
                />
              </span>
            </label>
          </fieldset>

          <TurnstileWidget onToken={setTurnstileToken} />

          <button type="submit" className="st-submit" disabled={submitting}>
            {submitting ? (
              <><LoaderCircle className="spin" size={18} /> Submitting…</>
            ) : (
              <><Send size={18} /> {studentForm?.submit_label || "Submit Enquiry"}</>
            )}
          </button>

          <p className="st-contact__footnote">
          {studentField("footnote", "AdmissionTeam helps you explore. Your decisions remain yours.").label}
          </p>
        </form>
      )}

      {/* Institution Form */}
      {role === "institution" && (
        <form className="st-contact__form" onSubmit={handleInstitutionSubmit} noValidate>
          <div className="st-contact__intro">
            <h2 className="st-contact__form-title">{institutionForm?.heading || "AdmissionTeam Institution Information Form"}</h2>
            <p className="st-contact__form-tagline">{institutionField("tagline", "Showcasing Your Institution Globally").label}</p>
            <p className="st-contact__form-desc">
              {institutionForm?.description || "Join AdmissionTeam and present your institution to students nationwide through a detailed profile featuring courses, campus facilities, videos, photos, accreditation, affiliations, and academic information."}
            </p>
          </div>

          <fieldset className="st-fieldset">
            <legend>{institutionField("institution_details", "Institution Details / Information").label}</legend>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{institutionField("name", "Institution/College Name").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Building2 size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={institutionField("name", "Institution/College Name", "e.g. Oxford University").placeholder}
                    value={institution.name}
                    onChange={(e) => setInstitution({ ...institution, name: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>

              <label className="st-field">
                <span className="st-field__label">{institutionField("established_year", "Established Year").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Calendar size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="number"
                    placeholder={institutionField("established_year", "Established Year", "e.g. 1998").placeholder}
                    value={institution.established_year}
                    onChange={(e) => setInstitution({ ...institution, established_year: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>
            </div>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{institutionField("accreditation", "Accreditation Details").label}</span>
                <span className="st-field__wrap">
                  <Award size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={institutionField("accreditation", "Accreditation Details", "e.g. AACSB, NAAC A++").placeholder}
                    value={institution.accreditation}
                    onChange={(e) => setInstitution({ ...institution, accreditation: e.target.value })}
                    disabled={submitting}
                  />
                </span>
              </label>

              <label className="st-field">
                <span className="st-field__label">{institutionField("affiliations", "Affiliations / Partnerships").label}</span>
                <span className="st-field__wrap">
                  <LinkIcon size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={institutionField("affiliations", "Affiliations / Partnerships", "e.g. Erasmus+, IAU").placeholder}
                    value={institution.affiliations}
                    onChange={(e) => setInstitution({ ...institution, affiliations: e.target.value })}
                    disabled={submitting}
                  />
                </span>
              </label>
            </div>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{institutionField("country", "Country").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Globe size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={institutionField("country", "Country", "e.g. United Kingdom").placeholder}
                    value={institution.country}
                    onChange={(e) => setInstitution({ ...institution, country: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>

              <label className="st-field">
                <span className="st-field__label">{institutionField("city_state", "City/State").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Building2 size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={institutionField("city_state", "City/State", "e.g. Oxford, Oxfordshire").placeholder}
                    value={institution.city_state}
                    onChange={(e) => setInstitution({ ...institution, city_state: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>
            </div>

            <label className="st-field">
              <span className="st-field__label">{institutionField("website", "Official Website").label}</span>
              <span className="st-field__wrap">
                <LinkIcon size={18} className="st-field__icon" aria-hidden="true" />
                <input
                  type="url"
                  placeholder={institutionField("website", "Official Website", "e.g. https://www.ox.ac.uk").placeholder}
                  value={institution.website}
                  onChange={(e) => setInstitution({ ...institution, website: e.target.value })}
                  disabled={submitting}
                />
              </span>
            </label>

            <div className="st-form__row">
              <label className="st-field">
                <span className="st-field__label">{institutionField("contact_person", "Contact Person").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <UserCircle size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="text"
                    placeholder={institutionField("contact_person", "Contact Person", "e.g. Prof. David Miller").placeholder}
                    value={institution.contact_person}
                    onChange={(e) => setInstitution({ ...institution, contact_person: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>

              <label className="st-field">
                <span className="st-field__label">{institutionField("email", "Email Address").label} <em>*</em></span>
                <span className="st-field__wrap">
                  <Mail size={18} className="st-field__icon" aria-hidden="true" />
                  <input
                    type="email"
                    placeholder={institutionField("email", "Email Address", "e.g. admissions@oxford.edu").placeholder}
                    value={institution.email}
                    onChange={(e) => setInstitution({ ...institution, email: e.target.value })}
                    disabled={submitting}
                    required
                  />
                </span>
              </label>
            </div>

            <div className="st-radio-group">
              <span className="st-fieldset__sub">{institutionField("category", "Institution Category").label} <em>*</em></span>
              <div className="st-radio-grid">
                {options("institution-contact", "category", INSTITUTION_CATEGORIES).map((cat) => (
                  <label key={cat} className="st-radio-card">
                    <input
                      type="radio"
                      name="institution_category"
                      value={cat}
                      checked={institution.category === cat}
                      onChange={(e) => setInstitution({ ...institution, category: e.target.value })}
                      disabled={submitting}
                    />
                    <span>{cat}</span>
                  </label>
                ))}
              </div>
            </div>
          </fieldset>

          <fieldset className="st-fieldset">
            <legend>{institutionField("programs", "Programs / Fields Offered").label}</legend>
            <div className="st-check-grid">
              {options("institution-contact", "programs", INSTITUTION_PROGRAMS).map((item) => (
                <label key={item} className="st-check-card">
                  <input
                    type="checkbox"
                    checked={institution.programs.includes(item)}
                    onChange={() =>
                      setInstitution({ ...institution, programs: toggleItem(institution.programs, item) })
                    }
                    disabled={submitting}
                  />
                  <span>{item}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="st-fieldset">
            <legend>{institutionField("media", "Media & Information Submission").label}</legend>
            <div className="st-check-grid">
              {options("institution-contact", "media", INSTITUTION_MEDIA).map((item) => (
                <label key={item} className="st-check-card">
                  <input
                    type="checkbox"
                    checked={institution.media.includes(item)}
                    onChange={() =>
                      setInstitution({ ...institution, media: toggleItem(institution.media, item) })
                    }
                    disabled={submitting}
                  />
                  <span>{item}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="st-fieldset">
            <legend>{institutionField("about_section", "About Your Institution").label}</legend>
            <label className="st-field">
              <span className="st-field__label">{institutionField("about", "Why should students explore your institution?").label}</span>
              <span className="st-field__wrap st-field__wrap--textarea">
                <textarea
                  placeholder={institutionField("about", "Why should students explore your institution?", "Share a compelling overview of your academic programs, campus culture, infrastructure...").placeholder}
                  value={institution.about}
                  onChange={(e) => setInstitution({ ...institution, about: e.target.value })}
                  disabled={submitting}
                  rows={5}
                />
              </span>
            </label>
          </fieldset>

          <TurnstileWidget onToken={setTurnstileToken} />

          <button type="submit" className="st-submit" disabled={submitting}>
            {submitting ? (
              <><LoaderCircle className="spin" size={18} /> Submitting…</>
            ) : (
              <><Send size={18} /> {institutionForm?.submit_label || "Submit Form"}</>
            )}
          </button>

          <p className="st-contact__footnote">
            {institutionField("footnote", "AdmissionTeam — Connecting students with authentic educational information.").label}
          </p>
        </form>
      )}
    </div>
  );
}
