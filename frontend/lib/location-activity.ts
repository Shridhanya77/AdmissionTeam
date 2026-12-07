import type { LocationCategory } from "@/lib/location-preferences";

export const LOCATION_ACTIVITY_STORAGE_KEY = "admissionteam:location-activity:v1";
export const LOCATION_ACTIVITY_ERROR_EVENT = "admissionteam:location-activity-error";
export const LOCATION_ACTIVITY_RETENTION_DAYS = 60;
export const LOCATION_ACTIVITY_HALF_LIFE_DAYS = 14;
export const LOCATION_RECENT_LIMIT = 8;

export type ActivityLocation = {
  country_id: string;
  state_id: string;
  state_name: string;
  state_slug: string;
  city_id: string | null;
  city_name: string | null;
  city_slug: string | null;
  category: LocationCategory;
};

export type LocationActivityEvent = {
  kind: "state_selection" | "active_time" | "school_profile_view";
  location: ActivityLocation;
  occurred_at: string;
  active_seconds?: number;
  school_slug?: string;
};

export type LocationActivity = {
  version: 1;
  events: LocationActivityEvent[];
};

export type LocationRecommendation = ActivityLocation & {
  score: number;
  last_seen: string;
};

const DAY_MS = 24 * 60 * 60 * 1000;
const MAX_EVENTS = 2_000;
const SCHOOL_VIEW_DEDUPE_MS = 30 * 60 * 1000;
const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function normalizedString(value: unknown, maximum: number): string | null {
  if (typeof value !== "string") return null;
  const result = value.trim();
  return result.length > 0 && result.length <= maximum ? result : null;
}

function normalizedId(value: unknown, optional = false): string | null {
  if (optional && value === null) return null;
  return typeof value === "string" && UUID_PATTERN.test(value)
    ? value.toLowerCase()
    : null;
}

function normalizeLocation(value: unknown): ActivityLocation | null {
  if (!isRecord(value)) return null;
  const countryId = normalizedId(value.country_id);
  const stateId = normalizedId(value.state_id);
  const stateName = normalizedString(value.state_name, 100);
  const stateSlug = normalizedString(value.state_slug, 100);
  const cityId = normalizedId(value.city_id, true);
  const cityName = value.city_name === null ? null : normalizedString(value.city_name, 150);
  const citySlug = value.city_slug === null ? null : normalizedString(value.city_slug, 160);
  const category = value.category;

  if (
    !countryId ||
    !stateId ||
    !stateName ||
    !stateSlug ||
    cityId === null && value.city_id !== null ||
    (value.city_id !== null && (!cityName || !citySlug)) ||
    (value.city_name !== null && !cityName) ||
    (value.city_slug !== null && !citySlug) ||
    (category !== "BOARDING_SCHOOL" &&
      category !== "ENGINEERING_COLLEGE" &&
      category !== "MANAGEMENT_COLLEGE")
  ) {
    return null;
  }

  return {
    country_id: countryId,
    state_id: stateId,
    state_name: stateName,
    state_slug: stateSlug,
    city_id: cityId,
    city_name: cityName,
    city_slug: citySlug,
    category,
  };
}

function normalizeEvent(value: unknown, now: number): LocationActivityEvent | null {
  if (!isRecord(value)) return null;
  const location = normalizeLocation(value.location);
  const timestamp = typeof value.occurred_at === "string"
    ? Date.parse(value.occurred_at)
    : Number.NaN;
  if (
    !location ||
    !Number.isFinite(timestamp) ||
    timestamp > now + 5 * 60 * 1000 ||
    timestamp < now - LOCATION_ACTIVITY_RETENTION_DAYS * DAY_MS
  ) {
    return null;
  }

  if (value.kind === "active_time") {
    const activeSeconds = value.active_seconds;
    if (
      typeof activeSeconds !== "number" ||
      !Number.isFinite(activeSeconds) ||
      activeSeconds <= 0 ||
      activeSeconds > 24 * 60 * 60
    ) {
      return null;
    }
    return {
      kind: "active_time",
      location,
      occurred_at: new Date(timestamp).toISOString(),
      active_seconds: Math.floor(activeSeconds),
    };
  }

  if (value.kind === "state_selection") {
    return {
      kind: "state_selection",
      location,
      occurred_at: new Date(timestamp).toISOString(),
    };
  }

  if (value.kind === "school_profile_view") {
    const schoolSlug = normalizedString(value.school_slug, 180);
    if (!schoolSlug) return null;
    return {
      kind: "school_profile_view",
      location,
      occurred_at: new Date(timestamp).toISOString(),
      school_slug: schoolSlug,
    };
  }

  return null;
}

export function emptyLocationActivity(): LocationActivity {
  return { version: 1, events: [] };
}

