"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { ReactNode } from "react";
import {
  dashboards,
  schoolDetailToListItem,
  type CollegeDetail,
  type CollegeListItem,
  type ParentShortlistRecord,
  type SchoolDetail,
  type SchoolListItem,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

const STORAGE_KEY = "admissionteam:guest-shortlist:v1";

export type ShortlistInstitution = {
  institution_type: "school" | "college";
  institution_id: string;
  institution_name: string;
  slug: string;
  city_name: string;
  state_name: string;
  country_slug: string;
  state_slug: string;
  city_slug: string;
  location_slug: string | null;
  logo_url: string;
  cover_image_url: string;
  average_rating: number | null;
  review_count: number;
  annual_fee: string | null;
  categories: CollegeListItem["categories"];
  school_types_detail: SchoolListItem["school_types_detail"];
};

type InstitutionShortlistValue = {
  items: ShortlistInstitution[];
  hydrated: boolean;
  loading: boolean;
  error: string | null;
  has: (type: ShortlistInstitution["institution_type"], id: string) => boolean;
  add: (item: ShortlistInstitution) => Promise<void>;
  remove: (type: ShortlistInstitution["institution_type"], id: string) => Promise<void>;
  clear: () => Promise<void>;
};

const InstitutionShortlistContext = createContext<InstitutionShortlistValue | null>(null);

function keyFor(type: ShortlistInstitution["institution_type"], id: string) {
  return `${type}:${id}`;
}

function dedupe(items: ShortlistInstitution[]) {
  const seen = new Set<string>();
  return items.filter((item) => {
    const key = keyFor(item.institution_type, item.institution_id);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function isShortlistItem(value: unknown): value is ShortlistInstitution {
  if (!value || typeof value !== "object") return false;
  const item = value as Partial<ShortlistInstitution>;
  return (
    (item.institution_type === "school" || item.institution_type === "college") &&
    typeof item.institution_id === "string" &&
    typeof item.institution_name === "string" &&
    typeof item.slug === "string"
  );
}

function readGuestShortlist() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed) || !parsed.every(isShortlistItem)) {
      throw new Error("Saved institutions on this device have an unsupported format.");
    }
    return dedupe(parsed);
  } catch (reason) {
    if (reason instanceof SyntaxError) {
      window.localStorage.removeItem(STORAGE_KEY);
      return [];
    }
    throw reason;
  }
}

function saveGuestShortlist(items: ShortlistInstitution[]) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
}

function fromSchool(school: SchoolListItem | SchoolDetail): ShortlistInstitution {
  const item = "country_detail" in school ? schoolDetailToListItem(school) : school;
  return {
    institution_type: "school",
    institution_id: item.school_id,
    institution_name: item.school_name,
    slug: item.slug,
    city_name: item.city_name,
    state_name: item.state_name,
    country_slug: item.country_slug,
    state_slug: item.state_slug,
    city_slug: item.city_slug,
    location_slug: item.location_slug ?? null,
    logo_url: item.school_logo_url ?? "",
    cover_image_url: item.school_image_url ?? "",
    average_rating: item.average_rating ?? null,
    review_count: item.review_count ?? 0,
    annual_fee: item.annual_fee ?? null,
    categories: [],
    school_types_detail: item.school_types_detail ?? [],
  };
}

function fromCollege(college: CollegeListItem | CollegeDetail): ShortlistInstitution {
  return {
    institution_type: "college",
    institution_id: college.college_id,
    institution_name: college.college_name,
    slug: college.slug,
    city_name: college.city_name,
    state_name: college.state_name,
    country_slug: "",
    state_slug: "",
    city_slug: "",
    location_slug: null,
    logo_url: college.logo_url ?? "",
    cover_image_url: college.cover_image_url ?? "",
    average_rating: college.average_rating ?? null,
    review_count: college.review_count ?? 0,
    annual_fee: null,
    categories: college.categories ?? [],
    school_types_detail: [],
  };
}

function fromParentRecord(record: ParentShortlistRecord): ShortlistInstitution {
  if (record.institution_type === "school" && record.school_id && record.school_name) {
    return {
      institution_type: "school",
      institution_id: record.school_id,
      institution_name: record.school_name,
      slug: record.slug,
      city_name: record.city_name,
      state_name: record.state_name,
      country_slug: record.country_slug,
      state_slug: record.state_slug,
      city_slug: record.city_slug,
      location_slug: record.location_slug,
      logo_url: "",
      cover_image_url: "",
      average_rating: null,
      review_count: 0,
      annual_fee: null,
      categories: [],
      school_types_detail: record.school_types_detail ?? [],
    };
  }
  if (record.institution_type === "college" && record.college_id && record.college_name) {
    return {
      institution_type: "college",
      institution_id: record.college_id,
      institution_name: record.college_name,
      slug: record.slug,
      city_name: record.city_name,
      state_name: record.state_name,
      country_slug: record.country_slug,
      state_slug: record.state_slug,
      city_slug: record.city_slug,
      location_slug: record.location_slug,
      logo_url: record.logo_url ?? "",
      cover_image_url: "",
      average_rating: null,
      review_count: 0,
      annual_fee: null,
      categories: record.categories ?? [],
      school_types_detail: [],
    };
  }
  throw new Error("The shortlist API returned an institution without its identity.");
}

function errorText(reason: unknown) {
  return reason instanceof Error ? reason.message : "The shortlist could not be updated.";
}

export function schoolShortlistInstitution(
  school: SchoolListItem | SchoolDetail,
) {
  return fromSchool(school);
}

