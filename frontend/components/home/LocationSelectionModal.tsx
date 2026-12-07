"use client";

import Image from "next/image";
import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, Clock3, MapPin, Search, Trash2, X } from "lucide-react";
import {
  apiErrorMessage,
  colleges,
  fetchAllPages,
  geography,
  schools,
  type CityListItem,
  type CollegeListItem,
  type SchoolListItem,
  type StateListItem,
} from "@/lib/api";
import { schoolCoverImageUrl } from "@/lib/school-media";
import {
  collegeDirectoryPath,
} from "@/lib/college-urls";
import {
  clearLocationActivity,
  emptyLocationActivity,
  LOCATION_ACTIVITY_ERROR_EVENT,
  rankLocationActivity,
  readLocationActivity,
  recentLocationSelections,
  recordLocationActivity,
  type ActivityLocation,
  type LocationActivity,
} from "@/lib/location-activity";
import {
  CONSENT_UPDATED_EVENT,
  getSearchAnalyticsConsent,
  setSearchAnalyticsConsent,
} from "@/lib/search-analytics";
import {
  createLocationPreferences,
  normalizeLocationPreferences,
  type LastSelectedLocation,
  type LocationCategory,
  type LocationPreferences,
} from "@/lib/location-preferences";
import { clearRecentSchoolIds } from "@/lib/recent-schools";
import { placeListingPath } from "@/lib/school-urls";
import { toSeoSlug } from "@/lib/seo-slugs";

const CATEGORY_OPTIONS: { value: LocationCategory; label: string }[] = [
  { value: "BOARDING_SCHOOL", label: "Boarding Schools" },
  { value: "ENGINEERING_COLLEGE", label: "Engineering Colleges" },
  { value: "MANAGEMENT_COLLEGE", label: "Management Colleges" },
];

type Props = {
  open: boolean;
  initialCategory?: LocationCategory;
  onClose: () => void;
};

type LocationChoice = {
  kind: "state" | "city";
  location: ActivityLocation;
  label: string;
  subtitle: string;
  count: number;
};

type CoverItem = SchoolListItem | CollegeListItem;

function categoryCount(
  location: StateListItem | CityListItem,
  category: LocationCategory,
): number {
  if (category === "BOARDING_SCHOOL") {
    return location.boarding_schools_count ?? location.schools_count ?? 0;
  }
  if (category === "ENGINEERING_COLLEGE") {
    return location.engineering_colleges_count ?? 0;
  }
  return location.management_colleges_count ?? 0;
}

function categoryLabel(category: LocationCategory): string {
  return CATEGORY_OPTIONS.find((option) => option.value === category)?.label ?? "Schools";
}

function activityLocation(
  state: StateListItem,
  category: LocationCategory,
  city?: CityListItem,
): ActivityLocation {
  return {
    country_id: state.country_id,
    state_id: state.state_id,
    state_name: state.state_name,
    state_slug: state.slug || toSeoSlug(state.state_name),
    city_id: city?.city_id ?? null,
    city_name: city?.city_name ?? null,
    city_slug: city?.slug ?? null,
    category,
  };
}

function choiceForState(state: StateListItem, category: LocationCategory): LocationChoice {
  const count = categoryCount(state, category);
  return {
    kind: "state",
    location: activityLocation(state, category),
    label: state.state_name,
    subtitle: `${count.toLocaleString("en-IN")} ${categoryLabel(category).toLowerCase()}`,
    count,
  };
}

function choiceForCity(city: CityListItem, category: LocationCategory): LocationChoice {
  const count = categoryCount(city, category);
  return {
    kind: "city",
    location: {
      country_id: city.country_id,
      state_id: city.state_id,
      state_name: city.state_name,
      state_slug: city.state_slug || toSeoSlug(city.state_name),
      city_id: city.city_id,
      city_name: city.city_name,
      city_slug: city.slug || toSeoSlug(city.city_name),
      category,
    },
    label: city.city_name,
    subtitle: `${city.state_name} · ${count.toLocaleString("en-IN")} ${categoryLabel(category).toLowerCase()}`,
    count,
  };
}

