"use client";

import { useEffect, useRef } from "react";
import { useAuth } from "@/lib/auth";
import { dashboards, schools } from "@/lib/api";
import { CONSENT_UPDATED_EVENT, getSearchAnalyticsConsent } from "@/lib/search-analytics";
import { readRecentSchoolIds, saveRecentSchoolIds } from "@/lib/recent-schools";
import {
  LOCATION_ACTIVITY_ERROR_EVENT,
  recordLocationActivity,
  type ActivityLocation,
} from "@/lib/location-activity";

export default function RecentSchoolTracker({
  schoolId,
  schoolSlug,
  location,
}: {
  schoolId: string;
  schoolSlug: string;
  location: ActivityLocation | null;
}) {
  const { status, user } = useAuth();
  const recordedSchoolIds = useRef(new Set<string>());

  useEffect(() => {
    if (status === "authenticated" && user?.role === "PARENT") {
      dashboards.trackRecentlyViewedSchool(schoolId).catch((reason: unknown) => {
        console.error("Could not sync recently viewed school history.", reason);
      });
    }

    function recordConsentedActivity() {
      if (
        getSearchAnalyticsConsent() !== "accepted" ||
        recordedSchoolIds.current.has(schoolId)
      ) {
        return;
      }
      recordedSchoolIds.current.add(schoolId);
      if (location) {
        try {
          recordLocationActivity({
            kind: "school_profile_view",
            location,
            occurred_at: new Date().toISOString(),
            school_slug: schoolSlug,
          });
        } catch (reason) {
          const message = reason instanceof Error
            ? reason.message
            : "Location activity could not be saved on this device.";
          console.error("Could not save this school view to location activity.", reason);
          window.dispatchEvent(
            new CustomEvent(LOCATION_ACTIVITY_ERROR_EVENT, { detail: { message } }),
          );
        }
      }
      schools.trackEngagement(schoolId, "SCHOOL_VIEW").catch((reason: unknown) => {
        console.error("Could not record this school view.", reason);
      });
      try {
        saveRecentSchoolIds([schoolId, ...readRecentSchoolIds()]);
      } catch (reason) {
        console.error("Could not save this school to recently viewed history.", reason);
      }
    }

    recordConsentedActivity();
    window.addEventListener(CONSENT_UPDATED_EVENT, recordConsentedActivity);
    return () => {
      window.removeEventListener(CONSENT_UPDATED_EVENT, recordConsentedActivity);
    };
  }, [location, schoolId, schoolSlug, status, user?.role]);

  return null;
}
