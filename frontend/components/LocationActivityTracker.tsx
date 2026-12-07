"use client";

import { useEffect, useMemo, useState } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { fetchAllPages, geography, type StateListItem } from "@/lib/api";
import {
  LOCATION_ACTIVITY_ERROR_EVENT,
  recordLocationActivity,
  type ActivityLocation,
} from "@/lib/location-activity";
import type { LocationCategory } from "@/lib/location-preferences";
import {
  CONSENT_UPDATED_EVENT,
  getSearchAnalyticsConsent,
} from "@/lib/search-analytics";
import { toSeoSlug } from "@/lib/seo-slugs";

function activityCategory(pathname: string, search: URLSearchParams): LocationCategory {
  if (pathname.startsWith("/colleges/")) {
    return search.get("category") === "management"
      ? "MANAGEMENT_COLLEGE"
      : "ENGINEERING_COLLEGE";
  }
  return "BOARDING_SCHOOL";
}

function locationForRoute(
  pathname: string,
  search: URLSearchParams,
  states: StateListItem[],
): ActivityLocation | null {
  const statesBySlug = new Map<string, StateListItem>();
  const statesById = new Map(states.map((state) => [state.state_id, state]));
  for (const state of states) {
    statesBySlug.set(toSeoSlug(state.slug || state.state_name), state);
    statesBySlug.set(toSeoSlug(state.state_name), state);
  }

  const explicitState = search.get("state_slug") || search.get("state");
  let state = explicitState
    ? statesBySlug.get(toSeoSlug(explicitState)) ?? statesById.get(explicitState)
    : undefined;

  if (!state && !pathname.startsWith("/colleges/") && !pathname.startsWith("/schools/")) {
    const segments = pathname.split("/").filter(Boolean);
    state = segments
      .map((segment) => statesBySlug.get(toSeoSlug(segment)))
      .find((match): match is StateListItem => Boolean(match));
  }
  if (!state) return null;

  return {
    country_id: state.country_id,
    state_id: state.state_id,
    state_name: state.state_name,
    state_slug: state.slug || toSeoSlug(state.state_name),
    city_id: null,
    city_name: null,
    city_slug: null,
    category: activityCategory(pathname, search),
  };
}

function reportStorageError(reason: unknown) {
  const message = reason instanceof Error
    ? reason.message
    : "Location activity could not be saved on this device.";
  window.dispatchEvent(
    new CustomEvent(LOCATION_ACTIVITY_ERROR_EVENT, { detail: { message } }),
  );
}

export default function LocationActivityTracker() {
  const pathname = usePathname() ?? "/";
  const searchParams = useSearchParams();
  const search = searchParams.toString();
  const [consent, setConsent] = useState<"accepted" | "declined" | null>(null);
  const [states, setStates] = useState<StateListItem[]>([]);

  useEffect(() => {
    const syncConsent = () => setConsent(getSearchAnalyticsConsent());
    syncConsent();
    window.addEventListener(CONSENT_UPDATED_EVENT, syncConsent);
    return () => window.removeEventListener(CONSENT_UPDATED_EVENT, syncConsent);
  }, []);

  useEffect(() => {
    if (consent !== "accepted") {
      setStates([]);
      return;
    }
    let cancelled = false;
    const controller = new AbortController();
    const timeoutId = window.setTimeout(
      () => controller.abort(new Error("Location activity could not load state details in time.")),
      12_000,
    );
    geography.states({ signal: controller.signal })
      .then((page) => fetchAllPages(page, 500, { signal: controller.signal }))
      .then((rows) => {
        if (!cancelled) setStates(rows.filter((state) => state.status));
      })
      .catch((reason: unknown) => {
        if (!cancelled) reportStorageError(reason);
      })
      .finally(() => window.clearTimeout(timeoutId));
    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
      controller.abort();
    };
  }, [consent]);

  const activeLocation = useMemo(
    () => locationForRoute(pathname, new URLSearchParams(search), states),
    [pathname, search, states],
  );

  useEffect(() => {
    if (consent !== "accepted" || !activeLocation) return;

    let startedAt: number | null = null;
    const start = () => {
      if (startedAt === null && document.visibilityState === "visible") {
        startedAt = performance.now();
      }
    };
    const flush = () => {
      if (startedAt === null) return;
      const current = performance.now();
      const seconds = Math.floor((current - startedAt) / 1000);
      if (seconds > 0) {
        try {
          recordLocationActivity({
            kind: "active_time",
            location: activeLocation,
            occurred_at: new Date().toISOString(),
            active_seconds: seconds,
          });
          startedAt += seconds * 1000;
        } catch (reason) {
          reportStorageError(reason);
        }
      }
    };
    const onVisibilityChange = () => {
      if (document.visibilityState === "hidden") {
        flush();
        startedAt = null;
      } else {
        start();
      }
    };
    const onPageHide = () => {
      flush();
      startedAt = null;
    };

    start();
    const intervalId = window.setInterval(flush, 15_000);
    document.addEventListener("visibilitychange", onVisibilityChange);
    window.addEventListener("pagehide", onPageHide);
    return () => {
      if (getSearchAnalyticsConsent() === "accepted") flush();
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener("pagehide", onPageHide);
    };
  }, [activeLocation, consent]);

  return null;
}