export function normalizeLocationActivity(
  value: unknown,
  now = Date.now(),
): LocationActivity {
  if (!isRecord(value) || value.version !== 1 || !Array.isArray(value.events)) {
    return emptyLocationActivity();
  }
  const events = value.events
    .map((event) => normalizeEvent(event, now))
    .filter((event): event is LocationActivityEvent => event !== null)
    .sort((left, right) => left.occurred_at.localeCompare(right.occurred_at))
    .slice(-MAX_EVENTS);
  return { version: 1, events };
}

export function appendLocationActivity(
  activity: LocationActivity,
  event: LocationActivityEvent,
  now = Date.now(),
): LocationActivity {
  const current = normalizeLocationActivity(activity, now);
  const timestamp = Date.parse(event.occurred_at);
  const normalizedEvent = normalizeEvent(event, now);
  if (!normalizedEvent) return current;

  if (normalizedEvent.kind === "active_time") {
    const day = normalizedEvent.occurred_at.slice(0, 10);
    const matchingIndex = current.events.findIndex((existing) =>
      existing.kind === "active_time" &&
      existing.location.state_id === normalizedEvent.location.state_id &&
      existing.location.category === normalizedEvent.location.category &&
      existing.occurred_at.slice(0, 10) === day,
    );
    if (matchingIndex >= 0) {
      const previous = current.events[matchingIndex]!;
      current.events[matchingIndex] = {
        ...previous,
        location: normalizedEvent.location,
        occurred_at: normalizedEvent.occurred_at,
        active_seconds: (previous.active_seconds ?? 0) + (normalizedEvent.active_seconds ?? 0),
      };
      return normalizeLocationActivity(current, now);
    }
  }

  if (normalizedEvent.kind === "school_profile_view") {
    const duplicate = current.events.some((existing) =>
      existing.kind === "school_profile_view" &&
      existing.location.state_id === normalizedEvent.location.state_id &&
      existing.school_slug === normalizedEvent.school_slug &&
      timestamp - Date.parse(existing.occurred_at) < SCHOOL_VIEW_DEDUPE_MS &&
      timestamp >= Date.parse(existing.occurred_at),
    );
    if (duplicate) return current;
  }

  return normalizeLocationActivity(
    { version: 1, events: [...current.events, normalizedEvent] },
    now,
  );
}

export function recentLocationSelections(
  activity: LocationActivity,
): LocationActivityEvent[] {
  const seen = new Set<string>();
  const recent: LocationActivityEvent[] = [];
  for (const event of [...activity.events].reverse()) {
    if (event.kind !== "state_selection") continue;
    const key = `${event.location.state_id}:${event.location.city_id ?? ""}`;
    if (seen.has(key)) continue;
    seen.add(key);
    recent.push(event);
    if (recent.length >= LOCATION_RECENT_LIMIT) break;
  }
  return recent;
}

export function rankLocationActivity(
  activity: LocationActivity,
  now = Date.now(),
): LocationRecommendation[] {
  const byState = new Map<string, LocationRecommendation>();
  for (const event of activity.events) {
    const occurredAt = Date.parse(event.occurred_at);
    const ageDays = Math.max(now - occurredAt, 0) / DAY_MS;
    const recency = Math.pow(0.5, ageDays / LOCATION_ACTIVITY_HALF_LIFE_DAYS);
    const eventScore = event.kind === "state_selection"
      ? 1
      : event.kind === "school_profile_view"
        ? 3
        : (event.active_seconds ?? 0) / 30;
    const current = byState.get(event.location.state_id) ?? {
      ...event.location,
      score: 0,
      last_seen: event.occurred_at,
    };
    current.score += eventScore * recency;
    if (event.occurred_at > current.last_seen) {
      current.last_seen = event.occurred_at;
      current.city_id = event.location.city_id;
      current.city_name = event.location.city_name;
      current.city_slug = event.location.city_slug;
      current.category = event.location.category;
    }
    byState.set(event.location.state_id, current);
  }
  return [...byState.values()].sort(
    (left, right) => right.score - left.score || right.last_seen.localeCompare(left.last_seen),
  );
}

export function readLocationActivity(): LocationActivity {
  const raw = window.localStorage.getItem(LOCATION_ACTIVITY_STORAGE_KEY);
  if (!raw) return emptyLocationActivity();
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    throw new Error("Saved location activity could not be read. Clear the history to continue.");
  }
  const normalized = normalizeLocationActivity(value);
  if (JSON.stringify(normalized) !== JSON.stringify(value)) {
    window.localStorage.setItem(
      LOCATION_ACTIVITY_STORAGE_KEY,
      JSON.stringify(normalized),
    );
  }
  return normalized;
}

export function saveLocationActivity(activity: LocationActivity): void {
  window.localStorage.setItem(
    LOCATION_ACTIVITY_STORAGE_KEY,
    JSON.stringify(normalizeLocationActivity(activity)),
  );
}

export function recordLocationActivity(
  event: LocationActivityEvent,
): LocationActivity {
  const next = appendLocationActivity(readLocationActivity(), event);
  saveLocationActivity(next);
  return next;
}

export function clearLocationActivity(): void {
  window.localStorage.removeItem(LOCATION_ACTIVITY_STORAGE_KEY);
}
