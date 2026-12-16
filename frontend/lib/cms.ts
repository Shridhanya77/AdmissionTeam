import { apiRequestUrl } from "@/lib/api";
import type { Metadata } from "next";

export type CmsNavigationItem = {
  id: number;
  parent: number | null;
  label: string;
  url: string;
  external: boolean;
  enabled: boolean;
  sort_order: number;
  item_key?: string | null;
};

export type CmsNavigationMenu = {
  id: number;
  name: string;
  location: "header" | "footer" | "mobile";
  enabled: boolean;
  sort_order: number;
  items: CmsNavigationItem[];
};

export type CmsBanner = {
  id: number;
  number: number;
  internal_name: string;
  heading: string;
  subheading: string;
  description: string;
  desktop_image: string | null;
  mobile_image: string | null;
  background_image: string | null;
  cta_text: string;
  cta_url: string;
  secondary_cta_text: string;
  secondary_cta_url: string;
  alt_text: string;
  display_order: number;
  audience: string;
};

export type CmsContentField = {
  key: string;
  label: string;
  value: string;
  default_value?: string;
  has_override?: boolean;
  max_chars: number;
  group: string;
};

export type CmsSectionStyle = {
  id: number;
  key: string;
  label: string;
  page: string;
  background_color: string;
  heading_color: string;
  text_color: string;
  button_background: string;
  button_text: string;
  button_hover_background: string;
  button_hover_text: string;
  overlay_color: string;
  is_enabled?: boolean;
};

export type CmsCategorySettings = {
  category: "BOARDING_SCHOOL" | "ENGINEERING_COLLEGE" | "MANAGEMENT_COLLEGE";
  display_name: string;
  title: string;
  description: string;
  heading: string;
  subtitle: string;
  banner: string;
  logo: string;
  contact_number: string;
  whatsapp_number: string;
  enquiry_email: string;
  cta_text: string;
  cta_url: string;
  is_active: boolean;
};

export type CmsSocialLink = {
  id: number;
  platform: string;
  url: string;
  icon: string;
  display_order: number;
  open_in_new_tab: boolean;
};

export type CmsConfig = {
  settings: Record<string, unknown>;
  branding: Record<string, unknown>;
  footer: Record<string, unknown>;
  menus: CmsNavigationMenu[];
  announcements: Array<Record<string, unknown>>;
  forms: CmsFormConfiguration[];
  banners?: CmsBanner[];
  content?: CmsContentField[];
  categories?: CmsCategorySettings[];
  seo?: CmsSeoSettings[];
  social_links?: CmsSocialLink[];
  section_styles?: CmsSectionStyle[];
};

export type CmsFormFieldConfiguration = {
  key: string;
  label: string;
  placeholder: string;
  help_text: string;
  options: string[];
  visible: boolean;
  sort_order: number;
};

export type CmsFormConfiguration = {
  key: string;
  name: string;
  heading: string;
  description: string;
  submit_label: string;
  success_message: string;
  error_message: string;
  fields: CmsFormFieldConfiguration[];
};

export function getCmsForm(config: CmsConfig | null, key: string): CmsFormConfiguration | null {
  return config?.forms?.find((form) => form.key === key) ?? null;
}

export function getCmsField(
  form: CmsFormConfiguration | null,
  key: string,
  fallback: Pick<CmsFormFieldConfiguration, "label" | "placeholder" | "help_text" | "options">,
): Pick<CmsFormFieldConfiguration, "label" | "placeholder" | "help_text" | "options"> {
  const field = form?.fields.find((item) => item.key === key);
  return {
    label: field?.label || fallback.label,
    placeholder: field?.placeholder || fallback.placeholder,
    help_text: field?.help_text || fallback.help_text,
    options: field?.options?.length ? field.options : fallback.options,
  };
}

export type CmsSeoSettings = {
  id?: number;
  key: string;
  sitemap_include?: boolean;
  listing_type?: "" | "BOARDING_SCHOOL" | "ENGINEERING_COLLEGE" | "MANAGEMENT_COLLEGE";
  listing_ordering?: "" | "-review_count" | "-average_rating" | "-is_featured" | "annual_fee" | "-annual_fee";
  institution_category?: "" | "SCHOOL" | "COLLEGE";
  board?: string | null;
  country?: string | null;
  state?: string | null;
  city?: string | null;
  location?: string | null;
  location_name?: string;
  gender?: "" | "COED" | "BOYS" | "GIRLS";
  affiliation?: string;
  course?: string;
  specialization?: string;
  institution_name?: string;
  min_fee?: string | number | null;
  max_fee?: string | number | null;
  academic_year_code?: string | null;
  title?: string;
  heading?: string;
  intro?: string;
  read_more?: string;
  faqs?: { question: string; answer: string }[];
  is_active?: boolean;
  description?: string;
  keywords?: string[];
  canonical_url?: string;
  og_title?: string;
  og_description?: string;
  og_image?: string;
  twitter_card?: string;
  robots?: string;
  updated_at?: string;
};

