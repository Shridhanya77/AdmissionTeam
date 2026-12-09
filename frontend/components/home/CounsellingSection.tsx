"use client";

import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import {
  admissions,
  ApiError,
  colleges,
  fetchAllPages,
  geography,
  schools,
  type CollegeListItem,
  type CityListItem,
  type GradeListItem,
  type NewEnquiryInput,
  type StateListItem,
} from "@/lib/api";
import { isValidEmailAddress, normalizePhoneNumber } from "@/lib/contact-validation";
import CountryPhoneInput from "@/components/forms/CountryPhoneInput";
import CounsellingLocationMultiSelect from "@/components/home/CounsellingLocationMultiSelect";
import { gradeSelectOptions } from "@/lib/grade-labels";
import TurnstileWidget from "@/components/TurnstileWidget";
import { useToast } from "@/components/ui/Toast";
import { useCmsText } from "@/components/contact/CategoryContact";

type CounsellingTrack = "SCHOOL" | "ENGINEERING" | "MANAGEMENT";
type CounsellingTopic =
  | "general"
  | "engineering"
  | "management"
  | "course-selection"
  | "college-selection"
  | "enquiry";

const COUNSELLING_TOPICS: Record<CounsellingTopic, string> = {
  general: "General admission counselling",
  engineering: "Engineering admission counselling",
  management: "Management admission counselling",
  "course-selection": "Course selection guidance",
  "college-selection": "College selection assistance",
  enquiry: "Admission enquiry",
};

const COUNSELLING_TYPE_OPTIONS: { value: CounsellingTopic; label: string }[] = [
  { value: "general", label: "Admission counselling" },
  { value: "engineering", label: "Engineering admission counselling" },
  { value: "management", label: "Management admission counselling" },
  { value: "course-selection", label: "Course selection counselling" },
  { value: "college-selection", label: "College selection counselling" },
  { value: "enquiry", label: "Admission enquiry" },
];

type InstitutionOption = {
  id: string;
  name: string;
  place: string;
};

