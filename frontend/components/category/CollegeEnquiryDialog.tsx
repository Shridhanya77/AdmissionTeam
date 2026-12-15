"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { CheckCircle2, Loader2, Send, X } from "lucide-react";
import {
  admissions,
  ApiError,
  type CollegeDetail,
  type NewEnquiryInput,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { isValidEmailAddress, normalizePhoneNumber } from "@/lib/contact-validation";
import CountryPhoneInput from "@/components/forms/CountryPhoneInput";
import TurnstileWidget from "@/components/TurnstileWidget";

const CollegeEnquiryContext = createContext<(() => void) | null>(null);

export function useCollegeEnquiry() {
  const open = useContext(CollegeEnquiryContext);
  if (!open) throw new Error("College enquiry button must be used inside its provider.");
  return open;
}

export default function CollegeEnquiryProvider({
  college,
  children,
  initialOpen = false,
}: {
  college: CollegeDetail;
  children: ReactNode;
  initialOpen?: boolean;
}) {
  const [isOpen, setIsOpen] = useState(initialOpen);
  const open = useCallback(() => setIsOpen(true), []);
  const value = useMemo(() => open, [open]);

  useEffect(() => {
    if (initialOpen) return;
    const url = new URL(window.location.href);
    if (url.searchParams.get("enquiry") !== "1") return;
    setIsOpen(true);
    window.history.replaceState(window.history.state, "", url.pathname);
  }, [initialOpen]);

  return (
    <CollegeEnquiryContext.Provider value={value}>
      {children}
      <CollegeEnquiryDialog
        college={college}
        open={isOpen}
        onClose={() => setIsOpen(false)}
      />
    </CollegeEnquiryContext.Provider>
  );
}

function CollegeEnquiryDialog({
  college,
  open,
  onClose,
}: {
  college: CollegeDetail;
  open: boolean;
  onClose: () => void;
}) {
  const { user } = useAuth();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [programId, setProgramId] = useState("");
  const [message, setMessage] = useState("");
  const [turnstileToken, setTurnstileToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    setName(`${user?.first_name ?? ""} ${user?.last_name ?? ""}`.trim());
    setEmail(user?.email ?? "");
    setPhone(user?.phone ?? "");
    setProgramId("");
    setMessage("");
    setError(null);
    setResult(null);
    setSubmitting(false);
  }, [open, user]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const normalizedPhone = normalizePhoneNumber(phone);
    if (!name.trim() || !normalizedPhone) {
      setError("Enter your name and a valid phone number so the college can contact you.");
      return;
    }
    if (email.trim() && !isValidEmailAddress(email)) {
      setError("Enter a valid email address.");
      return;
    }

    const payload: NewEnquiryInput = {
      college: college.college_id,
      college_program: programId || undefined,
      parent_full_name: name.trim(),
      parent_email: email.trim(),
      parent_phone: normalizedPhone,
      source: "WEBSITE",
      priority: "MEDIUM",
      message: message.trim(),
      cf_turnstile_token: turnstileToken,
    };

    setSubmitting(true);
    try {
      const created = await admissions.createEnquiry(payload);
      setResult(created.enquiry_code);
    } catch (reason: unknown) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "We couldn't send your enquiry right now. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="enquiry-dialog"
      aria-label={`Enquire about ${college.college_name}`}
      onClose={onClose}
      onCancel={onClose}
    >
      <button
        className="enquiry-dialog__close"
        type="button"
        aria-label="Close enquiry form"
        onClick={() => dialogRef.current?.close()}
      >
        <X size={20} aria-hidden />
      </button>
      {result ? (
        <div className="enquiry-dialog__success" role="status">
          <CheckCircle2 size={26} aria-hidden />
          <h2>Enquiry sent</h2>
          <p>
            Your enquiry has been shared with {college.college_name} and AdmissionTeam.
            Your reference is <strong>{result}</strong>.
          </p>
          <button className="primary-button" type="button" onClick={() => dialogRef.current?.close()}>
            Close
          </button>
        </div>
      ) : (
        <>
          <header className="enquiry-dialog__head">
            <span className="section-eyebrow">COLLEGE ADMISSION ENQUIRY</span>
            <h2>Let&apos;s plan your next step</h2>
            <p>{college.college_name}</p>
          </header>
          <form className="enquiry-dialog__form enquiry-dialog__form--college" onSubmit={submit} noValidate>
            {error && <p className="enquiry-dialog__error" role="alert">{error}</p>}
            <div className="enquiry-dialog__body enquiry-dialog__body--college">
              <div
                className={`enquiry-dialog__grid${college.programs.length ? "" : " enquiry-dialog__grid--single"}`}
              >
                <label className="field">
                  <span className="field__label">Your name <em>*</em></span>
                  <span className="field__wrap">
                    <input
                      autoComplete="name"
                      value={name}
                      onChange={(event) => setName(event.target.value)}
                      disabled={submitting}
                      placeholder="Your full name"
                      required
                    />
                  </span>
                </label>
                <label className="field">
                  <span className="field__label">Email address</span>
                  <span className="field__wrap">
                    <input
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                      disabled={submitting}
                      placeholder="you@example.com"
                    />
                  </span>
                </label>
                <div className="enquiry-dialog__phone">
                  <CountryPhoneInput
                    id="college-enquiry-phone"
                    label="Phone number *"
                    value={phone}
                    onChange={setPhone}
                    disabled={submitting}
                  />
                </div>
                {college.programs.length > 0 && (
                  <label className="field">
                    <span className="field__label">Course of interest</span>
                    <span className="field__wrap">
                      <select
                        value={programId}
                        onChange={(event) => setProgramId(event.target.value)}
                        disabled={submitting}
                      >
                        <option value="">Not sure yet</option>
                        {college.programs.map((program) => (
                          <option key={program.program_id} value={program.program_id}>
                            {program.program_name}
                          </option>
                        ))}
                      </select>
                    </span>
                  </label>
                )}
              </div>
              <label className="field enquiry-dialog__field--wide">
                <span className="field__label">What would you like to know?</span>
                <span className="field__wrap">
                  <textarea
                    rows={4}
                    value={message}
                    onChange={(event) => setMessage(event.target.value)}
                    disabled={submitting}
                    maxLength={2000}
                    placeholder="Ask about admissions, eligibility, fees or campus life."
                  />
                </span>
              </label>
              <TurnstileWidget onToken={setTurnstileToken} />
            </div>
            <div className="enquiry-dialog__actions">
              <button className="primary-button" type="submit" disabled={submitting}>
                {submitting ? <><Loader2 size={16} className="spin" /> Sending…</> : <><Send size={16} /> Send enquiry</>}
              </button>
            </div>
          </form>
        </>
      )}
    </dialog>
  );
}