function coverFor(item: CoverItem): string {
  return "school_id" in item
    ? schoolCoverImageUrl(item)
    : item.cover_image_url || "";
}

function schoolProfileCoverByState(items: CoverItem[]): Record<string, string> {
  const covers: Record<string, string> = {};
  for (const item of items) {
    const stateSlug = "school_id" in item
      ? item.state_slug || toSeoSlug(item.state_name)
      : toSeoSlug(item.state_name);
    const image = coverFor(item);
    if (image && !covers[stateSlug]) covers[stateSlug] = image;
  }
  return covers;
}

function lastSelectionFromActivity(location: ActivityLocation): LastSelectedLocation {
  return {
    ...location,
    updated_at: new Date().toISOString(),
  };
}

function locationHref(location: ActivityLocation): string {
  if (location.category === "BOARDING_SCHOOL") {
    return placeListingPath({
      countrySlug: "india",
      stateSlug: location.state_slug,
      citySlug: location.city_slug ?? undefined,
      category: "residential-school",
    });
  }

  return collegeDirectoryPath(
    location.category === "ENGINEERING_COLLEGE" ? "ENGINEERING" : "MANAGEMENT",
    {
      state: location.state_slug,
      city: location.city_slug || undefined,
    },
  );
}

function storageErrorMessage(reason: unknown): string {
  return reason instanceof Error
    ? reason.message
    : "Location history could not be saved on this device.";
}

