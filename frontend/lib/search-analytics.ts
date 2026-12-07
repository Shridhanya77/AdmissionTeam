export type SearchEventName =
  | "search_opened"
  | "search_query_submitted"
  | "search_autocomplete_selected"
  | "filter_applied"
  | "filter_cleared"
  | "school_compared"
  | "compare_opened"
  | "voice_started"
  | "voice_completed";

const CONSENT_KEY = "boardingeu:search-analytics-consent";
const SESSION_KEY = "boardingeu:search-analytics-session";
const CONSENT_COOKIE = "boardingeu_analytics_consent";
export const CONSENT_UPDATED_EVENT = "boardingeu:analytics-consent-updated";
let sessionConsentOverride: "accepted" | "declined" | null = null;

function parseConsent(value: string | null | undefined): "accepted" | "declined" | null {
  if (value === "accepted-v2") return "accepted";
  if (value === "declined-v2") return "declined";
  return null;
}

export function getSearchAnalyticsConsent(): "accepted" | "declined" | null {
  if (typeof window === "undefined") return null;
  if (sessionConsentOverride) return sessionConsentOverride;
  const readCookie = () => {
    const cookie = document.cookie
      .split(";")
      .map((part) => part.trim())
      .find((part) => part.startsWith(`${CONSENT_COOKIE}=`))
      ?.slice(CONSENT_COOKIE.length + 1);
    return parseConsent(cookie);
  };
  try {
    const value = window.localStorage.getItem(CONSENT_KEY);
    return parseConsent(value) ?? readCookie();
  } catch {
    return readCookie();
  }
}

export function setSearchAnalyticsConsent(value: "accepted" | "declined") {
  if (typeof window === "undefined") return;
  sessionConsentOverride = value;
  let persisted = false;
  const storedValue = `${value}-v2`;
  try {
    window.localStorage.setItem(CONSENT_KEY, storedValue);
    persisted = true;
  } catch {
    // Use the first-party cookie below when mobile/private browsing blocks storage.
  }
  try {
    document.cookie = `${CONSENT_COOKIE}=${storedValue}; Path=/; Max-Age=31536000; SameSite=Lax${window.location.protocol === "https:" ? "; Secure" : ""}`;
    persisted = document.cookie
      .split(";")
      .map((part) => part.trim())
      .some((part) => part === `${CONSENT_COOKIE}=${storedValue}`) || persisted;
  } catch {
    if (!persisted) throw new Error("Your analytics preference could not be saved in this browser.");
  }
  window.dispatchEvent(new Event(CONSENT_UPDATED_EVENT));
  if (!persisted) throw new Error("Your analytics preference could not be saved in this browser.");
}

export function trackSearchEvent(
  name: SearchEventName,
  props: Record<string, string | number | boolean | string[]> = {},
  sendImmediately = false
) {
  if (
    typeof window === "undefined" ||
    getSearchAnalyticsConsent() !== "accepted"
  ) {
    return;
  }

  let sessionId: string | null = null;
  try {
    sessionId = window.sessionStorage.getItem(SESSION_KEY);
    if (!sessionId) {
      sessionId = window.crypto.randomUUID();
      window.sessionStorage.setItem(SESSION_KEY, sessionId);
    }
  } catch {
    return;
  }

  window.dispatchEvent(
    new CustomEvent("boardingeu:search-analytics", {
      detail: {
        name,
        props,
        sessionId,
        timestamp: new Date().toISOString(),
        sendImmediately,
      },
    })
  );
}