export default function CounsellingSection({ variant = "home" }: { variant?: "home" | "page" }) {
  const pageHeading = useCmsText("counselling-page-heading", "Admission & counselling forms");
  const pageDescription = useCmsText(
    "counselling-page-description",
    "Choose admission guidance, course or college selection support, or send an enquiry to a school or college.",
  );
  const schoolHeading = useCmsText("counselling-school-heading", "Find a clear next step for school.");
  const collegeHeading = useCmsText("counselling-college-heading", "Find a clear next step for college.");
  const { toast } = useToast();
  const [track, setTrack] = useState<CounsellingTrack>("SCHOOL");
  const [topic, setTopic] = useState<CounsellingTopic>("general");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [gradeId, setGradeId] = useState("");
  const [courseInterest, setCourseInterest] = useState("");
  const [institutionQuery, setInstitutionQuery] = useState("");
  const [institutionOptions, setInstitutionOptions] = useState<InstitutionOption[]>([]);
  const [selectedInstitution, setSelectedInstitution] = useState<InstitutionOption | null>(null);
  const [institutionLoading, setInstitutionLoading] = useState(false);
  const [institutionError, setInstitutionError] = useState<string | null>(null);
  const [countryId, setCountryId] = useState("");
  const [stateChoices, setStateChoices] = useState<StateListItem[]>([]);
  const [cityChoices, setCityChoices] = useState<CityListItem[]>([]);
  const [stateIds, setStateIds] = useState<string[]>([]);
  const [cityIds, setCityIds] = useState<string[]>([]);
  const [grades, setGrades] = useState<GradeListItem[]>([]);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const requestedTopic = params.get("topic")?.toLowerCase();
    const legacyType = params.get("type")?.toLowerCase();
    if (requestedTopic && requestedTopic in COUNSELLING_TOPICS) {
      const selectedTopic = requestedTopic as CounsellingTopic;
      setTopic(selectedTopic);
      if (selectedTopic === "engineering") setTrack("ENGINEERING");
      if (selectedTopic === "management") setTrack("MANAGEMENT");
      if (selectedTopic === "course-selection" || selectedTopic === "college-selection") {
        setTrack("ENGINEERING");
      }
    } else if (legacyType?.includes("engineering")) {
      setTrack("ENGINEERING");
      setTopic("engineering");
    } else if (legacyType?.includes("management")) {
      setTrack("MANAGEMENT");
      setTopic("management");
    }
  }, []);

  useEffect(() => {
    const search = institutionQuery.trim();
    if (topic !== "enquiry" || search.length < 2) {
      setInstitutionOptions([]);
      setInstitutionLoading(false);
      setInstitutionError(null);
      return;
    }

    let active = true;
    setInstitutionLoading(true);
    setInstitutionError(null);
    const request = track === "SCHOOL"
      ? schools.list({
          search,
          institution_category: "BOARDING_SCHOOL",
          status: true,
          page_size: 6,
          ordering: "school_name",
        }).then((page) => page.results.map((school) => ({
          id: school.school_id,
          name: school.school_name,
          place: [school.city_name, school.state_name].filter(Boolean).join(", "),
        })))
      : colleges.list({
          category: track,
          search,
          page_size: 6,
          ordering: "college_name",
        }).then((page) => page.results.map((college: CollegeListItem) => ({
          id: college.college_id,
          name: college.college_name,
          place: [college.city_name, college.state_name].filter(Boolean).join(", "),
        })));

    request
      .then((options) => {
        if (active) setInstitutionOptions(options);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        setInstitutionOptions([]);
        setInstitutionError(reason instanceof Error ? reason.message : "Could not load institutions.");
      })
      .finally(() => {
        if (active) setInstitutionLoading(false);
      });

    return () => {
      active = false;
    };
  }, [institutionQuery, topic, track]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      schools.grades().then((page) => fetchAllPages(page)),
      geography.countries().then((page) => fetchAllPages(page)),
      geography.states().then((page) => fetchAllPages(page, 1000)),
      geography.cities().then((page) => fetchAllPages(page, 1000)),
    ])
      .then(([gradeRows, countryRows, stateRows, cityRows]) => {
        if (cancelled) return;
        setGrades(gradeRows.filter((row) => row.status));
        const activeCountries = countryRows.filter((row) => row.status);
        const india = activeCountries.find((country) => country.country_name.toLowerCase() === "india");
        setCountryId(india?.country_id ?? activeCountries[0]?.country_id ?? "");
        setStateChoices(
          stateRows
            .filter((row) => row.status)
            .sort((left, right) => left.state_name.localeCompare(right.state_name)),
        );
        setCityChoices(cityRows
          .filter((row) => row.status)
          .sort((left, right) => left.city_name.localeCompare(right.city_name)));
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setOptionsError(reason instanceof Error ? reason.message : "Could not load counselling options.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const availableStates = useMemo(
    () => stateChoices.filter((state) => state.country_id === countryId),
    [countryId, stateChoices],
  );
  const availableCities = useMemo(
    () => cityChoices.filter((city) => city.country_id === countryId),
    [cityChoices, countryId],
  );

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    if (!name.trim()) {
      setError("Please enter your name.");
      return;
    }
    const digits = normalizePhoneNumber(phone);
    if (!digits) {
      setError("Enter your country code followed by exactly 10 phone number digits.");
      return;
    }
    if (email.trim() && !isValidEmailAddress(email)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (topic === "enquiry" && !selectedInstitution) {
      setError("Search for and select a school or college for your admission enquiry.");
      return;
    }
    if (topic !== "enquiry" && track === "SCHOOL" && !gradeId) {
      setError("Please select the class your child is applying for.");
      return;
    }
    const selectedStates = availableStates.filter((state) => stateIds.includes(state.state_id));
    if (topic !== "enquiry" && !selectedStates.length) {
      setError("Please select at least one preferred state.");
      return;
    }
    const selectedCities = availableCities.filter((city) => cityIds.includes(city.city_id));
    if (topic !== "enquiry" && !selectedCities.length) {
      setError("Please select at least one preferred city.");
      return;
    }
    setSubmitting(true);
    try {
      const requestMessage = [
        `Guidance topic: ${COUNSELLING_TOPICS[topic]}`,
        `Counselling track: ${track === "SCHOOL" ? "Boarding schools" : track === "ENGINEERING" ? "Engineering colleges" : "Management colleges"}`,
        courseInterest.trim() ? `Course or degree: ${courseInterest.trim()}` : "",
        selectedStates.length ? `Preferred states: ${selectedStates.map((state) => state.state_name).join(", ")}` : "",
        selectedCities.length ? `Preferred cities: ${selectedCities.map((city) => city.city_name).join(", ")}` : "",
      ].filter(Boolean).join("\n");
      const result = topic === "enquiry"
        ? await admissions.createEnquiry({
            ...(track === "SCHOOL"
              ? { school: selectedInstitution!.id }
              : { college: selectedInstitution!.id }),
            parent_full_name: name.trim(),
            parent_email: email.trim(),
            parent_phone: digits,
            source: "WEBSITE",
            priority: "MEDIUM",
            message: requestMessage,
            cf_turnstile_token: turnstileToken,
          } satisfies NewEnquiryInput)
        : await admissions.submitCounselling({
            parent_name: name.trim(),
            email: email.trim(),
            phone: digits,
            request_type: topic === "course-selection"
              ? "COURSE_SELECTION"
              : topic === "college-selection"
                ? "COLLEGE_SELECTION"
                : "ADMISSION_COUNSELLING",
            home_city: selectedCities[0].city_name,
            preferred_country: countryId,
            preferred_state: selectedStates[0].state_id,
            preferred_states: selectedStates.map((state) => state.state_id),
            preferred_cities: selectedCities.map((city) => city.city_id),
            grades: track === "SCHOOL" ? [gradeId] : [],
            boards: [],
            school_types: [],
            message: requestMessage,
            cf_turnstile_token: turnstileToken,
          });
      const reference = "enquiry_code" in result ? result.enquiry_code : result.reference;
      setSuccess(reference);
      toast(`Your ${topic === "enquiry" ? "admission enquiry" : "counselling request"} has been submitted. Reference: ${reference}.`, "success");
      setName("");
      setEmail("");
      setPhone("");
      setGradeId("");
      setCourseInterest("");
      setStateIds([]);
      setCityIds([]);
      setInstitutionQuery("");
      setInstitutionOptions([]);
      setSelectedInstitution(null);
    } catch (reason: unknown) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : reason instanceof Error
            ? reason.message
            : "We could not submit your request. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className={`home-section counselling${variant === "page" ? " counselling--page" : ""}`} id="counselling">
      <div className="counselling__intro">
        <div className="section-eyebrow">ADMISSIONTEAM · FREE GUIDANCE</div>
        <h2>
          {variant === "page"
            ? pageHeading
            : track === "SCHOOL"
            ? schoolHeading
            : collegeHeading}
        </h2>
        <p>
          {variant === "page"
            ? pageDescription
            : "Choose what you're exploring and where. Our counsellor will follow up with relevant guidance."}
        </p>
      </div>

      <form className="counselling__form" onSubmit={onSubmit}>
        <h3>{topic === "enquiry" ? "Admission enquiry" : COUNSELLING_TOPICS[topic]}</h3>
        <p>{topic === "enquiry" ? "Select an institution and tell us how to reach you." : "Share a few details so we can connect you with the right team."}</p>
        <div className="counselling__tracks" role="group" aria-label="Choose an institution category">
          {([
            ["SCHOOL", "Boarding schools", "general"],
            ["ENGINEERING", "Engineering colleges", "engineering"],
            ["MANAGEMENT", "Management colleges", "management"],
          ] as const).map(([value, label, nextTopic]) => (
            <button
              type="button"
              key={value}
              className={track === value ? "is-selected" : ""}
              aria-pressed={track === value}
              disabled={submitting}
              onClick={() => {
                setTrack(value);
                setSelectedInstitution(null);
                setInstitutionQuery("");
                setInstitutionOptions([]);
                if (topic === "general" || topic === "engineering" || topic === "management") {
                  setTopic(nextTopic);
                }
              }}
            >
              {label}
            </button>
          ))}
        </div>
        <label>
          <span>What do you need help with?</span>
          <select
            value={topic}
            disabled={submitting}
            onChange={(event) => {
              const nextTopic = event.target.value as CounsellingTopic;
              setTopic(nextTopic);
              setSelectedInstitution(null);
              setInstitutionQuery("");
              setInstitutionOptions([]);
              if (nextTopic === "engineering") setTrack("ENGINEERING");
              if (nextTopic === "management") setTrack("MANAGEMENT");
              if ((nextTopic === "course-selection" || nextTopic === "college-selection") && track === "SCHOOL") {
                setTrack("ENGINEERING");
              }
            }}
          >
            {COUNSELLING_TYPE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </label>
        {topic === "enquiry" && (
          <div className="counselling__institution">
            <label>
              <span>Search for a {track === "SCHOOL" ? "boarding school" : "college"} <span aria-hidden="true">*</span></span>
              <input
                type="search"
                value={selectedInstitution?.name ?? institutionQuery}
                onChange={(event) => {
                  setSelectedInstitution(null);
                  setInstitutionQuery(event.target.value);
                }}
                placeholder="Type at least 2 characters"
                autoComplete="off"
                disabled={submitting}
              />
            </label>
            {institutionLoading && <p role="status">Searching institutions…</p>}
            {institutionError && <p className="counselling__error" role="alert">{institutionError}</p>}
            {!institutionLoading && !institutionError && institutionQuery.trim().length >= 2 && institutionOptions.length === 0 && (
              <p role="status">No matching institutions found.</p>
            )}
            {institutionOptions.length > 0 && !selectedInstitution && (
              <div className="counselling__institution-results" role="listbox" aria-label="Matching institutions">
                {institutionOptions.map((option) => (
                  <button
                    type="button"
                    key={option.id}
                    role="option"
                    aria-selected={false}
                    onClick={() => {
                      setSelectedInstitution(option);
                      setInstitutionQuery("");
                      setInstitutionOptions([]);
                    }}
                  >
                    <strong>{option.name}</strong>
                    <small>{option.place || "Location not published"}</small>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        <label>
          <span>Your name <span aria-hidden="true">*</span></span>
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder={track === "SCHOOL" ? "Parent's full name" : "Your full name"}
            autoComplete="name"
            enterKeyHint="next"
            required
            disabled={submitting}
          />
        </label>
        <label>
          <span>Email address</span>
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
            inputMode="email"
            enterKeyHint="next"
            maxLength={254}
            disabled={submitting}
          />
        </label>
        <CountryPhoneInput
          id="counselling-phone"
          label="WhatsApp number *"
          value={phone}
          onChange={setPhone}
          disabled={submitting}
        />
        <CounsellingLocationMultiSelect
          states={availableStates}
          cities={availableCities}
          selectedStateIds={stateIds}
          selectedCityIds={cityIds}
          onStatesChange={setStateIds}
          onCitiesChange={setCityIds}
          disabled={submitting || !countryId}
        />
        {track === "SCHOOL" ? (
          <label>
            <span>Class your child is applying for <span aria-hidden="true">*</span></span>
            <select
              value={gradeId}
              required
              disabled={submitting || !grades.length}
              onChange={(event) => setGradeId(event.target.value)}
            >
              <option value="">{optionsError ? "Classes unavailable" : grades.length ? "Choose a class" : "Loading classes…"}</option>
              {gradeSelectOptions(grades).map((grade) => (
                <option key={grade.grade_id} value={grade.grade_id}>{grade.grade_name}</option>
              ))}
            </select>
          </label>
        ) : (
          <label>
            <span>Course or degree of interest</span>
            <input
              value={courseInterest}
              onChange={(event) => setCourseInterest(event.target.value)}
              placeholder={track === "ENGINEERING" ? "e.g. Computer Science" : "e.g. MBA"}
              maxLength={200}
              disabled={submitting}
            />
          </label>
        )}
        {optionsError && <p className="counselling__error" role="alert">{optionsError}</p>}
        {error && <p className="counselling__error" role="alert">{error}</p>}
        {success && (
          <p className="counselling__ok" role="status">
            Request confirmed. Your counselling reference is <strong>{success}</strong>.
          </p>
        )}
        <TurnstileWidget onToken={setTurnstileToken} />
        <button type="submit" disabled={submitting}>
          {submitting ? "Sending…" : topic === "enquiry" ? "Send admission enquiry →" : "Get Free Counselling →"}
        </button>
        <p className="counselling__lock">
          Your details are used only to respond to this request.
        </p>
      </form>
    </section>
  );
}
