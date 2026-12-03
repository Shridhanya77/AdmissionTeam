"use client";

import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import {
  admissions,
  ApiError,
  fetchAllPages,
  geography,
  schools,
  type CityListItem,
  type GradeListItem,
  type StateListItem,
} from "@/lib/api";
import { isValidEmailAddress, normalizePhoneNumber } from "@/lib/contact-validation";
import CountryPhoneInput from "@/components/forms/CountryPhoneInput";
import CounsellingLocationMultiSelect from "@/components/home/CounsellingLocationMultiSelect";
import { gradeSelectOptions } from "@/lib/grade-labels";
import TurnstileWidget from "@/components/TurnstileWidget";
import { useToast } from "@/components/ui/Toast";

type CounsellingTrack = "SCHOOL" | "ENGINEERING" | "MANAGEMENT";

export default function CounsellingSection() {
  const { toast } = useToast();
  const [track, setTrack] = useState<CounsellingTrack>("SCHOOL");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [gradeId, setGradeId] = useState("");
  const [courseInterest, setCourseInterest] = useState("");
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
    const type = new URLSearchParams(window.location.search).get("type")?.toLowerCase();
    if (type?.includes("engineering")) setTrack("ENGINEERING");
    if (type?.includes("management")) setTrack("MANAGEMENT");
  }, []);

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
    if (track === "SCHOOL" && !gradeId) {
      setError("Please select the class your child is applying for.");
      return;
    }
    const selectedStates = availableStates.filter((state) => stateIds.includes(state.state_id));
    if (!selectedStates.length) {
      setError("Please select at least one preferred state.");
      return;
    }
    const selectedCities = availableCities.filter((city) => cityIds.includes(city.city_id));
    if (!selectedCities.length) {
      setError("Please select at least one preferred city.");
      return;
    }
    setSubmitting(true);
    try {
      const result = await admissions.submitCounselling({
        parent_name: name.trim(),
        email: email.trim(),
        phone: digits,
        home_city: selectedCities[0].city_name,
        preferred_country: countryId,
        preferred_state: selectedStates[0].state_id,
        preferred_states: selectedStates.map((state) => state.state_id),
        preferred_cities: selectedCities.map((city) => city.city_id),
        grades: track === "SCHOOL" ? [gradeId] : [],
        boards: [],
        school_types: [],
        message:
          track === "SCHOOL"
            ? ""
            : [
                `Counselling track: ${track === "ENGINEERING" ? "Engineering colleges" : "Management colleges"}`,
                courseInterest.trim() ? `Course or degree: ${courseInterest.trim()}` : "",
              ]
                .filter(Boolean)
                .join("\n"),
        cf_turnstile_token: turnstileToken,
      });
      setSuccess(result.reference);
      toast(`Your counselling request has been submitted successfully. Reference: ${result.reference}.`, "success");
      setName("");
      setEmail("");
      setPhone("");
      setGradeId("");
      setCourseInterest("");
      setStateIds([]);
      setCityIds([]);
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
    <section className="home-section counselling" id="counselling">
      <div className="counselling__intro">
        <div className="section-eyebrow">PERSONAL GUIDANCE · NO COST</div>
        <h2>
          {track === "SCHOOL"
            ? "Make your next school decision with clarity."
            : "Make your next college decision with clarity."}
        </h2>
        <p>
          Tell us what matters to you. An AdmissionTeam counsellor will help you take the next step
          with confidence.
        </p>
        <ul className="counselling__benefits">
          <li>
            <span>01</span>
            <div>
              <strong>Share your preferences</strong>
              <p>Choose the locations and {track === "SCHOOL" ? "class" : "course"} you are exploring.</p>
            </div>
          </li>
          <li>
            <span>02</span>
            <div>
              <strong>Get a thoughtful shortlist</strong>
              <p>We help you compare relevant school and college options.</p>
            </div>
          </li>
          <li>
            <span>03</span>
            <div>
              <strong>Speak to a real counsellor</strong>
              <p>Get guidance without pressure or a service fee.</p>
            </div>
          </li>
        </ul>
        <div className="counselling__admin">
          <strong>Your details stay private</strong>
          <span>We use your information only to respond to this request.</span>
        </div>
      </div>

      <form className="counselling__form" onSubmit={onSubmit}>
        <h3>Request free counselling</h3>
        <p>Complete this short form and our team will contact you. Required fields are marked *.</p>

        <label>
          <span>What are you exploring? <span aria-hidden="true">*</span></span>
          <select
            value={track}
            required
            disabled={submitting}
            onChange={(event) => {
              const value = event.target.value;
              if (value === "SCHOOL" || value === "ENGINEERING" || value === "MANAGEMENT") {
                setTrack(value);
              }
            }}
          >
            <option value="SCHOOL">School admissions</option>
            <option value="ENGINEERING">Engineering colleges</option>
            <option value="MANAGEMENT">Management colleges</option>
          </select>
        </label>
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
          {submitting ? "Sending…" : "Get Free Counselling →"}
        </button>
        <p className="counselling__lock">
          We use your details only to respond to this counselling request.
        </p>
      </form>
    </section>
  );
}
