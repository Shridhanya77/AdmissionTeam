"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { apiErrorMessage, auth } from "@/lib/api";
import { dashboardPathForRole, persistAuthTokens, useAuth } from "@/lib/auth";

function OtpVerification() {
  const params = useSearchParams();
  const router = useRouter();
  const { reloadMe } = useAuth();
  const purpose = params.get("purpose") === "register" ? "register" : "login";
  const requestedNext = params.get("next") || "";
  const nextPath = requestedNext.startsWith("/") && !requestedNext.startsWith("//")
    ? requestedNext
    : "";
  const [email, setEmail] = useState(params.get("email") || "");
  const [otp, setOtp] = useState("");
  const [devCode, setDevCode] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [applicationPending, setApplicationPending] = useState(false);
  const [seconds, setSeconds] = useState(60);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const stored = window.sessionStorage.getItem("admissionteam.debug_otp") || "";
    if (stored) {
      setDevCode(stored);
      setOtp(stored);
      window.sessionStorage.removeItem("admissionteam.debug_otp");
    }
  }, []);

  useEffect(() => {
    if (seconds <= 0) return;
    const timer = window.setTimeout(() => setSeconds((value) => value - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [seconds]);

  async function verify(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const result = await auth.verifyOtp({ email: email.trim(), otp, purpose });
      if (result.application_pending) {
        setApplicationPending(true);
        setMessage(result.detail || "Your school application is awaiting admin approval.");
        return;
      }
      if (!result.access || !result.refresh) {
        setMessage(result.detail || "That code could not be verified.");
        return;
      }
      persistAuthTokens({ access: result.access, refresh: result.refresh });
      const me = await reloadMe();
      router.push(nextPath || dashboardPathForRole(me?.role));
    } catch (reason) {
      setMessage(apiErrorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    setMessage(null);
    try {
      const result = await auth.resendOtp({ email: email.trim(), purpose });
      setMessage(result.detail);
      if (result.debug_code) {
        setDevCode(result.debug_code);
        setOtp(result.debug_code);
      }
      setSeconds(60);
    } catch (reason) {
      setMessage(apiErrorMessage(reason));
    }
  }

  return (
    <main className="account-page">
      <section className="account-card otp-card">
        <h1>Enter your verification code</h1>
        <p>We sent a six-digit code to your email. It expires in five minutes.</p>
        {devCode ? (
          <p role="status">
            Development code (email provider not used): <strong>{devCode}</strong>
          </p>
        ) : null}
        {!applicationPending && <form onSubmit={verify}>
          <label>
            Email
            <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          </label>
          <label>
            Verification code
            <input
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              value={otp}
              onChange={(event) => setOtp(event.target.value.replace(/\D/g, "").slice(0, 6))}
              required
            />
          </label>
          <button className="primary-button" type="submit" disabled={busy || otp.length !== 6}>Verify code</button>
        </form>}
        {!applicationPending && (
          <button type="button" disabled={seconds > 0} onClick={() => void resend()}>
            {seconds > 0 ? `Resend code in ${seconds}s` : "Resend code"}
          </button>
        )}
        {message && <p role="status">{message}</p>}
        <p><Link href="/login">Back to sign in</Link></p>
      </section>
    </main>
  );
}

export default function VerifyOtpPage() {
  return (
    <Suspense fallback={<main className="account-page"><p>Loading…</p></main>}>
      <OtpVerification />
    </Suspense>
  );
}
