// Central AdmissionTeam DRF API client — single source of truth
import { getSearchAnalyticsConsent } from "@/lib/search-analytics";

import {
  resolvePublicApiBase,
  resolveServerApiBase,
} from "@/lib/self-hosted-api";

function configuredApiBase(): string {
  if (typeof window !== "undefined") {
    return resolvePublicApiBase();
  }
  return resolveServerApiBase();
}

export const API_BASE = configuredApiBase().replace(/\/+$/, "");
const API_PATH = new URL(API_BASE).pathname.replace(/\/+$/, "");

/** Map DRF absolute or alternate-host pagination links onto the configured API base. */
function apiRelativeRequestPath(path: string): string {
  const withLeadingSlash = (value: string) => (value.startsWith("/") ? value : `/${value}`);

  if (!path.startsWith("http")) {
    const raw = withLeadingSlash(path);
    if (raw === API_PATH || raw.startsWith(`${API_PATH}/`)) {
      const suffix = raw.slice(API_PATH.length) || "/";
      return withLeadingSlash(suffix);
    }
    for (const prefix of ["/backend-api", "/api"]) {
      if (raw === prefix) return "/";
      if (raw.startsWith(`${prefix}/`)) {
        return withLeadingSlash(raw.slice(prefix.length));
      }
    }
    return raw;
  }

  const abs = new URL(path);
  let pathname = abs.pathname.replace(/\/+$/, "") || "/";
  if (pathname === API_PATH || pathname.startsWith(`${API_PATH}/`)) {
    pathname = pathname.slice(API_PATH.length) || "/";
  } else {
    for (const prefix of ["/backend-api", "/api"]) {
      if (pathname === prefix) {
        pathname = "/";
        break;
      }
      if (pathname.startsWith(`${prefix}/`)) {
        pathname = pathname.slice(prefix.length) || "/";
        break;
      }
    }
  }

  if (!pathname.startsWith("/")) pathname = `/${pathname}`;
  return `${pathname}${abs.search}`;
}

export function apiRequestUrl(path: string): URL {
  const relative = apiRelativeRequestPath(path);
  const baseWithSlash = API_BASE.endsWith("/") ? API_BASE : `${API_BASE}/`;
  const url = new URL(relative.replace(/^\//, ""), baseWithSlash);
  if (!url.pathname.startsWith(`${API_PATH}/`) && url.pathname !== API_PATH) {
    throw new Error("The API returned a URL outside the configured API base.");
  }
  if (typeof window === "undefined") return url;

  const endpointPath = url.pathname
    .slice(API_PATH.length)
    .replace(/^\/+|\/+$/g, "");
  const browserUrl = new URL(`/backend-api/${endpointPath}`, window.location.origin);
  browserUrl.search = url.search;
  return browserUrl;
}

const defaultHeaders = { "Content-Type": "application/json" };
const browserGetCache = new Map<string, { expiresAt: number; promise: Promise<unknown> }>();
const ENGAGEMENT_SESSION_KEY = "boardingedu:engagement-session:v1";

function engagementSessionHeaders(): Record<string, string> {
  if (typeof window === "undefined") return {};
  try {
    let sessionId = window.sessionStorage.getItem(ENGAGEMENT_SESSION_KEY);
    if (!sessionId) {
      sessionId = window.crypto.randomUUID();
      window.sessionStorage.setItem(ENGAGEMENT_SESSION_KEY, sessionId);
    }
    return { "X-Engagement-Session": sessionId };
  } catch (reason) {
    console.error("Could not retain the school engagement session for this tab.", reason);
    return {};
  }
}

function trackEngagement(
  path: string,
  payload: Record<string, string>,
): Promise<{ recorded: boolean } | null> {
  if (
    typeof window === "undefined" ||
    getSearchAnalyticsConsent() !== "accepted"
  ) {
    return Promise.resolve(null);
  }
  return request<{ recorded: boolean }>(path, {
    method: "POST",
    body: JSON.stringify(payload),
    headers: engagementSessionHeaders(),
    keepalive: true,
  });
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
    public readonly body?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * Human-readable message from any thrown API error. Pulls `detail` (or the
 * first field error) out of the DRF response body instead of echoing the URL.
 */
export function apiErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const body = error.body;
    if (body && typeof body === "object") {
      const record = body as Record<string, unknown>;
      if (typeof record.detail === "string") return record.detail;
      for (const value of Object.values(record)) {
        const first = Array.isArray(value) ? value[0] : value;
        if (typeof first === "string" && first.trim()) return first;
      }
    }
    return error.message;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}

async function parseBody(res: Response) {
  const text = await res.text();
  if (!text) return null;
  try { return JSON.parse(text); } catch { return text; }
}

/**
 * Low-level unauthenticated request. Used for public endpoints and the
 * auth.token/register methods that do not need a bearer token.
 */
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = apiRequestUrl(path);

  const cacheKey =
    (init.method ?? "GET").toUpperCase() === "GET" &&
    typeof window !== "undefined" &&
    !init.signal
    ? url.href
    : null;
  if (cacheKey) {
    const cached = browserGetCache.get(cacheKey);
    if (cached && cached.expiresAt > Date.now()) return cached.promise as Promise<T>;
    if (cached) browserGetCache.delete(cacheKey);
  }

  const operation = (async () => {
    const fetchInit: RequestInit = {
      ...init,
      headers: { ...defaultHeaders, ...init.headers },
    };
    if (init.cache === undefined && init.next?.revalidate === undefined) {
      fetchInit.cache = "no-store";
    }
    const res = await fetch(url, fetchInit);
    if (!res.ok) {
      const parsed = await parseBody(res);
      const detail = typeof parsed === "string"
        ? parsed
        : (parsed && typeof parsed === "object" && "detail" in parsed
          ? String((parsed as { detail: unknown }).detail)
          : JSON.stringify(parsed));
      throw new ApiError(res.status, `API ${res.status} on ${path}: ${detail}`, parsed);
    }
    return await res.json();
  })();

  if (cacheKey) {
    const entry = { expiresAt: Date.now() + 60_000, promise: operation };
    browserGetCache.set(cacheKey, entry);
    if (browserGetCache.size > 100) {
      const oldestKey = browserGetCache.keys().next().value;
      if (oldestKey) browserGetCache.delete(oldestKey);
    }
    operation.catch(() => {
      if (browserGetCache.get(cacheKey) === entry) browserGetCache.delete(cacheKey);
    });
  }
  return operation as Promise<T>;
}

/**
 * Authenticated request wrapper — used by ANY client-side endpoint that
 * needs a JWT. Reads tokens from a simple pluggable "tokens provider" so
 * this file stays framework-agnostic.
 *
 * On 401 + a refresh token being available, we do ONE transparent refresh
 * and retry the original request exactly once.
 *
 * On the server side (Next.js SSR — no localStorage), use plain request<T>.
 */
export type Tokens = { access: string; refresh: string };
export type TokensProvider = {
  get(): Tokens | null;
  set(tokens: Tokens): void;
  clear(): void;
};
let tokensProvider: TokensProvider | null = null;
export function configureAuthTokens(provider: TokensProvider | null) {
  tokensProvider = provider;
}

export async function authBlob(path: string): Promise<Blob> {
  const provider = tokensProvider;
  if (!provider) {
    throw new ApiError(500, "Auth tokens provider not configured.");
  }
  const url = apiRequestUrl(path);
  let tokens = provider.get();
  if (!tokens) throw new ApiError(401, "You must be logged in to view this document.");
  const requestBlob = (access: string) =>
    fetch(url, { headers: { Authorization: `Bearer ${access}` }, cache: "no-store" });
  let response = await requestBlob(tokens.access);
  if (response.status === 401 && tokens.refresh) {
    const refreshed = await request<{ access: string; refresh?: string }>("/auth/jwt/token/refresh/", {
      method: "POST",
      body: JSON.stringify({ refresh: tokens.refresh }),
    });
    tokens = { access: refreshed.access, refresh: refreshed.refresh ?? tokens.refresh };
    provider.set(tokens);
    response = await requestBlob(tokens.access);
  }
  if (!response.ok) {
    const parsed = await parseBody(response);
    throw new ApiError(response.status, `API ${response.status} on ${path}`, parsed);
  }
  return response.blob();
}

export async function authRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const provider = tokensProvider;
  if (!provider) {
    throw new ApiError(500, "Auth tokens provider not configured — call configureAuthTokens() once at app boot.");
  }
  const url = apiRequestUrl(path);

  const buildInit = (access: string): RequestInit => {
    const headers = new Headers(init.body instanceof FormData ? undefined : defaultHeaders);
    new Headers(init.headers).forEach((value, key) => headers.set(key, value));
    headers.set("Authorization", `Bearer ${access}`);
    return { ...init, headers };
  };

  // First try with the current access token
  let tokens = provider.get();
  if (!tokens) {
    throw new ApiError(401, "You must be logged in to perform this action.");
  }
  let res = await fetch(url, buildInit(tokens.access));
  if (res.status === 401 && tokens.refresh) {
    // ---- Single transparent refresh retry ----
    try {
      const refreshed = await request<{ access: string; refresh?: string }>("/auth/jwt/token/refresh/", {
        method: "POST",
        body: JSON.stringify({ refresh: tokens.refresh }),
      });
      const nextTokens: Tokens = { access: refreshed.access, refresh: refreshed.refresh ?? tokens.refresh };
      provider.set(nextTokens);
      tokens = nextTokens;
      res = await fetch(url, buildInit(nextTokens.access));
    } catch (refreshErr) {
      provider.clear();
      throw refreshErr instanceof ApiError ? refreshErr : new ApiError(401, "Failed to renew session.");
    }
  }
  if (!res.ok) {
    const parsed = await parseBody(res);
    const detail = typeof parsed === "string"
      ? parsed
      : (parsed && typeof parsed === "object" && "detail" in parsed
        ? String((parsed as { detail: unknown }).detail)
        : JSON.stringify(parsed));
    throw new ApiError(res.status, `API ${res.status} on ${path}: ${detail}`, parsed);
  }
  return (await res.json()) as Promise<T>;
}

// ---------- Auth (JWT, SimpleJWT w/ rotation enabled on BE) ----------
export type LoginChallenge =
  | { access: string; refresh: string }
  | { otp_required: true; purpose: "login" | "register"; email?: string; debug_code?: string };