export function collegeShortlistInstitution(
  college: CollegeListItem | CollegeDetail,
) {
  return fromCollege(college);
}

export function InstitutionShortlistProvider({ children }: { children: ReactNode }) {
  const { status, user } = useAuth();
  const [items, setItems] = useState<ShortlistInstitution[]>([]);
  const [hydrated, setHydrated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const isParent = status === "authenticated" && user?.role === "PARENT";

  useEffect(() => {
    if (status === "idle" || status === "loading") {
      setLoading(true);
      return;
    }

    let active = true;
    setError(null);
    setHydrated(false);

    let guestItems: ShortlistInstitution[] = [];
    try {
      guestItems = readGuestShortlist();
      setItems(guestItems);
    } catch (reason) {
      setError(errorText(reason));
    }

    if (!isParent) {
      setLoading(false);
      setHydrated(true);
      return () => {
        active = false;
      };
    }

    setLoading(true);
    void (async () => {
      try {
        const remoteRecords = await dashboards.shortlistItems();
        const remoteItems = remoteRecords.map(fromParentRecord);
        const remoteKeys = new Set(remoteItems.map((item) =>
          keyFor(item.institution_type, item.institution_id),
        ));
        const pending = guestItems.filter((item) =>
          !remoteKeys.has(keyFor(item.institution_type, item.institution_id)),
        );
        const syncResults = await Promise.allSettled(pending.map((item) =>
          item.institution_type === "school"
            ? dashboards.saveShortlist(item.institution_id)
            : dashboards.saveCollegeShortlist(item.institution_id),
        ));
        const failed = pending.filter((_, index) => syncResults[index]?.status === "rejected");
        const syncedRecords = pending.length
          ? await dashboards.shortlistItems()
          : remoteRecords;
        const syncedItems = syncedRecords.map(fromParentRecord);
        const unresolved = failed.map((item) => item);
        if (failed.length === 0) {
          window.localStorage.removeItem(STORAGE_KEY);
        } else {
          setError(`${failed.length} saved institution${failed.length === 1 ? "" : "s"} could not sync to your account. Sign in again to retry.`);
        }
        if (active) setItems(dedupe([...syncedItems, ...unresolved]));
      } catch (reason) {
        if (active) {
          setError(errorText(reason));
          setItems(guestItems);
        }
      } finally {
        if (active) {
          setLoading(false);
          setHydrated(true);
        }
      }
    })();

    return () => {
      active = false;
    };
  }, [isParent, status, user?.id]);

  useEffect(() => {
    if (!hydrated || isParent) return;
    try {
      saveGuestShortlist(items);
    } catch (reason) {
      setError(`Your shortlist is available for this session but could not be saved on this device: ${errorText(reason)}`);
    }
  }, [hydrated, isParent, items]);

  const has = useCallback(
    (type: ShortlistInstitution["institution_type"], id: string) =>
      items.some((item) => item.institution_type === type && item.institution_id === id),
    [items],
  );

  const add = useCallback(async (item: ShortlistInstitution) => {
    if (has(item.institution_type, item.institution_id)) return;
    setError(null);
    setItems((current) => dedupe([item, ...current]));
    if (!isParent) return;
    try {
      if (item.institution_type === "school") {
        await dashboards.saveShortlist(item.institution_id);
      } else {
        await dashboards.saveCollegeShortlist(item.institution_id);
      }
    } catch (reason) {
      setItems((current) => current.filter((entry) =>
        keyFor(entry.institution_type, entry.institution_id) !==
        keyFor(item.institution_type, item.institution_id),
      ));
      setError(errorText(reason));
      throw reason;
    }
  }, [has, isParent]);

  const remove = useCallback(async (
    type: ShortlistInstitution["institution_type"],
    id: string,
  ) => {
    const previous = items;
    setError(null);
    setItems((current) => current.filter((item) =>
      item.institution_type !== type || item.institution_id !== id,
    ));
    if (!isParent) return;
    try {
      if (type === "school") {
        await dashboards.removeShortlist(id);
      } else {
        await dashboards.removeCollegeShortlist(id);
      }
    } catch (reason) {
      setItems(previous);
      setError(errorText(reason));
      throw reason;
    }
  }, [isParent, items]);

  const clear = useCallback(async () => {
    const previous = items;
    setError(null);
    setItems([]);
    if (!isParent) return;
    const results = await Promise.allSettled(previous.map((item) =>
      item.institution_type === "school"
        ? dashboards.removeShortlist(item.institution_id)
        : dashboards.removeCollegeShortlist(item.institution_id),
    ));
    const failed = results.filter((result) => result.status === "rejected").length;
    if (failed > 0) {
      try {
        const remoteItems = (await dashboards.shortlistItems()).map(fromParentRecord);
        setItems(remoteItems);
        setError(`${failed} institution${failed === 1 ? "" : "s"} could not be removed. Please try again.`);
      } catch (reason) {
        setItems(previous);
        setError(errorText(reason));
        throw reason;
      }
    }
  }, [isParent, items]);

  const value = useMemo(
    () => ({ items, hydrated, loading, error, has, add, remove, clear }),
    [items, hydrated, loading, error, has, add, remove, clear],
  );

  return (
    <InstitutionShortlistContext.Provider value={value}>
      {children}
    </InstitutionShortlistContext.Provider>
  );
}

export function useInstitutionShortlist() {
  const value = useContext(InstitutionShortlistContext);
  if (!value) {
    throw new Error("useInstitutionShortlist must be used inside InstitutionShortlistProvider.");
  }
  return value;
}