export default function LocationSelectionModal({
  open,
  initialCategory = "BOARDING_SCHOOL",
  onClose,
}: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [category, setCategory] = useState(initialCategory);
  const [states, setStates] = useState<StateListItem[]>([]);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [covers, setCovers] = useState<Record<string, string>>({});
  const [statesLoading, setStatesLoading] = useState(false);
  const [citiesLoading, setCitiesLoading] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);
  const [coverError, setCoverError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [selectedLocation, setSelectedLocation] = useState<ActivityLocation | null>(null);
  const [preferences, setPreferences] = useState<LocationPreferences>(() => createLocationPreferences([]));
  const [preferencesLoaded, setPreferencesLoaded] = useState(false);
  const [preferencesAvailable, setPreferencesAvailable] = useState(false);
  const [activity, setActivity] = useState<LocationActivity>(emptyLocationActivity());
  const [consent, setConsent] = useState<"accepted" | "declined" | null>(null);
  const [dismissedRecommendation, setDismissedRecommendation] = useState("");
  const [saving, setSaving] = useState(false);
  const [continueWithoutSaving, setContinueWithoutSaving] = useState(false);

  useEffect(() => {
    if (open && !dialogRef.current?.open) dialogRef.current?.showModal();
    if (!open && dialogRef.current?.open) dialogRef.current.close();
  }, [open]);

  useEffect(() => {
    setCategory(initialCategory);
    if (open) {
      setQuery("");
      setSelectedLocation(null);
      setContinueWithoutSaving(false);
      setDismissedRecommendation("");
    }
  }, [initialCategory, open]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setStatesLoading(true);
    setPreferencesLoaded(false);
    setPreferencesAvailable(false);
    setLocationError(null);
    setError(null);
    const controller = new AbortController();
    const locationTimeoutId = window.setTimeout(
      () => controller.abort(new Error("Location service did not respond within 30 seconds. Please try again.")),
      30_000,
    );
    geography.states({ signal: controller.signal })
      .then((page) => fetchAllPages(page, 500, { signal: controller.signal }))
      .then((rows) => {
        if (!cancelled) {
          setStates(rows
            .filter((state) => state.status && state.country_code.toUpperCase() === "IN")
            .sort((left, right) => left.state_name.localeCompare(right.state_name)));
        }
      })
      .catch((reason: unknown) => {
        if (!cancelled) setLocationError(apiErrorMessage(reason));
      })
      .finally(() => {
        window.clearTimeout(locationTimeoutId);
        if (!cancelled) setStatesLoading(false);
      });

    fetch("/api/location-preferences", { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error("Saved location preferences could not be loaded.");
        return (await response.json()) as unknown;
      })
      .then((value) => {
        const normalized = normalizeLocationPreferences(value);
        if (!normalized) throw new Error("Saved location preferences have an unsupported format.");
        if (!cancelled) {
          setPreferences(normalized);
          setPreferencesAvailable(true);
        }
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(apiErrorMessage(reason));
      })
      .finally(() => {
        if (!cancelled) setPreferencesLoaded(true);
      });

    return () => {
      cancelled = true;
      window.clearTimeout(locationTimeoutId);
      controller.abort();
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setCoverError(null);
    const request = category === "BOARDING_SCHOOL"
      ? schools.list({
          institution_category: "BOARDING_SCHOOL",
          status: true,
          page_size: 60,
          ordering: "-shortlist_count",
        })
      : colleges.list({
          category: category === "ENGINEERING_COLLEGE" ? "ENGINEERING" : "MANAGEMENT",
          page_size: 60,
          ordering: "-average_rating",
        });
    request
      .then((page) => {
        if (!cancelled) setCovers(schoolProfileCoverByState(page.results));
      })
      .catch((reason: unknown) => {
        if (!cancelled) setCoverError(apiErrorMessage(reason));
      });
    return () => {
      cancelled = true;
    };
  }, [category, open]);

  useEffect(() => {
    if (!open) return;
    const syncConsent = () => setConsent(getSearchAnalyticsConsent());
    const syncActivity = () => {
      syncConsent();
      if (getSearchAnalyticsConsent() !== "accepted") {
        setActivity(emptyLocationActivity());
        return;
      }
      try {
        setActivity(readLocationActivity());
      } catch (reason) {
        setError(storageErrorMessage(reason));
      }
    };
    const onActivityError = (event: Event) => {
      const detail = (event as CustomEvent<{ message?: string }>).detail;
      if (detail?.message) setError(detail.message);
    };
    syncActivity();
    window.addEventListener(CONSENT_UPDATED_EVENT, syncActivity);
    window.addEventListener(LOCATION_ACTIVITY_ERROR_EVENT, onActivityError);
    return () => {
      window.removeEventListener(CONSENT_UPDATED_EVENT, syncActivity);
      window.removeEventListener(LOCATION_ACTIVITY_ERROR_EVENT, onActivityError);
    };
  }, [open]);

  const activeStates = useMemo(
    () => states.filter((state) => categoryCount(state, category) > 0),
    [category, states],
  );
  const popularStates = activeStates.slice().sort(
    (left, right) => categoryCount(right, category) - categoryCount(left, category),
  ).slice(0, 4);
  const otherStates = activeStates
    .filter((state) => !popularStates.some((popular) => popular.state_id === state.state_id));
  const matchingStates = query.trim().length >= 2
    ? states.filter((state) =>
        categoryCount(state, category) > 0 &&
        state.state_name.toLowerCase().includes(query.trim().toLowerCase()),
      )
    : [];
  const cityChoices = query.trim().length >= 2
    ? cities
        .filter((city) => categoryCount(city, category) > 0)
        .sort((left, right) => categoryCount(right, category) - categoryCount(left, category))
        .slice(0, 5)
    : [];
  const searchChoices = [
    ...matchingStates.map((state) => choiceForState(state, category)),
    ...cityChoices.map((city) => choiceForCity(city, category)),
  ].slice(0, 8);

  useEffect(() => {
    const normalized = query.trim();
    if (!open || normalized.length < 2) {
      setCities([]);
      setCitiesLoading(false);
      return;
    }
    let cancelled = false;
    let requestTimeoutId: number | null = null;
    let controller: AbortController | null = null;
    const timeoutId = window.setTimeout(() => {
      setCitiesLoading(true);
      controller = new AbortController();
      requestTimeoutId = window.setTimeout(
        () => controller?.abort(new Error("City search did not respond within 12 seconds. Please try again.")),
        12_000,
      );
      geography.searchCities(normalized, { signal: controller.signal })
        .then((page) => {
          if (!cancelled) {
            setCities(page.results.filter(
              (city) => city.status && city.country_code.toUpperCase() === "IN",
            ));
          }
        })
        .catch((reason: unknown) => {
          if (!cancelled) setError(apiErrorMessage(reason));
        })
        .finally(() => {
          if (requestTimeoutId !== null) window.clearTimeout(requestTimeoutId);
          if (!cancelled) setCitiesLoading(false);
        });
    }, 220);
    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
      if (requestTimeoutId !== null) window.clearTimeout(requestTimeoutId);
      controller?.abort();
    };
  }, [open, query]);

  const recommendation = useMemo(
    () => rankLocationActivity(activity)[0] ?? null,
    [activity],
  );
  const recentSelections = useMemo(
    () => recentLocationSelections(activity),
    [activity],
  );
  const recommendationKey = recommendation
    ? `${recommendation.state_id}:${recommendation.city_id ?? ""}`
    : "";
  const lastSelection = preferences.last_selected;

  function chooseLocation(location: ActivityLocation) {
    setSelectedLocation({ ...location, category });
    setContinueWithoutSaving(false);
    setError(null);
  }

  function recentLocation(location: ActivityLocation) {
    setCategory(location.category);
    setSelectedLocation(location);
    setContinueWithoutSaving(false);
    setError(null);
  }

  async function saveAndExplore(location: ActivityLocation) {
    setSaving(true);
    setError(null);
    const locationWithCategory = { ...location, category: location.category };
    if (!preferencesAvailable) {
      setError("Existing location preferences could not be loaded. Continue without saving to avoid replacing them.");
      setContinueWithoutSaving(true);
      setSaving(false);
      return;
    }

    if (consent === "accepted") {
      try {
        const nextActivity = recordLocationActivity({
          kind: "state_selection",
          location: locationWithCategory,
          occurred_at: new Date().toISOString(),
        });
        setActivity(nextActivity);
      } catch (reason) {
        setError(storageErrorMessage(reason));
        setContinueWithoutSaving(true);
        setSaving(false);
        return;
      }
    }

    try {
      const lastSelected = lastSelectionFromActivity(locationWithCategory);
      const nextPreferences = createLocationPreferences(
        preferences.countries,
        lastSelected,
      );
      const response = await fetch("/api/location-preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(nextPreferences),
      });
      if (!response.ok) throw new Error("Location preference could not be saved.");
      setPreferences(nextPreferences);
      window.location.assign(locationHref(locationWithCategory));
    } catch (reason) {
      setError(apiErrorMessage(reason));
      setContinueWithoutSaving(true);
    } finally {
      setSaving(false);
    }
  }

  async function clearHistory() {
    setError(null);
    try {
      clearLocationActivity();
      clearRecentSchoolIds();
      setActivity(emptyLocationActivity());
      const nextPreferences = createLocationPreferences(preferences.countries, null);
      const response = await fetch("/api/location-preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(nextPreferences),
      });
      if (!response.ok) throw new Error("Saved location preference could not be cleared.");
      setPreferences(nextPreferences);
    } catch (reason) {
      setError(storageErrorMessage(reason));
    }
  }

  async function withdrawConsent() {
    setError(null);
    let consentSaveError: string | null = null;
    try {
      setSearchAnalyticsConsent("declined");
    } catch (reason) {
      consentSaveError = storageErrorMessage(reason);
    }
    setConsent("declined");
    setActivity(emptyLocationActivity());
    try {
      clearLocationActivity();
      clearRecentSchoolIds();
      if (!preferencesAvailable) {
        throw new Error("Saved location preferences could not be loaded for clearing.");
      }
      const nextPreferences = createLocationPreferences(preferences.countries, null);
      const response = await fetch("/api/location-preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(nextPreferences),
      });
      if (!response.ok) throw new Error("Saved location preference could not be cleared.");
      setPreferences(nextPreferences);
      if (consentSaveError) setError(consentSaveError);
    } catch (reason) {
      setError(
        [consentSaveError, storageErrorMessage(reason)]
          .filter(Boolean)
          .join(" "),
      );
    }
  }

  function restoreLastSelection() {
    if (!lastSelection) return;
    recentLocation({
      country_id: lastSelection.country_id,
      state_id: lastSelection.state_id,
      state_name: lastSelection.state_name,
      state_slug: lastSelection.state_slug,
      city_id: lastSelection.city_id,
      city_name: lastSelection.city_name,
      city_slug: lastSelection.city_slug,
      category: lastSelection.category,
    });
  }

  return (
    <dialog
      ref={dialogRef}
      id="ed-location-picker"
      className="ed-location-picker"
      aria-labelledby="ed-location-picker-title"
      onClose={onClose}
      onClick={(event) => {
        if (event.target === dialogRef.current) dialogRef.current?.close();
      }}
    >
      <header className="ed-location-picker__header">
        <div className="ed-location-picker__brand" aria-hidden="true">
          <span className="ed-location-picker__orbit ed-location-picker__orbit--outer" />
          <span className="ed-location-picker__orbit ed-location-picker__orbit--inner" />
          <Image
            className="ed-location-picker__logo"
            src="/branding/admissionteam-logo.png"
            alt=""
            width={146}
            height={58}
            priority
          />
        </div>
        <div className="ed-location-picker__copy">
          <span className="ed-location-picker__eyebrow">Your search, your place</span>
          <h2 id="ed-location-picker-title">
            Where should your {categoryLabel(category).toLowerCase()} search begin?
          </h2>
          <p>Choose a state and we&apos;ll take you straight to the matching directory.</p>
        </div>
        <button
          className="ed-location-picker__close"
          type="button"
          aria-label="Close location selection"
          onClick={() => dialogRef.current?.close()}
        >
          <X size={20} aria-hidden="true" />
        </button>
      </header>

      <div className="ed-location-picker__content">
        <fieldset className="ed-location-picker__categories">
          <legend>Select a category</legend>
          <div role="group" aria-label="Institution category">
            {CATEGORY_OPTIONS.map((option) => (
              <button
                type="button"
                key={option.value}
                className={category === option.value ? "is-selected" : undefined}
                aria-pressed={category === option.value}
                onClick={() => {
                  setCategory(option.value);
                  setSelectedLocation((current) => current ? { ...current, category: option.value } : current);
                }}
              >
                {option.label}
              </button>
            ))}
          </div>
        </fieldset>

        <div className="ed-location-picker__search">
          <Search size={18} aria-hidden="true" />
          <label className="sr-only" htmlFor="location-modal-search">Search state or city</label>
          <input
            id="location-modal-search"
            type="search"
            value={query}
            autoComplete="off"
            aria-autocomplete="list"
            aria-controls="location-modal-results"
            placeholder="Search state or city..."
            onChange={(event) => setQuery(event.target.value)}
          />
          {query && (
            <button type="button" aria-label="Clear location search" onClick={() => setQuery("")}>
              <X size={16} aria-hidden="true" />
            </button>
          )}
        </div>

        {query.trim().length >= 2 && (
          <div className="ed-location-picker__results" id="location-modal-results" role="listbox" aria-label="Location suggestions">
            {(statesLoading || citiesLoading) && <p role="status">Searching locations…</p>}
            {!statesLoading && !citiesLoading && searchChoices.length === 0 && (
              <p role="status">
                {locationError
                  ? "State suggestions are temporarily unavailable. Please try again."
                  : `No matching locations with published ${categoryLabel(category).toLowerCase()}.`}
              </p>
            )}
            {searchChoices.map((choice) => (
              <button
                key={`${choice.kind}:${choice.location.state_id}:${choice.location.city_id ?? ""}`}
                type="button"
                role="option"
                aria-selected={
                  selectedLocation?.state_id === choice.location.state_id &&
                  selectedLocation?.city_id === choice.location.city_id
                }
                onClick={() => chooseLocation(choice.location)}
              >
                <span><MapPin size={16} aria-hidden="true" /></span>
                <span><strong>{choice.label}</strong><small>{choice.subtitle}</small></span>
                <ArrowRight size={16} aria-hidden="true" />
              </button>
            ))}
          </div>
        )}

        {consent === "accepted" && recommendation && recommendationKey !== dismissedRecommendation && (
          <section className="ed-location-picker__recommendation" aria-label="Recommended location">
            <div>
              <span><Clock3 size={15} aria-hidden="true" /> Based on your recent exploration</span>
              <strong>Welcome back! Continue exploring {recommendation.city_name || recommendation.state_name}?</strong>
            </div>
            <button
              type="button"
              onClick={() => recentLocation(recommendation)}
            >
              Continue <ArrowRight size={15} aria-hidden="true" />
            </button>
            <button
              className="ed-location-picker__dismiss"
              type="button"
              aria-label="Dismiss location recommendation"
              onClick={() => setDismissedRecommendation(recommendationKey)}
            >
              <X size={15} aria-hidden="true" />
            </button>
          </section>
        )}

        {consent !== "accepted" && lastSelection && (
          <section className="ed-location-picker__recommendation" aria-label="Last selected location">
            <div>
              <span><Clock3 size={15} aria-hidden="true" /> Your last selected location</span>
              <strong>{lastSelection.city_name || lastSelection.state_name}</strong>
            </div>
            <button type="button" onClick={restoreLastSelection}>
              Continue <ArrowRight size={15} aria-hidden="true" />
            </button>
          </section>
        )}

        <section className="ed-location-picker__section" aria-labelledby="location-recent-heading">
          <div className="ed-location-picker__section-heading">
            <h3 id="location-recent-heading"><Clock3 size={15} aria-hidden="true" /> Your Recent Searches</h3>
            {(recentSelections.length > 0 || lastSelection) && preferencesLoaded && (
              <button type="button" disabled={!preferencesAvailable} onClick={() => void clearHistory()}>
                <Trash2 size={14} aria-hidden="true" /> Clear all
              </button>
            )}
          </div>
          {consent === "accepted" && recentSelections.length > 0 ? (
            <div className="ed-location-picker__chips">
              {recentSelections.map((item) => (
                <button
                  type="button"
                  key={`${item.location.state_id}:${item.location.city_id ?? ""}`}
                  onClick={() => recentLocation(item.location)}
                >
                  {item.location.city_name || item.location.state_name}
                  <span>{categoryLabel(item.location.category)}</span>
                </button>
              ))}
            </div>
          ) : !lastSelection && consent !== "accepted" ? (
            <p className="ed-location-picker__muted">Recent locations are saved only if you allow optional activity tracking.</p>
          ) : (
            <p className="ed-location-picker__muted">No recent location searches yet.</p>
          )}
        </section>

        <section className="ed-location-picker__section" aria-labelledby="location-popular-heading">
          <div className="ed-location-picker__section-heading">
            <h3 id="location-popular-heading"><MapPin size={15} aria-hidden="true" /> Popular Locations</h3>
            <span>By published listings</span>
          </div>
          {statesLoading ? (
            <p className="ed-location-picker__muted" role="status">Loading locations…</p>
          ) : locationError ? (
            <p className="ed-location-picker__error" role="alert">{locationError}</p>
          ) : popularStates.length > 0 ? (
            <div className="ed-location-picker__popular">
              {popularStates.map((state) => {
                const choice = choiceForState(state, category);
                const cover = covers[toSeoSlug(state.slug || state.state_name)];
                const selected = selectedLocation?.state_id === state.state_id && !selectedLocation.city_id;
                return (
                  <button
                    className={`ed-location-picker__popular-card${selected ? " is-selected" : ""}`}
                    type="button"
                    key={state.state_id}
                    aria-pressed={selected}
                    onClick={() => chooseLocation(choice.location)}
                  >
                    <span className="ed-location-picker__popular-image">
                      {cover ? (
                        <Image src={cover} alt="" fill sizes="(max-width: 640px) 42vw, 180px" unoptimized />
                      ) : (
                        <span className="ed-location-picker__image-fallback" aria-hidden="true"><MapPin size={24} /></span>
                      )}
                    </span>
                    <strong>{state.state_name}</strong>
                    <small>{choice.count.toLocaleString("en-IN")} {categoryLabel(category).toLowerCase()}</small>
                  </button>
                );
              })}
            </div>
          ) : (
            <p className="ed-location-picker__muted">No published {categoryLabel(category).toLowerCase()} are available yet.</p>
          )}
          {coverError && (
            <p className="ed-location-picker__muted" role="status">
              Some location photos could not be loaded; branded image placeholders are shown.
            </p>
          )}
        </section>

        {otherStates.length > 0 && (
          <section className="ed-location-picker__section" aria-labelledby="location-other-heading">
            <div className="ed-location-picker__section-heading">
              <h3 id="location-other-heading">Other Locations</h3>
              <span>More states with published listings</span>
            </div>
            <div className="ed-location-picker__chips ed-location-picker__chips--other">
              {otherStates.map((state) => (
                <button
                  type="button"
                  key={state.state_id}
                  aria-pressed={selectedLocation?.state_id === state.state_id && !selectedLocation.city_id}
                  onClick={() => chooseLocation(activityLocation(state, category))}
                >
                  {state.state_name}
                </button>
              ))}
            </div>
          </section>
        )}

        {selectedLocation && (
          <div className="ed-location-picker__action">
            <p aria-live="polite">
              {selectedLocation.city_name ? `${selectedLocation.city_name}, ` : ""}
              {selectedLocation.state_name}
              <span> · {categoryLabel(category)}</span>
            </p>
            {continueWithoutSaving ? (
              <button
                className="ed-location-picker__submit"
                type="button"
                onClick={() => window.location.assign(locationHref({ ...selectedLocation, category }))}
              >
                Continue without saving <ArrowRight size={16} aria-hidden="true" />
              </button>
            ) : (
              <button
                className="ed-location-picker__submit"
                type="button"
                disabled={saving || !preferencesLoaded}
                onClick={() => void saveAndExplore(selectedLocation)}
              >
                {saving
                  ? "Saving…"
                  : !preferencesLoaded
                    ? "Loading preferences…"
                    : `Explore ${selectedLocation.city_name || selectedLocation.state_name}`}
                {!saving && preferencesLoaded && <ArrowRight size={16} aria-hidden="true" />}
              </button>
            )}
          </div>
        )}

        {error && <p className="ed-location-picker__error" role="alert">{error}</p>}

        <footer className="ed-location-picker__privacy">
          <span>
            {consent === "accepted"
              ? "Optional location activity is saved on this device."
              : "Location activity is off until you allow it."}
          </span>
          {consent === "accepted" && (
            <button
              type="button"
              onClick={() => void withdrawConsent()}
            >
              Turn off tracking & clear history
            </button>
          )}
          {consent !== "accepted" && (
            <button
              type="button"
              onClick={() => {
                try {
                  setSearchAnalyticsConsent("accepted");
                  setConsent("accepted");
                  setActivity(readLocationActivity());
                } catch (reason) {
                  setError(storageErrorMessage(reason));
                }
              }}
            >
              Allow activity recommendations
            </button>
          )}
        </footer>
      </div>
    </dialog>
  );
}