export const auth = {
  obtain: (username: string, password: string, cfTurnstileToken = "") =>
    request<LoginChallenge>("/auth/jwt/token/", {
      method: "POST",
      body: JSON.stringify({ username, password, cf_turnstile_token: cfTurnstileToken }),
    }),
  verifyOtp: (payload: { email: string; otp: string; purpose: "register" | "login" | "password_reset"; password?: string }) =>
    request<{ access?: string; refresh?: string; detail?: string; application_pending?: boolean }>("/auth/otp/verify/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  resendOtp: (payload: { email: string; purpose: "register" | "login" | "password_reset" }) =>
    request<{ detail: string; purpose?: string; debug_code?: string }>("/auth/otp/resend/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  refresh: (refreshToken: string) =>
    request<{ access: string; refresh?: string }>("/auth/jwt/token/refresh/", {
      method: "POST",
      body: JSON.stringify({ refresh: refreshToken }),
    }),
  verify: (token: string) =>
    request<Record<string, never>>("/auth/jwt/token/verify/", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),
  /** GET /users/users/me/ — requires a valid JWT (use via authRequest wrapper). */
  me: () => authRequest<UserDetail>("/users/users/me/"),
};

// ---------- Users (registration) ----------
export type UserRole = "PARENT" | "SCHOOL_CLAIMANT" | "SCHOOL_ADMIN" | "STAFF_ADMIN" | "SUPER_ADMIN";
export type UserDetail = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: UserRole;
  role_display: string;
  phone: string;
  is_email_verified: boolean;
  is_active: boolean;
  is_staff: boolean;
  date_joined: string;
  last_login: string | null;
  created_at: string;
  updated_at: string;
  parent_profile: { address: string; occupation: string; preferred_contact_method: "EMAIL" | "PHONE" | "WHATSAPP" } | null;
  school_admin_profile: {
    school_id: string | null;
    school_code: string | null;
    school_name: string | null;
    school_slug?: string | null;
    school_verification_status?: "UNVERIFIED" | "PENDING" | "VERIFIED" | null;
    college_id?: string | null;
    college_name?: string | null;
    college_slug?: string | null;
    college_verification_status?: "UNVERIFIED" | "PENDING" | "VERIFIED" | null;
    designation: string;
  } | null;
  staff_admin_profile: { designation: string; department: string } | null;
};
export type RegisterInput = {
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  phone: string;
  password: string;
  password_confirm: string;
  address?: string;
  occupation?: string;
  preferred_contact_method?: "EMAIL" | "PHONE" | "WHATSAPP";
  cf_turnstile_token?: string;
};
export const users = {
  /** Public Parent registration (role is locked to PARENT on the server). */
  register: (payload: RegisterInput) =>
    request<{ detail: string }>("/users/users/register/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  requestPasswordReset: (email: string) =>
    request<{ detail: string }>("/users/password-reset/", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  confirmPasswordReset: (payload: { uid: string; token: string; password: string }) =>
    request<{ detail: string }>("/users/password-reset/confirm/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  changePassword: (payload: { current_password: string; password: string }) =>
    authRequest<{ detail: string }>("/users/password-change/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

// ---------- Schools ----------
export type SchoolPromotion = {
  label: "FEATURED" | "SPONSORED";
  label_display: string;
  heading: string;
  description: string;
  highlights: string[];
  banner_url: string;
  priority: number;
};

export type SchoolListItem = {
  school_id: string;                  // UUID
  institution_category?: string;
  institution_categories?: string[];
  institution_category_display?: string;
  school_code: string;
  school_name: string;
  short_name: string;
  school_logo_url?: string;
  school_image_url?: string;
  school_photos?: SchoolPhotoListItem[];
  videos_count?: number;
  slug: string;
  country_id: string; country_name: string;
  state_id: string;   state_name: string;
  city_id: string;    city_name: string;
  country_slug: string;
  state_slug: string;
  city_slug: string;
  location_id: string | null; location_name: string | null; location_slug?: string | null;
  boards_detail: BoardListItem[];
  school_types_detail: SchoolTypeListItem[];
  board_id: string | null; board_name: string | null;
  school_type_id: string | null; school_type_name: string | null;
  gender: string;                              // "Co-Ed" etc (display, NOT raw enum)
  ownership_type?: string;
  ownership_type_display?: string;
  verification_status: string;                 // "Verified" etc
  pincode: string | null; address: string | null;
  lat: number | string | null; lng: number | string | null;
  phone?: string | null; email?: string | null;
  website?: string;
  principal_name: string | null;
  tagline?: string;
  about?: string;
  seo_title?: string;
  seo_description?: string;
  admission_open?: boolean;
  seo_keywords?: string[];
  established_year: number | null;
  student_teacher_ratio: number | null;
  annual_fee: string | null;
  average_rating: number | null;
  review_count: number;
  actual_review_count?: number;
  display_review_count?: number;
  actual_view_count?: number;
  display_view_count?: number;
  shortlist_count?: number;
  academics_rating?: number | null;
  facilities_rating?: number | null;
  safety_rating?: number | null;
  communication_rating?: number | null;
  grades_range?: string | null;
  boarding_required: boolean;
  is_featured: boolean;
  contact_details_visible?: boolean;
  promotion?: SchoolPromotion | null;
  status: boolean;
  published_at: string | null;
  updated_at: string;
};

export type PaginatedResponse<T> = {
  count?: number;
  next: string | null;
  previous: string | null;
  results: T[];
};
export type CountryListItem = {
  country_id: string;
  country_code: string;
  country_name: string;
  slug: string;
  status: boolean;
  created_at: string;
  updated_at: string;
};
export type StateListItem = {
  state_id: string;
  country_id: string;
  country_code: string;
  country_name: string;
  state_code: string;
  state_name: string;
  schools_count?: number;
  boarding_schools_count?: number;
  colleges_count?: number;
  engineering_colleges_count?: number;
  management_colleges_count?: number;
  slug: string;
  status: boolean;
  created_at: string;
  updated_at: string;
};
export type CityListItem = {
  city_id: string;
  state_id: string;
  state_code: string;
  state_name: string;
  country_id: string;
  country_code: string;
  country_name: string;
  country_slug?: string;
  state_slug?: string;
  city_code: string;
  city_name: string;
  schools_count?: number;
  boarding_schools_count?: number;
  featured_schools_count?: number;
  colleges_count?: number;
  engineering_colleges_count?: number;
  management_colleges_count?: number;
  slug: string;
  status: boolean;
  created_at: string;
  updated_at: string;
};
export type LocationListItem = {
  location_id: string;
  city_id: string;
  city_code: string;
  city_name: string;
  state_id: string;
  state_code: string;
  state_name: string;
  country_id: string;
  country_code: string;
  country_name: string;
  location_code: string;
  location_name: string;
  slug: string;
  status: boolean;
  created_at: string;
  updated_at: string;
};
export type SchoolFilters = {
  search?: string;
  country?: string;
  state?: string;
  city?: string;
  location?: string;
  location_group?: string[];
  school_type?: string | string[];
  home_category?: "day-school" | "boarding-schools" | "residential-school";
  board?: string | string[];
  grade?: string | string[];
  min_fee?: number;
  max_fee?: number;
  academic_year?: string;
  gender?: "COED" | "BOYS" | "GIRLS";
  status?: boolean;
  is_featured?: boolean;
  institution_category?: "BOARDING_SCHOOL" | "MANAGEMENT_COLLEGE" | "ENGINEERING_COLLEGE";
  degree_type?: string;
  specialization?: string;
  entrance_exam?: string;
  accreditation_body?: string;
  boarding_required?: boolean;
  page?: number;
  page_size?: number;
  ordering?:
    | "school_name" | "-school_name"
    | "established_year" | "-established_year"
    | "annual_fee" | "-annual_fee"
    | "average_rating" | "-average_rating"
    | "review_count" | "-review_count"
    | "shortlist_count" | "-shortlist_count"
    | "is_featured" | "-is_featured"
    | "created_at" | "-created_at";
};
export type SchoolTypeListItem = {
  school_type_id: string;
  type_code: string;
  type_name: string;
  slug: string;
  status: boolean;
};
export type BoardListItem = {
  board_id: string;
  board_code: string;
  board_name: string;
  slug: string;
  status: boolean;
  updated_at: string;
};
export type GradeListItem = {
  grade_id: string;
  grade_code: string;
  grade_name: string;
  sort_order: number;
  status: boolean;
};
export type FacilityListItem = {
  facility_id: string;
  facility_code: string;
  category: string;
  facility_name: string;
  slug: string;
  icon_url: string | null;
  status: boolean;
};
export type SchoolFAQListItem = {
  faq_id: string;
  question: string;
  answer: string;
  category:
    | "GENERAL"
    | "FINDING"
    | "ADMISSIONS"
    | "COLLEGE_ADMISSIONS"
    | "FEES"
    | "BOARDING"
    | "COURSES"
    | "PARENT_ACCOUNTS"
    | "SCHOOL_PROFILES"
    | "COLLEGE_PROFILES"
    | "PRIVACY";
  page_scope?: "ALL" | "HOME" | "LISTING" | "PROFILE";
  institution_type?: "ALL" | "SCHOOL" | "COLLEGE";
  college_category?: "" | "ENGINEERING" | "MANAGEMENT";
};

export type SchoolPhotoListItem = {
  photo_id: string;
  photo_url: string;
  caption: string;
  alt_text: string;
  category: string;
  sort_order: number;
};

export type SchoolVideoListItem = {
  video_id: string;
  video_url: string;
  thumbnail_url: string;
  caption: string;
  category: string;
  sort_order: number;
};

export async function fetchAllPages<T>(
  firstPage: PaginatedResponse<T>,
  maxPages = 1000,
  init: RequestInit = {},
): Promise<T[]> {
  const items = [...firstPage.results];
  let next = firstPage.next;
  let pages = 1;
  const visited = new Set<string>();
  while (next && pages < maxPages) {
    if (visited.has(next)) {
      throw new Error("The API returned a repeated pagination URL.");
    }
    visited.add(next);
    const page = await request<PaginatedResponse<T>>(next, init);
    items.push(...page.results);
    next = page.next;
    pages += 1;
  }
  return items;
}
export type SchoolDetail = Omit<
  SchoolListItem,
  | "country_id" | "country_name" | "state_id" | "state_name"
  | "city_id" | "city_name" | "location_id" | "location_name"
  | "board_id" | "board_name" | "school_type_id" | "school_type_name"
  | "annual_fee"
  | "verification_status"
> & {
  country: string;
  country_detail: CountryListItem;
  state: string;
  state_detail: StateListItem;
  city: string;
  city_detail: CityListItem;
  location: string | null;
  location_detail: LocationListItem | null;
  phone: string | null;
  email: string | null;
  contact_details_visible?: boolean;
  boards: string[];
  boards_detail: BoardListItem[];
  school_types: string[];
  school_types_detail: SchoolTypeListItem[];
  board: string | null;
  board_detail: BoardListItem | null;
  school_type: string | null;
  school_type_detail: SchoolTypeListItem | null;
  gender: string;
  verification_status: string;
  created_at: string;
  updated_at: string;
  grades_offered_detail: {
    school_grade_id: string;
    grade_id: string;
    grade_code: string;
    grade_name: string;
    sort_order: number;
    seats_available: number | null;
    entry_age_min: number | null;
    entry_age_max: number | null;
  }[];
  facilities_detail: {
    school_facility_id: string;
    facility_id: string;
    facility_code: string;
    facility_name: string;
    category: string;
    icon_url: string | null;
    quantity_or_capacity: number | null;
    description: string | null;
  }[];
  admission_resources_detail: SchoolAdmissionResourceRecord[];
  photos_detail: {
    photo_id: string;
    photo_url: string;
    caption: string;
    alt_text: string;
    category: string;
    sort_order: number;
  }[];
  videos_detail: SchoolVideoListItem[];
  college_detail?: {
    approval_bodies?: string;
    naac_grade?: string;
    naac_grade_display?: string;
    nba_accredited?: boolean | null;
    nirf_ranking?: number | null;
    university_affiliation?: string;
    ownership_type?: string;
    ownership_type_display?: string;
    campus_size_acres?: string | number | null;
    hostel_available?: boolean | null;
  } | null;
  college_programs?: {
    program_id: string;
    degree_type: string;
    degree_type_display: string;
    program_name: string;
    specialization?: string;
    specializations?: string[];
    degree_level?: string | null;
    degree_level_display?: string | null;
    duration_years?: number | null;
    seats_available?: number | null;
    annual_tuition_fee?: string | null;
    total_course_fee?: string | null;
    eligibility_criteria?: string;
    accepted_exams?: string;
    entrance_exams?: string[];
    source_fee_text?: string;
    cutoffs?: {
      exam_name: string;
      academic_year_code?: string;
      quota?: string;
      category?: string;
      round_number?: number | null;
      opening_rank?: number | null;
      closing_rank?: number | null;
      percentile_score?: string | null;
    }[];
  }[];
  college_placements?: {
    academic_year_code?: string;
    highest_package_lpa?: string | null;
    average_package_lpa?: string | null;
    median_package_lpa?: string | null;
    placement_percentage?: string | null;
    total_offers?: number | null;
    total_recruiters?: number | null;
    top_recruiters?: string;
  }[];
  boarding_profile?: {
    boarding_pattern?: string;
    hostel_available?: boolean | null;
    hostel_capacity?: number | null;
    accommodation_notes?: string;
    meals_provided?: boolean | null;
    meals_notes?: string;
    medical_support_available?: boolean | null;
    safety_notes?: string;
  } | null;
  accreditations?: {
    accreditation_id: string;
    body: string;
    kind: string;
    grade_or_status: string;
    scope_label: string;
    valid_from: string | null;
    valid_to: string | null;
    rank_year: number | null;
    rank_category: string;
    rank_value: number | null;
    rank_band: string;
    program_name: string;
  }[];
};

export type CollegeListItem = {
  college_id: string;
  college_code: string;
  college_name: string;
  slug: string;
  categories: ("ENGINEERING" | "MANAGEMENT")[];
  country_id: string;
  country_name: string;
  country_slug?: string;
  state_id: string;
  state_name: string;
  state_slug: string;
  city_id: string;
  city_name: string;
  city_slug: string;
  gender?: "COED" | "BOYS" | "GIRLS" | "";
  address: string;
  phone?: string;
  email?: string;
  website: string;
  ownership_display?: string;
  logo_url: string;
  cover_image_url: string;
  established_year: number | null;
  verification_status: string;
  is_featured?: boolean;
  contact_details_visible?: boolean;
  average_rating: number | null;
  review_count: number;
  actual_review_count?: number;
  display_review_count?: number;
  actual_view_count?: number;
  display_view_count?: number;
  profile_view_count?: number;
  listing_click_count?: number;
  search_result_click_count?: number;
  shortlist_count?: number;
  shortlist_add_count?: number;
  enquiry_count?: number;
  popular_score?: number;
};

export type CollegeDirectorySpecialization = {
  name: string;
  college_count: number;
};

export type CollegeDirectoryCourse = {
  degree_type: string;
  degree_type_display: string;
  college_count: number;
  specializations: CollegeDirectorySpecialization[];
};

export type CollegeDetail = CollegeListItem & {
  locality: string;
  pincode: string;
  phone: string;
  email: string;
  about: string;
  ownership: string;
  institution_type: string;
  source_name: string;
  source_url: string;
  detail: {
    approval_bodies: string;
    naac_grade: string;
    naac_grade_display: string;
    nba_accredited: boolean | null;
    nirf_ranking: number | null;
    university_affiliation: string;
    ownership_type: string;
    ownership_type_display: string;
    campus_size_acres: string | null;
    hostel_available: boolean | null;
  } | null;
  photos: {
    image_url: string;
    source_url: string;
    category: string;
    caption: string;
    alt_text: string;
    sort_order: number;
  }[];
  facilities: {
    facility_name: string;
    category: string;
    available: boolean;
    quantity_or_capacity: number | null;
    description: string;
  }[];
  source_facilities: string[];
  placements: {
    academic_year_code: string;
    highest_package_lpa: string | null;
    average_package_lpa: string | null;
    median_package_lpa: string | null;
    placement_percentage: string | null;
    total_offers: number | null;
    total_recruiters: number | null;
    top_recruiters: string[];
  }[];
  accreditations: {
    body: string;
    body_display: string;
    kind: string;
    kind_display: string;
    grade_or_status: string;
    scope_label: string;
    rank_year: number | null;
    rank_category: string;
    rank_value: number | null;
    rank_band: string;
    source_url: string | null;
  }[];
  source_details: {
    dataset: string;
    source_name: string;
    source_url: string;
    collected_on: string | null;
    section_name: string;
    section_type: string;
    record_type: string;
    heading: string;
    page_title: string;
    field: string;
    value: string;
  }[];
  profile_details: {
    source_name: string;
    source_url: string;
    collected_at: string;
    details: Record<string, unknown>;
  } | null;
  programs: {
    program_id: string;
    degree_type: string;
    degree_type_display: string;
    program_name: string;
    specialization: string;
    specializations: string[];
    degree_level: string | null;
    degree_level_display: string | null;
    duration_years: number | null;
    seats_available: number | null;
    annual_tuition_fee: string | null;
    total_course_fee: string | null;
    fee_source_text: string;
    fee_source_url: string;
    source_url: string;
    eligibility_source_url: string;
    entrance_exams_source_url: string;
    eligibility_criteria: string;
    entrance_exams: string[];
    cutoffs: {
      exam_name: string;
      academic_year_code: string;
      quota: string;
      category: string;
      round_number: number | null;
      opening_rank: number | null;
      closing_rank: number | null;
      percentile_score: string | null;
    }[];
  }[];
};

export const schools = {
  popular: (filters: SchoolFilters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (Array.isArray(value)) {
        value.forEach((item) => params.append(key, item));
      } else if (value !== undefined && value !== "") {
        params.set(key, String(value));
      }
    });
    const query = params.toString();
    return request<SchoolListItem[]>(
      `/schools/schools/popular/${query ? `?${query}` : ""}`,
    );
  },
  trackEngagement: (
    schoolId: string,
    eventType: "SCHOOL_VIEW" | "LISTING_CLICK" | "COMPARE_ADD",
  ) => trackEngagement("/schools/engagement/", {
    school_id: schoolId,
    event_type: eventType,
  }),
  list: (filters: SchoolFilters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (Array.isArray(value)) {
        value.forEach((item) => params.append(key, item));
      } else if (value !== undefined && value !== "") {
        params.set(key, String(value));
      }
    });
    const query = params.toString();
    return request<PaginatedResponse<SchoolListItem>>(
      `/schools/schools/${query ? `?${query}` : ""}`,
    );
  },
  page: (url: string) => request<PaginatedResponse<SchoolListItem>>(url),
  types: () => request<PaginatedResponse<SchoolTypeListItem>>("/schools/school-types/"),
  boards: () => request<PaginatedResponse<BoardListItem>>("/schools/boards/"),
  facilities: () => request<PaginatedResponse<FacilityListItem>>("/schools/facilities/"),
  grades: () => request<PaginatedResponse<GradeListItem>>("/schools/grades/"),
  faqs: (filters: Partial<Record<
    | "country"
    | "state"
    | "city"
    | "location"
    | "board"
    | "school_type"
    | "page_scope"
    | "institution_type"
    | "college_category",
    string
  >> = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    const query = params.toString();
    return request<SchoolFAQListItem[]>(`/schools/faqs/${query ? `?${query}` : ""}`);
  },
  retrieve: (uuid: string) => request<SchoolDetail>(`/schools/schools/${uuid}/`),
  adminPreview: (schoolId: string) =>
    authRequest<SchoolDetail>(`/schools/schools/${encodeURIComponent(schoolId)}/`),
  /**
   * Direct slug lookup via the dedicated backend by-slug endpoint.
   * One DB hit, one HTTP round-trip (no more list+search+loop).
   * Returns the full SchoolDetail with nested facilities and grades.
   */
  bySlug: (slug: string) => request<SchoolDetail>(`/schools/schools/by-slug/${encodeURIComponent(slug)}/`),
  mine: () => authRequest<SchoolPortalData>("/schools/schools/mine/"),
  updateMine: (payload: SchoolPortalUpdate) =>
    authRequest<SchoolPortalData>("/schools/schools/mine/", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
};

export type SchoolClaimStatus =
  | "UNCLAIMED"
  | "PENDING"
  | "UNDER_REVIEW"
  | "ADDITIONAL_INFORMATION_REQUIRED"
  | "APPROVED"
  | "REJECTED"
  | "REVOKED"
  | "VERIFIED"
  | "NOT_ELIGIBLE";

export type SchoolClaimRecord = {
  claim_id: string;
  school: string | null;
  college: string | null;
  school_name_detail: string;
  institution_type: "SCHOOL" | "COLLEGE";
  institution_category: string | null;
  status: SchoolClaimStatus;
  ownership_suspended: boolean;
  suspension_reason: string;
  applicant_full_name: string;
  designation: string;
  official_email: string;
  mobile_number: string;
  school_name: string;
  relationship: string;
  reason: string;
  submitted_at: string;
  admin_notes?: string;
  applicant_message?: string;
  audit_history: Array<{
    action: string;
    from_status: string;
    to_status: string;
    actor: string;
    created_at: string;
    note?: string;
  }>;
  email_verified: boolean;
  mobile_verified: boolean;
  domain_verified: boolean;
  documents: Array<{
    document_id: string;
    document_type: "AUTHORIZATION" | "SUPPORTING";
    original_name: string;
    mime_type: string;
    uploaded_at: string;
  }>;
};

export const schoolClaims = {
  register: (payload: {
    school_id?: string;
    college_id?: string;
    full_name: string;
    designation: string;
    email: string;
    username: string;
    phone: string;
    password: string;
    password_confirm: string;
    cf_turnstile_token?: string;
  }) =>
    request<{ detail: string; otp_required: true; purpose: "register"; email: string; debug_code?: string }>(
      "/schools/claims/register/",
      { method: "POST", body: JSON.stringify(payload) },
    ),
  status: (institutionId: string, institutionType: "SCHOOL" | "COLLEGE" = "SCHOOL") =>
    request<{ eligible: boolean; claimed: boolean; status: SchoolClaimStatus; claim_id?: string }>(
      `/schools/claims/status/?${institutionType === "COLLEGE" ? "college" : "school"}=${encodeURIComponent(institutionId)}`,
    ),
  mine: async () => {
    const result = await authRequest<PaginatedResponse<SchoolClaimRecord> | SchoolClaimRecord[]>(
      "/schools/claims/mine/",
    );
    return Array.isArray(result) ? result : result.results;
  },
  list: () => authRequest<{ count: number; results: SchoolClaimRecord[] } | SchoolClaimRecord[]>(
    "/schools/claims/",
  ),
  create: (payload: FormData) =>
    authRequest<SchoolClaimRecord>("/schools/claims/", { method: "POST", body: payload }),
  additionalDocuments: (claimId: string, payload: FormData) =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/additional-documents/`, {
      method: "POST",
      body: payload,
    }),
  markUnderReview: (claimId: string, note = "") =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/mark_under_review/`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  requestInformation: (claimId: string, note: string) =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/request-information/`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  approve: (claimId: string, note = "") =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/approve/`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  reject: (claimId: string, note: string) =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/reject/`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  revoke: (claimId: string, note = "") =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/revoke/`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  suspendOwnership: (claimId: string, reason: string) =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/suspend-ownership/`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  reinstateOwnership: (claimId: string, note = "") =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/reinstate-ownership/`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  verifyContact: (claimId: string, contact: "email" | "mobile", note: string) =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/verify-contact/`, {
      method: "POST",
      body: JSON.stringify({ contact, note }),
    }),
  addInternalNote: (claimId: string, note: string) =>
    authRequest<SchoolClaimRecord>(`/schools/claims/${claimId}/internal-note/`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
};

export const colleges = {
  trackEngagement: (
    collegeId: string,
    eventType: "PROFILE_VIEW" | "LISTING_CLICK" | "SEARCH_RESULT_CLICK",
  ) => trackEngagement("/colleges/engagement/", {
    college_id: collegeId,
    event_type: eventType,
  }),
  list: (filters: {
    category: "ENGINEERING" | "MANAGEMENT";
    is_featured?: boolean;
    country?: string;
    state?: string;
    city?: string;
    location?: string;
    gender?: "COED" | "BOYS" | "GIRLS";
    search?: string;
    course?: string;
    specialization?: string;
    ownership?: string;
    affiliation?: string;
    accreditation?: string;
    entrance_exam?: string;
    min_fee?: string;
    max_fee?: string;
    academic_year?: string;
    ordering?: string;
    page?: number;
    page_size?: number;
  }) => {
    const params = new URLSearchParams();
    params.set("category_assignments__category__category", filters.category);
    for (const key of [
      "country",
      "state",
      "city",
      "location",
      "gender",
      "is_featured",
      "search",
      "course",
      "specialization",
      "ownership",
      "affiliation",
      "accreditation",
      "entrance_exam",
      "min_fee",
      "max_fee",
      "academic_year",
      "ordering",
      "page",
      "page_size",
    ] as const) {
      const value = filters[key];
      if (value !== undefined && value !== "") params.set(key, String(value));
    }
    return request<PaginatedResponse<CollegeListItem>>(
      `/colleges/institutions/?${params.toString()}`,
    );
  },
  directoryFacets: (category: "ENGINEERING" | "MANAGEMENT") =>
    request<{
      results: CollegeDirectorySpecialization[];
      courses: CollegeDirectoryCourse[];
    }>(
      `/colleges/institutions/directory-facets/?category=${category}`,
    ),
  bySlug: (slug: string) =>
    request<CollegeDetail>(`/colleges/institutions/by-slug/${encodeURIComponent(slug)}/`),
  retrieve: (id: string) =>
    request<CollegeDetail>(`/colleges/institutions/${encodeURIComponent(id)}/`),
  programs: (filters: {
    institution?: string;
    category?: "ENGINEERING" | "MANAGEMENT";
    page?: number;
    page_size?: number;
  } = {}) => {
    const params = new URLSearchParams();
    if (filters.institution) params.set("institution", filters.institution);
    if (filters.category) params.set("institution__categories__category", filters.category);
    if (filters.page) params.set("page", String(filters.page));
    if (filters.page_size) params.set("page_size", String(filters.page_size));
    const query = params.toString();
    return request<PaginatedResponse<CollegeProgram>>(
      `/colleges/programs/${query ? `?${query}` : ""}`,
    );
  },
  placements: (institutionId?: string) =>
    request<CollegePlacement[]>(`/colleges/placements/${institutionId ?? ""}`),
  cutoffs: (programId?: string) =>
    request<CollegeCutoff[]>(`/colleges/cutoffs/${programId ?? ""}`),
};

// ---------- Geography (cascading dropdowns) ----------
export const geography = {
  countries: () => request<PaginatedResponse<CountryListItem>>("/geography/countries/"),
  states: (init?: RequestInit) =>
    request<PaginatedResponse<StateListItem>>("/geography/states/", init),
  cities: () => request<PaginatedResponse<CityListItem>>("/geography/cities/"),
  locations: () => request<PaginatedResponse<LocationListItem>>("/geography/locations/"),
  statesOf: (countryId: string) =>
    request<PaginatedResponse<StateListItem>>(`/geography/countries/${countryId}/states/`),
  citiesOf: (stateId: string) =>
    request<PaginatedResponse<CityListItem>>(`/geography/states/${stateId}/cities/`),
  locationsOf: (cityId: string) =>
    request<PaginatedResponse<LocationListItem>>(`/geography/cities/${cityId}/locations/`),
  searchCities: (query: string, init?: RequestInit) =>
    request<PaginatedResponse<CityListItem>>(
      `/geography/cities/?search=${encodeURIComponent(query)}`,
      init,
    ),
};

// ---------- Public search autocomplete (schools + locations) ----------
export type SearchSchoolSuggestion = {
  school_id: string;
  school_name: string;
  short_name: string;
  slug: string;
  school_image_url: string;
  school_logo_url: string;
  country_slug: string;
  state_slug: string;
  state_name: string;
  city_slug: string;
  city_name: string;
  location_slug: string | null;
  school_type_name: string | null;
  school_type_names: string[];
  board_name: string | null;
  verification_status: string;
  is_featured: boolean;
  review_count?: number;
  profile_view_count?: number;
};

export type SearchCollegeSuggestion = {
  college_id: string;
  college_name: string;
  slug: string;
  state_slug: string;
  state_name: string;
  city_slug: string;
  city_name: string;
  logo_url: string;
  cover_image_url: string;
  categories: Array<"ENGINEERING" | "MANAGEMENT">;
  review_count: number;
  profile_view_count: number;
  verification_status: string;
};

export type SearchLocationKind = "state" | "city" | "locality";

export type SearchLocationSuggestion = {
  kind: SearchLocationKind;
  name: string;
  slug: string;
  country_slug: string | null;
  state_slug: string | null;
  city_slug: string | null;
  location_slug: string | null;
  schools_count: number;
};

export type SearchSuggestions = {
  query: string;
  schools: SearchSchoolSuggestion[];
  colleges?: SearchCollegeSuggestion[];
  locations: SearchLocationSuggestion[];
};

export const searchApi = {
  suggest: (query: string, limit = 8) =>
    request<SearchSuggestions>(
      `/search/suggestions/?q=${encodeURIComponent(query)}&limit=${limit}`,
    ),
};

// ---------- Admissions Enquiries (Parent & Guest submissions) ----------
export type EnquirySource = "WEBSITE" | "GOOGLE" | "REFERENCE" | "EXPO" | "OTHER";
export type EnquiryStatus =
  | "NEW"
  | "ASSIGNED"
  | "IN_PROGRESS"
  | "CALL_BACK"
  | "CONVERTED"
  | "CLOSED_LOST"
  | "SPAM";
export type ApplicationStatus =
  | "SUBMITTED"
  | "RECEIVED"
  | "UNDER_REVIEW"
  | "DOCUMENTS_REQUIRED"
  | "INTERACTION_SCHEDULED"
  | "INTERACTION_COMPLETED"
  | "OFFERED"
  | "ACCEPTED"
  | "REJECTED"
  | "WITHDRAWN";
export type EnquiryPriority = "LOW" | "MEDIUM" | "HIGH" | "URGENT";

type NewEnquiryFields = {
  child?: string;
  academic_year?: string;
  applying_for_grade?: string;
  applying_for_grade_name?: string;
  source?: EnquirySource;
  priority?: EnquiryPriority;
  message?: string;
  child_name?: string;
  child_dob?: string;
  child_gender?: "BOY" | "GIRL" | "MALE" | "FEMALE" | "OTHER";
  college_program?: string;
  parent_email?: string;
  parent_phone?: string;
  parent_full_name?: string;
  cf_turnstile_token?: string;
};
export type NewEnquiryInput = NewEnquiryFields & (
  | { school: string; college?: never }
  | { college: string; school?: never }
);

export type EnquiryListItem = {
  enquiry_id: string;
  enquiry_code: string;
  status: EnquiryStatus;
  priority: EnquiryPriority;
  created_at: string;
  message: string | null;
  school: string | null;
  school_id: string | null;
  school_name: string | null;
  college: string | null;
  college_id: string | null;
  college_name: string | null;
  college_program_id: string | null;
  academic_year_code: string | null;
  applying_for_grade_display: string | null;
  child_display_name: string | null;
  guest_full_name: string;
  guest_email: string;
  guest_phone: string;
};

export type CounsellingRequestInput = {
  parent_name: string;
  email?: string;
  phone: string;
  request_type?: "ADMISSION_COUNSELLING" | "COURSE_SELECTION" | "COLLEGE_SELECTION";
  home_city?: string;
  preferred_country?: string;
  preferred_state?: string;
  preferred_states?: string[];
  preferred_cities: string[];
  grades: string[];
  school_types?: string[];
  boards?: string[];
  preferred_school?: string;
  message?: string;
  cf_turnstile_token?: string;
};

export type CounsellingRequestResult = {
  request_id: string;
  reference: string;
  status: "NEW" | "CONTACTED" | "CLOSED";
  created_at: string;
};

export type FeeStructureListItem = {
  id: string;
  structure_code: string;
  structure_name: string;
  school_id: string;
  school_code: string;
  school_name: string;
  academic_year_id: string;
  academic_year_code: string;
  effective_from: string;
  effective_to: string | null;
  payment_terms_id: string | null;
  payment_terms_name: string | null;
  status: boolean;
  published: boolean;
};

export type FeeItemListItem = {
  id: string;
  fee_structure_id: string;
  fee_structure_code: string;
  item_code: string;
  item_name: string;
  category: string;
  grade_id: string | null;
  grade_name: string | null;
  school_type_id: string | null;
  school_type_name: string | null;
  stream: "" | "SCIENCE" | "COMMERCE" | "ARTS";
  stream_display: string;
  amount: string | null;
  payment_frequency: "ONE_TIME" | "ANNUAL" | "QUARTERLY" | "HALF_YEARLY" | "TERM" | "MONTHLY" | "BY_DISTANCE" | "DYNAMIC";
  payment_frequency_display: string;
  description: string;
  tax: string;
  is_refundable: boolean;
  sort_order: number;
};

export type AcademicYearListItem = {
  id: string;
  code: string;
  name: string;
  is_current: boolean;
  status: boolean;
  start: string;
  end: string;
};

export type FeeEstimateInput = {
  school_ids: string[];
  grade_ids: string[];
  school_type_id: string;
  academic_year_id: string;
  stream?: "" | "SCIENCE" | "COMMERCE" | "ARTS";
};

export type FeeEstimateItem = {
  item_name: string;
  category: string;
  frequency: FeeItemListItem["payment_frequency"];
  stream: FeeItemListItem["stream"] | null;
  amount_per_payment: string | null;
  annualized_amount: string | null;
  one_time_amount: string | null;
  refundable: boolean;
  variable: boolean;
};

export type FeeEstimateResult = {
  school_id: string;
  school_name: string;
  grade_id: string;
  grade_name: string;
  stream: FeeItemListItem["stream"] | null;
  slug: string;
  city_name: string;
  state_name: string;
  country_slug: string;
  state_slug: string;
  city_slug: string;
  location_slug: string | null;
  academic_year: string | null;
  fees_available: boolean;
  complete: boolean;
  annual_total: string | null;
  first_year_total: string | null;
  monthly_recurring_total: string | null;
  known_annual_subtotal: string;
  known_one_time_subtotal: string;
  last_updated: string | null;
  items: FeeEstimateItem[];
};

export const fees = {
  academicYears: () =>
    request<PaginatedResponse<AcademicYearListItem>>("/fees/academic-years/?status=true"),
  structuresForSchool: (schoolId: string) =>
    request<PaginatedResponse<FeeStructureListItem>>(
      `/fees/fee-structures/?school=${encodeURIComponent(schoolId)}&status=true&published=true`,
    ),
  itemsForStructure: (structureId: string, gradeId?: string) =>
    request<PaginatedResponse<FeeItemListItem>>(
      `/fees/fee-items/?fee_structure=${encodeURIComponent(structureId)}${gradeId ? `&grade=${encodeURIComponent(gradeId)}` : ""}`,
    ),
  estimate: (input: FeeEstimateInput) =>
    request<{ results: FeeEstimateResult[] }>("/fees/estimate/", {
      method: "POST",
      body: JSON.stringify(input),
    }),
};

export type GuideSection = { heading: string; body: string[] };
export type GuideArticle = {
  slug: string;
  title: string;
  summary: string;
  coverImageUrl?: string;
  updated: string;
  readingMinutes: number;
  category: string;
  sections: GuideSection[];
};
export type GuideSummary = Omit<GuideArticle, "sections">;
export type ParentRecentSchool = {
  recent_view_id: string;
  school_id: string;
  school_name: string;
  slug: string;
  viewed_at: string;
  city_name: string;
  state_name: string;
  country_slug: string;
  state_slug: string;
  city_slug: string;
  location_slug: string | null;
  school_types_detail: SchoolTypeListItem[];
};

export const GUIDE_CONTENT_REVALIDATE_SECONDS = 60 * 60;

export const guideContent = {
  list: (init?: RequestInit) => request<PaginatedResponse<GuideSummary>>("/guides/articles/", init),
  bySlug: (slug: string, init?: RequestInit) =>
    request<GuideArticle>(`/guides/articles/${encodeURIComponent(slug)}/`, init),
  categories: (init?: RequestInit) =>
    request<PaginatedResponse<{ slug: string; name: string }>>("/guides/categories/", init),
};

export type BlogCategoryItem = {
  name: string;
  slug: string;
  description: string;
  image_url: string | null;
  display_order: number;
};

export type BlogCard = {
  title: string;
  slug: string;
  short_description: string;
  cover_image_url: string | null;
  category: { name: string; slug: string };
  author_name: string;
  featured: boolean;
  reading_time_minutes: number;
  published_at: string | null;
  updated_at: string;
};

export type BlogHeading = { id: string; text: string; level: number };

export type BlogArticle = BlogCard & {
  content: string;
  headings: BlogHeading[];
  related: BlogCard[];
  meta_title: string;
  meta_description: string;
  canonical_url: string;
  status: "draft" | "published" | "archived";
  created_at: string;
};

export type BlogSubscriptionResult = {
  subscribed: boolean;
  already_subscribed: boolean;
};

function blogQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  const query = search.toString();
  return query ? `?${query}` : "";
}

export const blogs = {
  list: (page = 1, pageSize = 9) =>
    request<PaginatedResponse<BlogCard>>(`/blogs/${blogQuery({ page, page_size: pageSize })}`),
  featured: () =>
    request<PaginatedResponse<BlogCard>>(`/blogs/featured/${blogQuery({ page_size: 6 })}`),
  latest: (page = 1) =>
    request<PaginatedResponse<BlogCard>>(`/blogs/latest/${blogQuery({ page, page_size: 9 })}`),
  byCategory: (slug: string, page = 1) =>
    request<PaginatedResponse<BlogCard>>(
      `/blogs/category/${encodeURIComponent(slug)}/${blogQuery({ page, page_size: 9 })}`,
    ),
  search: (q: string, page = 1) =>
    request<PaginatedResponse<BlogCard>>(`/blogs/search/${blogQuery({ q, page, page_size: 9 })}`),
  bySlug: (slug: string) =>
    request<BlogArticle>(`/blogs/${encodeURIComponent(slug)}/`),
  preview: (slug: string) =>
    authRequest<BlogArticle>(`/blogs/preview/${encodeURIComponent(slug)}/`),
  categories: () =>
    request<PaginatedResponse<BlogCategoryItem>>(`/blog-categories/${blogQuery({ page_size: 50 })}`),
  subscribe: (email: string, consent: boolean, cfTurnstileToken = "") =>
    request<BlogSubscriptionResult>("/blogs/subscribe/", {
      method: "POST",
      body: JSON.stringify({ email, consent, cf_turnstile_token: cfTurnstileToken }),
    }),
};

export const admissions = {
  /**
   * Submit a new admission enquiry. Auth NOT required (guest enquiries allowed).
   * If the caller is an authenticated PARENT, the backend auto-links their
   * parent_profile_id to the new enquiry record.
   */
  createEnquiry: (payload: NewEnquiryInput) => {
    const init: RequestInit = {
      method: "POST",
      body: JSON.stringify(payload),
      headers: engagementSessionHeaders(),
    };
    if (tokensProvider?.get()) {
      return authRequest<EnquiryListItem>("/admissions/enquiries/", init);
    }
    return request<EnquiryListItem>("/admissions/enquiries/", init);
  },
  submitCounselling: (payload: CounsellingRequestInput) =>
    request<CounsellingRequestResult>("/admissions/counselling-requests/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  list: () => authRequest<PaginatedResponse<EnquiryListItem>>("/admissions/enquiries/"),
};

export type ParentChildRecord = {
  child_id: string;
  name: string;
  dob: string;
  gender: "MALE" | "FEMALE" | "OTHER";
  current_grade: string | null;
  current_grade_id: string | null;
  current_grade_name: string | null;
};

export const parentChildren = {
  list: () =>
    authRequest<PaginatedResponse<ParentChildRecord> | ParentChildRecord[]>("/admissions/children/"),
  create: (payload: Pick<ParentChildRecord, "name" | "dob" | "gender">) =>
    authRequest<ParentChildRecord>("/admissions/children/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (id: string, payload: Pick<ParentChildRecord, "name" | "dob" | "gender">) =>
    authRequest<ParentChildRecord>(`/admissions/children/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  remove: (id: string) =>
    authRequest<void>(`/admissions/children/${id}/`, { method: "DELETE" }),
};

// ---------- Reviews & Ratings ----------
export type ReviewStatus = "PENDING" | "APPROVED" | "REJECTED";

export type ReviewListItem = {
  review_id: string;
  school_id: string;
  school_name: string;
  school_slug: string;
  college_id: string | null;
  college_name: string | null;
  college_slug: string | null;
  college_categories?: ("ENGINEERING" | "MANAGEMENT")[];
  institution_type: "SCHOOL" | "COLLEGE";
  school_image_url?: string;
  school_logo_url?: string;
  school_country_slug?: string;
  school_state_slug?: string;
  school_city_slug?: string;
  school_location_slug?: string | null;
  school_city_name?: string;
  school_state_name?: string;
  school_type_name?: string | null;
  school_type_names?: string[];
  user: number | null;
  author_name: string;
  reviewer_role: "PARENT" | "STUDENT" | "ALUMNI";
  rating: number;
  academics_rating: number | null;
  facilities_rating: number | null;
  safety_rating: number | null;
  communication_rating: number | null;
  title: string;
  body: string;
  status: ReviewStatus;
  is_verified: boolean;
  moderated_by: number | null;
  moderated_at: string | null;
  school_response?: string;
  school_response_at?: string | null;
  created_at: string;
};

export type SchoolRatingSummary = {
  school_id?: string;
  school_name?: string;
  college_id?: string;
  college_name?: string;
  average_rating: number | null;
  review_count: number;
  distribution: Record<string, number>;
  category_ratings: Record<
    "academics_rating" | "facilities_rating" | "safety_rating" | "communication_rating",
    { average: number | null; count: number }
  >;
};

export type PublicRatingSummary = {
  average_rating: number | null;
  review_count: number;
  distribution: Record<string, number>;
};

type ReviewInputFields = {
  rating: number;
  reviewer_role: "PARENT" | "STUDENT" | "ALUMNI";
  academics_rating?: number;
  facilities_rating?: number;
  safety_rating?: number;
  communication_rating?: number;
  title?: string;
  body?: string;
  author_name?: string;
  cf_turnstile_token?: string;
};
export type ReviewInput = ReviewInputFields & (
  | { school: string; college?: never }
  | { college: string; school?: never }
);

export type ReviewFilters = {
  country?: string;
  state?: string;
  city?: string;
  location?: string;
  boards?: string[];
};

export const reviews = {
  /** Published reviews for a school (public). */
  forSchool: (schoolId: string) =>
    request<PaginatedResponse<ReviewListItem>>(
      `/reviews/?school=${encodeURIComponent(schoolId)}&ordering=-created_at`,
    ),
  /** Published reviews for a college (public). */
  forCollege: (collegeId: string) =>
    request<PaginatedResponse<ReviewListItem>>(
      `/reviews/?college=${encodeURIComponent(collegeId)}&ordering=-created_at`,
    ),
  /** Most recent published reviews across the whole directory (public). */
  latest: (schoolTypes: string[] = [], filters: ReviewFilters = {}) => {
    const params = new URLSearchParams({ ordering: "-created_at" });
    schoolTypes.forEach((schoolType) => params.append("school_type", schoolType));
    if (filters.country) params.set("country", filters.country);
    if (filters.state) params.set("state", filters.state);
    if (filters.city) params.set("city", filters.city);
    if (filters.location) params.set("location", filters.location);
    filters.boards?.forEach((board) => params.append("board", board));
    return request<PaginatedResponse<ReviewListItem>>(`/reviews/?${params.toString()}`);
  },
  page: (url: string) => request<PaginatedResponse<ReviewListItem>>(url),
  /** Pending queue for authorised platform reviewers. */
  moderationQueue: () =>
    authRequest<PaginatedResponse<ReviewListItem>>(
      "/reviews/?status=PENDING&ordering=-created_at",
    ),
  /** Change only the moderation decision; review content is never sent. */
  moderate: (reviewId: string, decision: "approve" | "reject") =>
    authRequest<ReviewListItem>(`/reviews/${reviewId}/${decision}/`, {
      method: "POST",
    }),
  /** Aggregate rating for a school (public). */
  summary: (schoolId: string) =>
    request<SchoolRatingSummary>(
      `/reviews/summary/?school=${encodeURIComponent(schoolId)}`,
    ),
  collegeSummary: (collegeId: string) =>
    request<SchoolRatingSummary>(
      `/reviews/summary/?college=${encodeURIComponent(collegeId)}`,
    ),
  /** Aggregate rating across all published directory reviews (public). */
  publicSummary: (schoolTypes: string[] = [], filters: ReviewFilters = {}) => {
    const params = new URLSearchParams();
    schoolTypes.forEach((schoolType) => params.append("school_type", schoolType));
    if (filters.country) params.set("country", filters.country);
    if (filters.state) params.set("state", filters.state);
    if (filters.city) params.set("city", filters.city);
    if (filters.location) params.set("location", filters.location);
    filters.boards?.forEach((board) => params.append("board", board));
    const query = params.toString();
    return request<PublicRatingSummary>(
      `/reviews/public-summary/${query ? `?${query}` : ""}`,
    );
  },
  /** Submit a review. Requires authentication. */
  create: (payload: ReviewInput) =>
    authRequest<ReviewListItem>("/reviews/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export function schoolDetailToListItem(school: SchoolDetail): SchoolListItem {
  return {
    school_id: school.school_id,
    school_code: school.school_code,
    school_name: school.school_name,
    short_name: school.short_name,
    school_logo_url: school.school_logo_url,
    school_image_url: school.school_image_url,
    school_photos: school.photos_detail.slice(0, 3),
    videos_count: school.videos_detail.length,
    slug: school.slug,
    country_id: school.country_detail.country_id,
    country_name: school.country_detail.country_name,
    state_id: school.state_detail.state_id,
    state_name: school.state_detail.state_name,
    city_id: school.city_detail.city_id,
    city_name: school.city_detail.city_name,
    country_slug: school.country_detail.slug,
    state_slug: school.state_detail.slug,
    city_slug: school.city_detail.slug,
    location_id: school.location_detail?.location_id ?? null,
    location_name: school.location_detail?.location_name ?? null,
    location_slug: school.location_detail?.slug ?? null,
    boards_detail: school.boards_detail,
    school_types_detail: school.school_types_detail,
    board_id: school.board_detail?.board_id ?? null,
    board_name: school.board_detail?.board_name ?? null,
    school_type_id: school.school_type_detail?.school_type_id ?? null,
    school_type_name: school.school_type_detail?.type_name ?? null,
    gender: school.gender,
    verification_status: school.verification_status,
    pincode: school.pincode,
    address: school.address,
    lat: school.lat,
    lng: school.lng,
    phone: school.phone,
    email: school.email,
    contact_details_visible: school.contact_details_visible,
    principal_name: school.principal_name,
    established_year: school.established_year,
    student_teacher_ratio: school.student_teacher_ratio,
    annual_fee: null,
    average_rating: null,
    review_count: 0,
    grades_range: null,
    boarding_required: school.boarding_required,
    is_featured: school.is_featured,
    promotion: school.promotion ?? null,
    status: school.status,
    published_at: school.published_at,
    updated_at: school.updated_at,
  };
}

// ---------- School self-registration & verification ----------

export type SchoolRegistrationInput = {
  institution_category?: "BOARDING_SCHOOL" | "ENGINEERING_COLLEGE" | "MANAGEMENT_COLLEGE";
  school_name: string;
  city: string;
  address: string;
  pincode?: string;
  school_phone?: string;
  school_email?: string;
  website?: string;
  established_year?: number | null;
  gender?: "COED" | "BOYS" | "GIRLS";
  boards?: string[];
  school_types?: string[];
  contact_full_name: string;
  designation?: string;
  username: string;
  email: string;
  phone: string;
  password: string;
  password_confirm: string;
  cf_turnstile_token?: string;
};

export type SchoolRegistrationResult = { detail: string };

export type VerificationStatus = "UNVERIFIED" | "PENDING" | "VERIFIED";

export async function registerSchool(
  payload: SchoolRegistrationInput,
): Promise<SchoolRegistrationResult> {
  return request<SchoolRegistrationResult>("/schools/schools/register/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/** Unreviewed and pending schools, for the staff verification review queue. */
export async function fetchVerificationQueue(): Promise<PaginatedResponse<SchoolListItem>> {
  return authRequest<PaginatedResponse<SchoolListItem>>(
    "/schools/schools/verification-queue/",
  );
}

export async function setSchoolVerification(
  schoolId: string,
  status: VerificationStatus,
  note: string,
): Promise<{ school_id: string; verification_status: string; event_id: string }> {
  return authRequest<{ school_id: string; verification_status: string; event_id: string }>(
    `/schools/schools/${schoolId}/verification/`,
    { method: "POST", body: JSON.stringify({ status, note }) },
  );
}

// ---------- Role dashboards ----------

export type DashboardEnquiry = {
  enquiry_id: string;
  enquiry_code: string;
  status: EnquiryStatus;
  priority: EnquiryPriority;
  created_at: string;
  school_name: string;
  college_name?: string;
  institution_type?: "school" | "college" | "";
  source: string;
  grade_name: string;
  academic_year: string;
  contacts_locked: boolean;
  parent_name: string;
  parent_email: string;
  parent_phone: string;
  child_name: string;
  message: string;
  application_status?: ApplicationStatus;
  updated_at?: string;
};

export type SubscriptionPlanOffer = {
  plan_id: string;
  name: string;
  description: string;
  price: string;
  currency: string;
  duration_days: number;
  lead_access: boolean;
  lead_quota: number | null;
};

export type SubscriptionSummary = {
  active: boolean;
  status: string;
  plan_name: string;
  plan_id: string | null;
  starts_at: string | null;
  expires_at: string | null;
  lead_access: boolean;
  lead_quota: number | null;
};

export type SubscriptionPaymentRow = {
  payment_id: string;
  plan_name: string;
  amount: string;
  currency: string;
  status: string;
  created_at: string;
  verified_at: string | null;
  receipt_number: string;
  receipt_issued_at: string | null;
  refund_reference: string;
  refunded_at: string | null;
};

export type PendingSchool = {
  school_id: string;
  school_name: string;
  school_code: string;
  city_name: string;
  state_name: string;
  verification_status: VerificationStatus;
  created_at: string;
};

export type CompletionStatus =
  | "published"
  | "awaiting_approval"
  | "needs_correction"
  | "missing"
  | "optional";

export type CompletionItem = {
  key: string;
  label: string;
  status: CompletionStatus;
  detail: string;
};

export type CompletionSection = {
  key: string;
  label: string;
  score: number;
  status: CompletionStatus;
  items: CompletionItem[];
};

export type SchoolFacilityRecord = {
  school_facility_id: string;
  facility: string;
  facility_name: string;
  category: string;
  available: boolean;
  quantity_or_capacity: number | null;
  description: string;
};

export type SchoolGradeRecord = {
  school_grade_id: string;
  grade: string;
  grade_name: string;
  grade_code: string;
  seats_available: number | null;
  is_active: boolean;
};

export type SchoolPhotoRecord = {
  photo_id: string;
  photo_url: string;
  caption: string;
  alt_text: string;
  category: string;
  sort_order: number;
};

export type SchoolAdmissionResourceRecord = {
  resource_id: string;
  resource_type: "BROCHURE" | "REQUIRED_DOCUMENT";
  title: string;
  description: string;
  document_url: string;
  created_at?: string;
};

export type SchoolReviewRecord = {
  review_id: string;
  author_name: string;
  rating: number;
  title: string;
  body: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  is_verified: boolean;
  created_at: string;
};

export type SchoolFeeRecord = {
  fee_structure_id: string;
  structure_name: string;
  year_code: string;
  published: boolean;
  status: boolean;
  items: {
    fee_item_id: string;
    item_name: string;
    item_category: string;
    payment_frequency: string;
    stream: "" | "SCIENCE" | "COMMERCE" | "ARTS";
    amount: string | null;
    is_refundable: boolean;
    grade_name: string;
    grade_code: string;
    description: string;
  }[];
};

export type SchoolDashboardData = {
  panel_access: "admin" | "pending";
  academic_year: string;
  school: {
    school_id: string;
    school_name: string;
    school_code: string;
    slug: string;
    verification_status: VerificationStatus;
    status: boolean;
    city_name: string;
    state_name: string;
    country_slug: string;
    state_slug: string;
    city_slug: string;
    location_slug: string | null;
    school_logo_url: string;
    school_image_url: string;
    gender: string;
    admission_open: boolean;
    short_name: string;
    tagline: string;
    about: string;
    website: string;
    phone: string;
    email: string;
    principal_name: string;
    address: string;
    pincode: string;
    established_year: number | null;
    student_teacher_ratio: number | null;
    boards: string[];
    school_type_ids: string[];
    school_types_detail: SchoolTypeListItem[];
    profile_completeness: number;
    pending_profile_change: {
      submitted_at: string;
      changed_fields: string[];
    } | null;
    pending_content_change_count: number;
    latest_content_change: {
      status: "PENDING" | "APPROVED" | "REJECTED";
      content_type: string;
      reviewed_at: string | null;
      review_note: string;
    } | null;
    profile_gaps: string[];
  };
  completion: {
    score: number;
    summary: {
      missing: number;
      awaiting_approval: number;
      needs_correction: number;
      published: number;
    };
    sections: CompletionSection[];
  };
  metrics: {
    classrooms: number;
    laboratories: number;
    academic_facilities: number;
    sports_facilities: number;
    hostel_capacity: number;
    photographs: number;
  };
  facilities: SchoolFacilityRecord[];
  grades: SchoolGradeRecord[];
  photos: SchoolPhotoRecord[];
  admission_resources: SchoolAdmissionResourceRecord[];
  reviews: SchoolReviewRecord[];
  fees: SchoolFeeRecord[];
  catalog: {
    facilities: { facility_id: string; facility_name: string; category: string }[];
    boards: { board_id: string; board_name: string }[];
    school_types: { school_type_id: string; type_name: string; type_code: string }[];
    grades: { grade_id: string; grade_name: string; grade_code: string }[];
    photo_categories: { value: string; label: string }[];
    fee_categories: { value: string; label: string }[];
    fee_frequencies: { value: string; label: string }[];
  };
  stats: {
    enquiries_total: number;
    enquiries_new: number;
    enquiries_this_month: number;
    enquiries_converted: number;
    reviews_published: number;
    reviews_pending: number;
    average_rating: number | null;
  };
  monthly_activity: { month: string; enquiries: number; reviews: number }[];
  enquiry_status: Record<string, number>;
  recent_enquiries: DashboardEnquiry[];
  subscription: SubscriptionSummary;
};

export type SchoolPortalData = {
  school_id: string;
  school_name: string;
  school_code: string;
  short_name: string;
  tagline: string;
  about: string;
  website: string;
  phone: string;
  email: string;
  principal_name: string;
  address: string;
  pincode: string;
  established_year: number | null;
  student_teacher_ratio: number | null;
  school_logo_url: string;
  school_image_url: string;
  gender: string;
  boards: string[];
  school_types: string[];
  admission_open: boolean;
  verification_status: VerificationStatus;
  pending_profile_change: {
    submitted_at: string;
    changed_fields: string[];
  } | null;
};

export type SchoolPortalUpdate = Pick<
  SchoolPortalData,
  | "short_name"
  | "tagline"
  | "about"
  | "website"
  | "phone"
  | "email"
  | "principal_name"
  | "address"
  | "pincode"
  | "established_year"
  | "student_teacher_ratio"
  | "school_logo_url"
  | "school_image_url"
  | "gender"
  | "boards"
  | "school_types"
  | "admission_open"
>;

export type ParentDashboardData = {
  stats: {
    enquiries_total: number;
    enquiries_open: number;
    children: number;
    reviews_total: number;
    reviews_published: number;
    shortlisted: number;
    applications_total: number;
    applications_under_review: number;
    applications_in_progress: number;
    applications_accepted: number;
    applications_rejected: number;
    applications_action_required: number;
    notifications_unread: number;
  };
  notifications: {
    notification_id: string;
    title: string;
    body: string;
    enquiry_id: string | null;
    read: boolean;
    created_at: string;
  }[];
  shortlist: ParentShortlistRecord[];
  recently_viewed_schools: ParentRecentSchool[];
  children: {
    child_id: string;
    name: string;
    date_of_birth: string;
    gender: string;
  }[];
  recent_enquiries: DashboardEnquiry[];
};

export type ParentShortlistRecord = {
  shortlist_id: string;
  note: string;
  created_at: string;
  institution_type: "school" | "college";
  school_id?: string;
  school_name?: string;
  college_id?: string;
  college_name?: string;
  categories?: ("ENGINEERING" | "MANAGEMENT")[];
  logo_url?: string;
  slug: string;
  verification_status: VerificationStatus;
  city_name: string;
  state_name: string;
  country_slug: string;
  state_slug: string;
  city_slug: string;
  location_slug: string | null;
  school_types_detail?: SchoolTypeListItem[];
};

export type AdminDashboardData = {
  schools: {
    total: number;
    listed: number;
    pending_verification: number;
    verified: number;
    added_this_month: number;
  };
  users: {
    total: number;
    parents: number;
    school_admins: number;
    staff_admins: number;
    super_admins: number;
    new_this_month: number;
  };
  enquiries: {
    total: number;
    this_month: number;
    by_status: Record<string, number>;
  };
  reviews: { total: number; by_status: Record<string, number> };
  counselling: { total: number; new: number };
  coverage: { cities_covered: number };
  institutions: {
    total: number;
    school_records: number;
    college_records: number;
    cross_model_duplicates: number;
    boarding_schools: number;
    engineering_colleges: number;
    management_colleges: number;
    multi_category: number;
    unclassified: number;
    college_details: number;
    active: number;
    verified: number;
    pending: number;
    unverified: number;
  };
  school_types: { type_name: string; total: number }[];
  data_quality: {
    missing_logo: number;
    missing_cover: number;
    missing_about: number;
    missing_contact: number;
    missing_locality: number;
    missing_board: number;
    missing_published_fees: number;
    unverified: number;
  };
  recent_schools: {
    school_id: string;
    school_name: string;
    school_code: string;
    city_name: string;
    verification_status: VerificationStatus;
    updated_at: string;
  }[];
  pending_schools: PendingSchool[];
  recent_enquiries: DashboardEnquiry[];
};

export type CollegeDashboardData = {
  college: {
    college_id: string;
    college_name: string;
    verification_status: VerificationStatus;
    city_name: string;
    state_name: string;
    address: string;
    locality: string;
    pincode: string;
    phone: string;
    email: string;
    website: string;
    about: string;
    established_year: number | null;
    logo_url: string;
    cover_image_url: string;
  };
  stats: {
    enquiries_total: number;
    enquiries_new: number;
    enquiries_this_month: number;
    reviews_published: number;
    reviews_pending: number;
  };
  subscription: SubscriptionSummary;
  recent_enquiries: DashboardEnquiry[];
};

export type CollegeProfileChangeInput = {
  college_name?: string;
  address?: string;
  locality?: string;
  pincode?: string;
  phone?: string;
  email?: string;
  website?: string;
  about?: string;
  established_year?: number | null;
  logo_url?: string;
  cover_image_url?: string;
};

export type StaffAdminDashboardData = {
  queues: {
    reviews_pending: number;
    schools_pending: number;
    enquiries_new: number;
    enquiries_unassigned: number;
    counselling_new: number;
  };
  workload: {
    enquiries_this_month: number;
    reviews_this_month: number;
    counselling_this_month: number;
  };
  recent_reviews: {
    review_id: string;
    school_name: string;
    rating: number;
    status: ReviewStatus;
    author_name: string;
    title: string;
    created_at: string;
  }[];
  recent_enquiries: DashboardEnquiry[];
  pending_schools: PendingSchool[];
};

export const dashboards = {
  school: (months?: 3 | 6 | 12) =>
    authRequest<SchoolDashboardData>(
      `/dashboards/school/${months ? `?months=${months}` : ""}`,
    ),
  publicSummary: () =>
    request<{
      schools_listed: number;
      cities_covered: number;
      published_reviews: number;
      last_updated: string | null;
    }>(
      "/public/statistics/",
    ),
  updateEnquiryStatus: (enquiryId: string, status: EnquiryStatus) =>
    authRequest<DashboardEnquiry>(`/dashboards/school/enquiries/${enquiryId}/status/`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),
  updateApplicationStatus: (
    enquiryId: string,
    payload: { application_status: ApplicationStatus; remarks?: string; instructions?: string },
  ) =>
    authRequest<DashboardEnquiry>(`/dashboards/school/enquiries/${enquiryId}/status/`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  saveFacility: (payload: {
    facility: string;
    quantity_or_capacity?: number | null;
    description?: string;
    available?: boolean;
  }) =>
    authRequest<SchoolFacilityRecord>("/dashboards/school/facilities/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateFacility: (
    id: string,
    payload: { quantity_or_capacity?: number | null; description?: string; available?: boolean },
  ) =>
    authRequest<SchoolFacilityRecord>(`/dashboards/school/facilities/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  removeFacility: (id: string) =>
    authRequest<void>(`/dashboards/school/facilities/${id}/`, { method: "DELETE" }),
  saveGrade: (payload: { grade?: string; grades?: string[]; seats_available?: number | null }) =>
    authRequest<{
      pending_review: boolean;
      submission_id: string | null;
      submission_ids: string[];
      detail: string;
    }>("/dashboards/school/grades/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateGrade: (id: string, payload: { seats_available?: number | null; is_active?: boolean }) =>
    authRequest<SchoolGradeRecord>(`/dashboards/school/grades/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  removeGrade: (id: string) =>
    authRequest<void>(`/dashboards/school/grades/${id}/`, { method: "DELETE" }),
  savePhoto: (payload: { photo_url: string; caption?: string; alt_text?: string; category: string }) =>
    authRequest<SchoolPhotoRecord>("/dashboards/school/photos/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  uploadPhoto: (file: File, category: string, caption: string) => {
    const body = new FormData();
    body.set("image", file);
    body.set("category", category);
    body.set("caption", caption);
    return authRequest<SchoolPhotoRecord>("/dashboards/school/photos/", { method: "POST", body });
  },
  removePhoto: (id: string) =>
    authRequest<void>(`/dashboards/school/photos/${id}/`, { method: "DELETE" }),
  saveAdmissionResource: (payload: {
    resource_type: "BROCHURE" | "REQUIRED_DOCUMENT";
    title: string;
    description?: string;
    document_url?: string;
    file?: File | null;
  }) => {
    const body = new FormData();
    body.set("resource_type", payload.resource_type);
    body.set("title", payload.title);
    body.set("description", payload.description ?? "");
    if (payload.document_url) body.set("document_url", payload.document_url);
    if (payload.file) body.set("file", payload.file);
    return authRequest<SchoolAdmissionResourceRecord>("/dashboards/school/admission-resources/", {
      method: "POST",
      body,
    });
  },
  removeAdmissionResource: (id: string) =>
    authRequest<void>(`/dashboards/school/admission-resources/${id}/`, { method: "DELETE" }),
  saveFeeItem: (payload: {
    fee_structure?: string;
    item_name: string;
    item_category: string;
    payment_frequency: string;
    amount: string;
    grade?: string;
    stream?: string;
    is_refundable?: boolean;
    description?: string;
  }) =>
    authRequest<{ fee_item_id: string }>("/dashboards/school/fees/items/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateFeeItem: (id: string, payload: { amount?: string; item_name?: string; is_refundable?: boolean; stream?: string }) =>
    authRequest<{ fee_item_id: string; amount: string | null }>(`/dashboards/school/fees/items/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  publishFees: (id: string, published: boolean) =>
    authRequest<{ fee_structure_id: string; published: boolean }>(
      `/dashboards/school/fees/${id}/publish/`,
      { method: "POST", body: JSON.stringify({ published }) },
    ),
  parent: () => authRequest<ParentDashboardData>("/dashboards/parent/"),
  trackRecentlyViewedSchool: (schoolId: string) =>
    authRequest<{ recorded: boolean }>("/dashboards/parent/recently-viewed/", {
      method: "POST",
      body: JSON.stringify({ school_id: schoolId }),
    }),
  recentlyViewedSchools: () =>
    authRequest<ParentRecentSchool[]>("/dashboards/parent/recently-viewed/"),
  removeRecentlyViewedSchool: (recentViewId: string) =>
    authRequest<{ removed: boolean }>(
      `/dashboards/parent/recently-viewed/${encodeURIComponent(recentViewId)}/`,
      { method: "DELETE" },
    ),
  clearRecentlyViewedSchools: () =>
    authRequest<{ cleared: boolean }>("/dashboards/parent/recently-viewed/clear/", {
      method: "DELETE",
    }),
  shortlistStatus: (schoolId: string) =>
    authRequest<{ saved: boolean }>(`/dashboards/parent/shortlist/?school_id=${encodeURIComponent(schoolId)}`),
  shortlistItems: () =>
    authRequest<ParentShortlistRecord[]>("/dashboards/parent/shortlist/"),
  saveShortlist: (schoolId: string) =>
    authRequest<{ saved: boolean; shortlist_id?: string }>("/dashboards/parent/shortlist/", {
      method: "POST",
      body: JSON.stringify({ school_id: schoolId }),
      headers: engagementSessionHeaders(),
    }),
  removeShortlist: (schoolId: string) =>
    authRequest<{ saved: boolean }>("/dashboards/parent/shortlist/", {
      method: "DELETE",
      body: JSON.stringify({ school_id: schoolId }),
    }),
  collegeShortlistStatus: (collegeId: string) =>
    authRequest<{ saved: boolean }>(
      `/dashboards/parent/shortlist/?college_id=${encodeURIComponent(collegeId)}`,
    ),
  saveCollegeShortlist: (collegeId: string) =>
    authRequest<{ saved: boolean; shortlist_id?: string }>("/dashboards/parent/shortlist/", {
      method: "POST",
      body: JSON.stringify({ college_id: collegeId }),
    }),
  removeCollegeShortlist: (collegeId: string) =>
    authRequest<{ saved: boolean }>("/dashboards/parent/shortlist/", {
      method: "DELETE",
      body: JSON.stringify({ college_id: collegeId }),
    }),
  admin: () => authRequest<AdminDashboardData>("/dashboards/admin/"),
  college: () => authRequest<CollegeDashboardData>("/dashboards/college/"),
  updateCollegeProfile: (payload: CollegeProfileChangeInput) =>
    authRequest<{ detail: string; change_id?: string; status?: string }>("/dashboards/college/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  staffAdmin: () => authRequest<StaffAdminDashboardData>("/dashboards/staff-admin/"),
};

// ---------- Parent saved searches ----------
export type SavedSearchGeoDetail = { id: string; name: string; slug: string } | null;

export type SavedSearchAlertFrequency = "INSTANT" | "DAILY" | "WEEKLY" | "OFF";

export type SavedSearch = {
  saved_search_id: string;
  name: string;
  country: string | null;
  state: string | null;
  city: string | null;
  location: string | null;
  country_detail: SavedSearchGeoDetail;
  state_detail: SavedSearchGeoDetail;
  city_detail: SavedSearchGeoDetail;
  location_detail: SavedSearchGeoDetail;
  home_category: string;
  school_types: string[];
  boards: string[];
  facilities: string[];
  gender: string;
  min_fee: string | null;
  max_fee: string | null;
  keywords: string;
  alert_frequency: SavedSearchAlertFrequency;
  is_active: boolean;
  last_notified_at: string | null;
  created_at: string;
  updated_at: string;
  label: string;
  match_count: number;
};

export type SavedSearchInput = {
  name?: string;
  country?: string | null;
  state?: string | null;
  city?: string | null;
  location?: string | null;
  home_category?: string;
  school_types?: string[];
  boards?: string[];
  facilities?: string[];
  gender?: string;
  min_fee?: string | null;
  max_fee?: string | null;
  keywords?: string;
  alert_frequency?: SavedSearchAlertFrequency;
  is_active?: boolean;
};

export const savedSearches = {
  list: () => authRequest<SavedSearch[]>("/dashboards/parent/saved-searches/"),
  create: (payload: SavedSearchInput) =>
    authRequest<SavedSearch>("/dashboards/parent/saved-searches/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (id: string, payload: SavedSearchInput) =>
    authRequest<SavedSearch>(`/dashboards/parent/saved-searches/${encodeURIComponent(id)}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  remove: (id: string) =>
    authRequest<{ deleted: boolean }>(
      `/dashboards/parent/saved-searches/${encodeURIComponent(id)}/`,
      { method: "DELETE" },
    ),
};

export type NotificationPreference = {
  email: string;
  saved_search_alerts: boolean;
  admission_opening_alerts: boolean;
  unsubscribed_at: string | null;
};

export const notificationPreferences = {
  get: () => authRequest<NotificationPreference>("/notifications/preferences/"),
  update: (payload: Partial<Pick<NotificationPreference, "saved_search_alerts" | "admission_opening_alerts">>) =>
    authRequest<NotificationPreference>("/notifications/preferences/", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  unsubscribeStatus: (token: string) =>
    request<{ valid: boolean; unsubscribed?: boolean; email?: string }>(
      `/notifications/unsubscribe/${encodeURIComponent(token)}/`,
    ),
  unsubscribe: (token: string) =>
    request<{ valid: boolean; unsubscribed: boolean }>(
      `/notifications/unsubscribe/${encodeURIComponent(token)}/`,
      { method: "POST" },
    ),
};

export const subscriptions = {
  plans: () => authRequest<SubscriptionPlanOffer[]>("/subscriptions/plans/"),
  mine: () =>
    authRequest<{
      subscription: SubscriptionSummary;
      institution_type: "school" | "college";
      institution_name: string;
      payments: SubscriptionPaymentRow[];
    }>(
      "/subscriptions/mine/",
    ),
  order: (planId: string) =>
    authRequest<{
      payment_id: string;
      key_id: string;
      provider_order_id: string;
      amount_paise: number;
      currency: string;
      plan: SubscriptionPlanOffer;
    }>("/subscriptions/orders/", {
      method: "POST",
      body: JSON.stringify({ plan_id: planId }),
    }),
  verify: (payload: {
    razorpay_order_id: string;
    razorpay_payment_id: string;
    razorpay_signature: string;
  }) =>
    authRequest<{ subscription: SubscriptionSummary }>("/subscriptions/verify/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  recordRefund: (paymentId: string, payload: { reference: string; notes?: string }) =>
    authRequest<SubscriptionPaymentRow>(
      `/subscriptions/payments/${encodeURIComponent(paymentId)}/refund/`,
      { method: "POST", body: JSON.stringify(payload) },
    ),
  recordReceipt: (paymentId: string, payload: { receipt_number: string; notes?: string }) =>
    authRequest<SubscriptionPaymentRow>(
      `/subscriptions/payments/${encodeURIComponent(paymentId)}/receipt/`,
      { method: "POST", body: JSON.stringify(payload) },
    ),
};

export type ParentApplication = {
  enquiry_id: string;
  enquiry_code: string;
  application_status: ApplicationStatus;
  application_status_label: string;
  institution_type?: "school" | "college" | "";
  created_at: string;
  updated_at: string;
  message: string;
  grade_name: string;
  program_name?: string;
  academic_year: string;
  student_name: string;
  school: {
    school_id: string;
    school_name: string;
    slug: string;
    logo_url: string;
    address: string;
    phone: string;
    email: string;
    website: string;
    city_name: string;
    state_name: string;
  } | null;
  college: {
    college_id: string;
    college_name: string;
    slug: string;
    categories: ("ENGINEERING" | "MANAGEMENT")[];
    logo_url: string;
    address: string;
    phone: string;
    email: string;
    website: string;
    city_name: string;
    state_name: string;
  } | null;
  student?: {
    name: string;
    date_of_birth: string | null;
    gender: string;
    current_grade: string;
  };
  timeline?: {
    event_id: string;
    status: ApplicationStatus;
    status_label: string;
    remarks: string;
    instructions: string;
    created_at: string;
  }[];
  documents?: {
    document_id: string;
    document_type: string;
    document_type_label: string;
    original_name: string;
    review_status: string;
    created_at: string;
  }[];
  messages?: {
    message_id: string;
    body: string;
    created_at: string;
    author_name: string;
    author_role: string;
  }[];
};

export type ParentProfileData = {
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  phone: string;
  address: string;
  occupation: string;
  has_photo: boolean;
  children: { child_id: string; name: string; date_of_birth: string; gender: string; current_grade: string }[];
};

export const parentApplications = {
  list: () => authRequest<ParentApplication[]>("/admissions/applications/"),
  detail: (id: string) => authRequest<ParentApplication>(`/admissions/applications/${id}/`),
  withdraw: (id: string, remarks: string) =>
    authRequest<ParentApplication>(`/admissions/applications/${id}/withdraw/`, {
      method: "POST",
      body: JSON.stringify({ remarks }),
    }),
  uploadDocument: (id: string, documentType: string, file: File) => {
    const body = new FormData();
    body.set("document_type", documentType);
    body.set("file", file);
    return authRequest<NonNullable<ParentApplication["documents"]>[number]>(
      `/admissions/applications/${id}/documents/`,
      { method: "POST", body },
    );
  },
  sendMessage: (id: string, body: string) =>
    authRequest<NonNullable<ParentApplication["messages"]>[number]>(
      `/admissions/applications/${id}/messages/`,
      { method: "POST", body: JSON.stringify({ body }) },
    ),
  notifications: () =>
    authRequest<{
      unread: number;
      results: ParentDashboardData["notifications"];
    }>("/admissions/notifications/"),
  markRead: (id?: string) =>
    authRequest<{ updated: number }>(
      id ? `/admissions/notifications/${id}/read/` : "/admissions/notifications/read/",
      { method: "POST", body: JSON.stringify({}) },
    ),
  profile: () => authRequest<ParentProfileData>("/admissions/profile/"),
  updateProfile: (payload: FormData | Record<string, string>) =>
    authRequest<ParentProfileData>("/admissions/profile/", {
      method: "PATCH",
      body: payload instanceof FormData ? payload : JSON.stringify(payload),
    }),
};

// ---------------------------------------------------------------------------
// College API utilities – added for AdmissionTeam platform
// ---------------------------------------------------------------------------

/** College endpoint methods are merged into the `colleges` object above. */

// Types for College API
export type CollegeProgram = {
  program_id: string;
  institution: string;
  degree_type: string;
  degree_type_display: string;
  program_name: string;
  specialization: string;
  specializations: string[];
  degree_level: string | null;
  duration_years: number | null;
  seats_available: number | null;
  annual_tuition_fee: string | null;
  total_course_fee: string | null;
};

export type CollegePlacement = {
  id: number;
  college: number;
  year: number;
  highest_ctc: string;
  average_ctc: string;
  median_ctc: string;
  // additional metrics as needed
};

export type CollegeCutoff = {
  id: number;
  program: number;
  exam: string;
  cutoff_rank: number;
  // other fields if needed
};