export async function getPublicCmsConfig(revalidateSeconds?: number): Promise<CmsConfig> {
  const fetchOptions = revalidateSeconds
    ? { next: { revalidate: revalidateSeconds } }
    : { cache: "no-store" as const };
  const response = await fetch(apiRequestUrl("/cms/config/"), fetchOptions);
  if (!response.ok) throw new Error("Website configuration could not be loaded.");
  return response.json();
}

export async function getPublicRedirect(
  path: string,
  revalidateSeconds = 60,
): Promise<{ target: string; permanent: boolean } | null> {
  const url = apiRequestUrl(`/cms/public-redirects/?path=${encodeURIComponent(path)}`);
  const fetchOptions = revalidateSeconds === 0
    ? { cache: "no-store" as const }
    : { next: { revalidate: revalidateSeconds } };
  const response = await fetch(url, fetchOptions);
  if (response.status === 404) return null;
  if (!response.ok) return null;
  const data = await response.json() as { target?: string; permanent?: boolean };
  return data.target ? { target: data.target, permanent: data.permanent === true } : null;
}

export async function getPublicCmsSeo(path: string, revalidateSeconds = 60): Promise<CmsSeoSettings | null> {
  const url = apiRequestUrl(`/cms/public-seo/?path=${encodeURIComponent(path)}`);
  const fetchOptions = revalidateSeconds === 0
    ? { cache: "no-store" as const }
    : { next: { revalidate: revalidateSeconds } };
  const response = await fetch(url, fetchOptions);
  if (!response.ok) {
    throw new Error(`CMS SEO request failed with status ${response.status}.`);
  }
  const data: unknown = await response.json();
  return data && typeof data === "object" && Object.keys(data).length
    ? data as CmsSeoSettings
    : null;
}

export async function cmsMetadata(
  path: string,
  fallback: Metadata,
  revalidateSeconds = 60,
): Promise<Metadata> {
  try {
    const seo = await getPublicCmsSeo(path, revalidateSeconds);
    if (!seo) return fallback;
    const metadata: Metadata = { ...fallback };
    if (seo.title) metadata.title = { absolute: seo.title };
    if (seo.description) metadata.description = seo.description;
    if (seo.keywords?.length) metadata.keywords = seo.keywords;
    if (seo.canonical_url) {
      metadata.alternates = { ...metadata.alternates, canonical: seo.canonical_url };
    }
    if (seo.robots) {
      const directives = seo.robots.toLowerCase();
      const fallbackRobots = fallback.robots;
      const fallbackIndexDisabled =
        typeof fallbackRobots === "object" &&
        fallbackRobots !== null &&
        "index" in fallbackRobots &&
        fallbackRobots.index === false;
      metadata.robots = {
        index: fallbackIndexDisabled ? false : !directives.includes("noindex"),
        follow: !directives.includes("nofollow"),
      };
    }
    if (seo.og_title || seo.og_description || seo.og_image) {
      metadata.openGraph = {
        ...metadata.openGraph,
        ...(seo.og_title ? { title: seo.og_title } : {}),
        ...(seo.og_description ? { description: seo.og_description } : {}),
        ...(seo.og_image ? { images: [{ url: seo.og_image }] } : {}),
      };
    }
    if (seo.twitter_card || seo.og_title || seo.og_description || seo.og_image) {
      metadata.twitter = {
        ...metadata.twitter,
        ...(seo.twitter_card ? { card: seo.twitter_card as "summary" | "summary_large_image" } : {}),
        ...(seo.og_title ? { title: seo.og_title } : {}),
        ...(seo.og_description ? { description: seo.og_description } : {}),
        ...(seo.og_image ? { images: [seo.og_image] } : {}),
      };
    }
    return metadata;
  } catch (error) {
    console.error(`CMS SEO could not be loaded for ${path}.`, error);
    return fallback;
  }
}
