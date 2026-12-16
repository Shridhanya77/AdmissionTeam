"use client";

import Image from "next/image";
import { useEffect, useMemo, useState } from "react";
import { Check, Eye, ImagePlus, Loader2, Palette, Save, Settings2 } from "lucide-react";
import {
  DashboardPanel,
  DashboardShell,
} from "@/components/dashboard/DashboardShell";
import { refreshPublicCmsConfig } from "@/components/CmsConfigProvider";
import { apiErrorMessage, authRequest } from "@/lib/api";
import type { CmsBanner, CmsCategorySettings, CmsContentField, CmsSeoSettings, CmsSectionStyle } from "@/lib/cms";

type CmsList<T> = T[] | { results?: T[] };
type CmsBranding = Record<string, unknown>;
type CmsAdminField = CmsContentField & { id: number; status: string };
type CmsAdminCategory = CmsCategorySettings & {
  id: number;
  display_order: number;
  banner: string;
  logo: string;
  seo_title: string;
  meta_description: string;
  canonical_url: string;
};
type CmsAdminBanner = CmsBanner & {
  status: string;
  is_active: boolean;
  starts_at: string | null;
  ends_at: string | null;
};
type CmsAdminSeo = CmsSeoSettings & {
  id: number;
  key: string;
};
type EditorTab = "branding" | "homepage" | "listings" | "locations";

const BRAND_TEXT_FIELDS = [
  "brand_name",
  "brand_tagline",
  "brand_description",
  "logo_alt",
  "primary_color",
  "secondary_color",
  "accent_color",
  "background_color",
  "text_color",
  "button_radius",
  "font_family",
] as const;

const BRAND_IMAGES = [
  ["header_logo", "Header logo"],
  ["footer_logo", "Footer logo"],
  ["logo", "Primary logo"],
  ["mobile_logo", "Mobile logo"],
  ["dark_logo", "Dark logo"],
  ["light_logo", "Light logo"],
  ["favicon", "Favicon"],
  ["apple_touch_icon", "Apple touch icon"],
  ["sharing_image", "Sharing image"],
  ["og_image", "Social preview image"],
  ["placeholder_image", "Placeholder image"],
  ["hero_image", "Homepage hero image"],
] as const;
const DEFAULT_SITE_LOGO = "/branding/admissionteam-logo.png";

const CONTENT_GROUPS: Record<string, string> = {
  homepage: "Home page",
  category: "Listing pages",
  locations: "City and state pages",
  details: "Institution detail pages",
  about: "About page",
  contact: "Contact page",
  counselling: "Counselling",
  footer: "Footer",
};

function rows<T>(value: CmsList<T>): T[] {
  return Array.isArray(value) ? value : value.results ?? [];
}

function display(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function formDataFrom(record: Record<string, unknown>, omit: string[] = []) {
  const form = new FormData();
  for (const [key, value] of Object.entries(record)) {
    if (omit.includes(key) || value == null || typeof value === "object") continue;
    form.append(key, String(value));
  }
  return form;
}

function EditorField({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="ws-field">
      <span>{label}</span>
      {children}
    </label>
  );
}

function LimitedCopy({
  label,
  value,
  max,
  original,
  onChange,
  onRestore,
}: {
  label: string;
  value: string;
  max: number;
  original?: string;
  onChange: (value: string) => void;
  onRestore?: () => void;
}) {
  const [blocked, setBlocked] = useState(false);
  const atLimit = blocked || value.length >= max;

  function commit(next: string) {
    if (next.length > max) {
      setBlocked(true);
      return;
    }
    setBlocked(false);
    onChange(next);
  }

  return (
    <EditorField label={label}>
      <textarea
        className="ws-input"
        rows={2}
        value={value}
        aria-describedby={`${label}-limit`}
        onBeforeInput={(event) => {
          const target = event.currentTarget;
          const start = target.selectionStart ?? value.length;
          const end = target.selectionEnd ?? value.length;
          const addition = (event.nativeEvent as InputEvent).data ?? "";
          if (value.length - (end - start) + addition.length > max) {
            event.preventDefault();
            setBlocked(true);
          }
        }}
        onChange={(event) => commit(event.target.value)}
      />
      {original ? <small>Original default: {original}</small> : null}
      <span id={`${label}-limit`} className={atLimit ? "ws-limit is-full" : "ws-limit"}>
        <span>{value.length} / {max}</span>
        {atLimit ? <span>Character limit reached. Maximum allowed: {max} characters.</span> : null}
      </span>
      {onRestore ? (
        <button className="dash-action" type="button" onClick={onRestore}>Clear override / Restore default</button>
      ) : null}
    </EditorField>
  );
}

export default function WebsiteSettingsPage() {
  const [tab, setTab] = useState<EditorTab>("branding");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [branding, setBranding] = useState<CmsBranding | null>(null);
  const [brandingDraft, setBrandingDraft] = useState<CmsBranding | null>(null);
  const [brandingFiles, setBrandingFiles] = useState<Record<string, File>>({});
  const [brandingLogoPreview, setBrandingLogoPreview] = useState("");
  const [contentFields, setContentFields] = useState<CmsAdminField[]>([]);
  const [contentDraft, setContentDraft] = useState<CmsAdminField[]>([]);
  const [categories, setCategories] = useState<CmsAdminCategory[]>([]);
  const [categoryDraft, setCategoryDraft] = useState<CmsAdminCategory[]>([]);
  const [categoryId, setCategoryId] = useState<number | null>(null);
  const [seoSettings, setSeoSettings] = useState<CmsAdminSeo[]>([]);
  const [seoDraft, setSeoDraft] = useState<CmsAdminSeo | null>(null);
  const [seoId, setSeoId] = useState<number | null>(null);
  const [categoryBannerFile, setCategoryBannerFile] = useState<File | null>(null);
  const [categoryLogoFile, setCategoryLogoFile] = useState<File | null>(null);
  const [categoryBannerPreview, setCategoryBannerPreview] = useState("");
  const [banners, setBanners] = useState<CmsAdminBanner[]>([]);
  const [bannerDraft, setBannerDraft] = useState<CmsAdminBanner | null>(null);
  const [bannerFile, setBannerFile] = useState<File | null>(null);
  const [bannerMobileFile, setBannerMobileFile] = useState<File | null>(null);
  const [bannerBackgroundFile, setBannerBackgroundFile] = useState<File | null>(null);
  const [bannerImagePreview, setBannerImagePreview] = useState("");
  const [newBanner, setNewBanner] = useState(false);
  const [preview, setPreview] = useState(false);
  const [sectionStyles, setSectionStyles] = useState<CmsSectionStyle[]>([]);
  const [heroStyle, setHeroStyle] = useState<CmsSectionStyle | null>(null);
  const [restorePrompt, setRestorePrompt] = useState<null | {
    scope: "group" | "page" | "website";
    group?: string;
    page?: string;
    label: string;
    confirm: string;
  }>(null);
  const [confirmText, setConfirmText] = useState("");

  async function loadSettings() {
    setLoading(true);
    setError("");
    try {
      const [brand, content, categoryRows, bannerRows, styleRows, seoRows] = await Promise.all([
        authRequest<CmsBranding>("/cms/branding/1/"),
        authRequest<CmsList<CmsAdminField>>("/cms/content-fields/"),
        authRequest<CmsList<CmsAdminCategory>>("/cms/categories/"),
        authRequest<CmsList<CmsAdminBanner>>("/cms/banners/"),
        authRequest<CmsList<CmsSectionStyle>>("/cms/section-styles/"),
        authRequest<CmsList<CmsAdminSeo>>("/cms/seo/"),
      ]);
      const nextCategories = rows(categoryRows);
      const nextBanners = rows(bannerRows);
      const nextSeoSettings = rows(seoRows).filter((item) => Boolean(item.listing_type));
      setBranding(brand);
      setBrandingDraft(brand);
      setBrandingFiles({});
      setContentFields(rows(content));
      setContentDraft(rows(content));
      setCategories(nextCategories);
      setCategoryDraft(nextCategories);
      setCategoryId((current) => current && nextCategories.some((item) => item.id === current)
        ? current
        : nextCategories[0]?.id ?? null);
      setSeoSettings(nextSeoSettings);
      setSeoId(nextSeoSettings[0]?.id ?? null);
      setSeoDraft(nextSeoSettings[0] ?? null);
      setCategoryBannerFile(null);
      setCategoryLogoFile(null);
      setBanners(nextBanners);
      setBannerDraft(nextBanners[0] ?? null);
      setBannerFile(null);
      setBannerMobileFile(null);
      setBannerBackgroundFile(null);
      setNewBanner(false);
      const styles = rows(styleRows);
      setSectionStyles(styles);
      setHeroStyle(styles.find((item) => item.key === "homepage-hero") ?? null);
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadSettings();
  }, []);

  useEffect(() => {
    const file = brandingFiles.header_logo || brandingFiles.logo;
    if (!file) {
      setBrandingLogoPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setBrandingLogoPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [brandingFiles.header_logo, brandingFiles.logo]);

  useEffect(() => {
    if (!categoryBannerFile) {
      setCategoryBannerPreview("");
      return;
    }
    const url = URL.createObjectURL(categoryBannerFile);
    setCategoryBannerPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [categoryBannerFile]);

  useEffect(() => {
    if (!bannerFile) {
      setBannerImagePreview("");
      return;
    }
    const url = URL.createObjectURL(bannerFile);
    setBannerImagePreview(url);
    return () => URL.revokeObjectURL(url);
  }, [bannerFile]);

  const groupedFields = useMemo(() => {
    const groups = new Map<string, CmsAdminField[]>();
    for (const field of contentDraft) {
      const group = groups.get(field.group) ?? [];
      group.push(field);
      groups.set(field.group, group);
    }
    return [...groups.entries()];
  }, [contentDraft]);

  const selectedCategory = categoryDraft.find((item) => item.id === categoryId) ?? null;
  const selectedSeo = seoSettings.find((item) => item.id === seoId) ?? null;
  const selectedBanner = bannerDraft;
  const logoUrl = brandingLogoPreview || display(brandingDraft?.header_logo) || display(brandingDraft?.logo) || DEFAULT_SITE_LOGO;
  const categoryDirty = selectedCategory
    ? JSON.stringify(selectedCategory) !== JSON.stringify(categories.find((item) => item.id === selectedCategory.id)) ||
      Boolean(categoryBannerFile || categoryLogoFile)
    : false;
  const seoDirty = Boolean(seoDraft && selectedSeo && JSON.stringify(seoDraft) !== JSON.stringify(selectedSeo));
  const brandingDirty = Boolean(brandingFiles && Object.keys(brandingFiles).length) ||
    BRAND_TEXT_FIELDS.some((key) => display(branding?.[key]) !== display(brandingDraft?.[key]));
  const hasContentChanges = (group: string) => contentDraft.some((field) =>
    field.group === group &&
    field.value !== contentFields.find((original) => original.id === field.id)?.value,
  );
  const bannerDirty = Boolean(selectedBanner && (
    newBanner ||
    Boolean(bannerFile || bannerMobileFile || bannerBackgroundFile) ||
    JSON.stringify(selectedBanner) !== JSON.stringify(banners.find((item) => item.id === selectedBanner.id))
  ));

  function setBrandValue(key: string, value: string) {
    setBrandingDraft((current) => current ? { ...current, [key]: value } : current);
  }

  function setSeoValue<Key extends keyof CmsAdminSeo>(key: Key, value: CmsAdminSeo[Key]) {
    setSeoDraft((current) => current ? { ...current, [key]: value } : current);
  }

  async function publishBranding() {
    if (!brandingDraft || !brandingDirty) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const body = formDataFrom(brandingDraft, [
        "id", "singleton_id", "typography", "login_branding",
        "registration_branding", "dashboard_branding", "email_branding",
        "header_logo", "footer_logo", "logo", "mobile_logo", "dark_logo",
        "light_logo", "favicon", "apple_touch_icon", "sharing_image",
        "og_image", "placeholder_image", "hero_image", "hero_video",
        "theme_defaults", "overridden_fields",
      ]);
      Object.entries(brandingFiles).forEach(([key, file]) => body.set(key, file));
      const saved = await authRequest<CmsBranding>("/cms/branding/1/", {
        method: "PATCH",
        body,
      });
      setBranding(saved);
      setBrandingDraft(saved);
      setBrandingFiles({});
      refreshPublicCmsConfig();
      setNotice("Brand settings published.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function publishContentGroup(group: string) {
    const changed = contentDraft.filter((field) =>
      field.group === group &&
      field.value !== contentFields.find((original) => original.id === field.id)?.value,
    );
    if (!changed.length) return;
    setSaving(true);
    setError("");
    setNotice("");
    const failures: string[] = [];
    const savedFields: CmsAdminField[] = [];
    for (const field of changed) {
      try {
        const saved = await authRequest<CmsAdminField>(`/cms/content-fields/${field.id}/`, {
          method: "PATCH",
          body: JSON.stringify({ value: field.value, status: "published" }),
        });
        savedFields.push(saved);
      } catch (reason) {
        failures.push(`${field.label}: ${apiErrorMessage(reason)}`);
      }
    }
    setSaving(false);
    if (failures.length) {
      setError(`Some changes could not be published: ${failures.join(" ")}`);
      await loadSettings();
      return;
    }
    setContentFields((current) => current.map((field) =>
      savedFields.find((saved) => saved.id === field.id) ?? field,
    ));
    setContentDraft((current) => current.map((field) =>
      savedFields.find((saved) => saved.id === field.id) ?? field,
    ));
    refreshPublicCmsConfig();
    setNotice(`${CONTENT_GROUPS[group] || group} content published.`);
  }

  async function restoreField(field: CmsAdminField) {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await authRequest<CmsAdminField>(`/cms/content-fields/${field.id}/restore/`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setContentFields((current) => current.map((item) => item.id === saved.id ? saved : item));
      setContentDraft((current) => current.map((item) => item.id === saved.id ? saved : item));
      refreshPublicCmsConfig();
      setNotice(`${saved.label} restored to the original text.`);
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function confirmRestore() {
    if (!restorePrompt) return;
    if (confirmText !== restorePrompt.confirm) {
      setError(`Type ${restorePrompt.confirm} to restore this content.`);
      return;
    }
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await authRequest("/cms/content-fields/restore-defaults/", {
        method: "POST",
        body: JSON.stringify({
          scope: restorePrompt.scope,
          group: restorePrompt.group,
          page: restorePrompt.page,
          confirm: confirmText,
        }),
      });
      setRestorePrompt(null);
      setConfirmText("");
      await loadSettings();
      refreshPublicCmsConfig();
      setNotice(`${restorePrompt.label} restored to the original AdmissionTeam content.`);
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function restoreBrandKey(key: string) {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await authRequest<CmsBranding>("/cms/branding/1/restore/", {
        method: "POST",
        body: JSON.stringify({ keys: [key] }),
      });
      setBranding(saved);
      setBrandingDraft(saved);
      refreshPublicCmsConfig();
      setNotice("Original brand setting restored.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function restoreBrandImage(key: string) {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await authRequest<CmsBranding>("/cms/branding/1/restore/", {
        method: "POST",
        body: JSON.stringify({ images: [key] }),
      });
      setBranding(saved);
      setBrandingDraft(saved);
      setBrandingFiles((files) => {
        const next = { ...files };
        delete next[key];
        return next;
      });
      refreshPublicCmsConfig();
      setNotice("Original image setting restored.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function publishHeroStyle() {
    if (!heroStyle) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await authRequest<CmsSectionStyle>(`/cms/section-styles/${heroStyle.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          background_color: heroStyle.background_color,
          heading_color: heroStyle.heading_color,
          text_color: heroStyle.text_color,
          button_background: heroStyle.button_background,
          button_text: heroStyle.button_text,
          button_hover_background: heroStyle.button_hover_background,
          button_hover_text: heroStyle.button_hover_text,
          overlay_color: heroStyle.overlay_color,
        }),
      });
      setHeroStyle(saved);
      setSectionStyles((current) => current.map((item) => item.id === saved.id ? saved : item));
      refreshPublicCmsConfig();
      setNotice("Homepage hero colours published. Blank colours use the original design.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function restoreHeroStyle() {
    if (!heroStyle) return;
    setSaving(true);
    setError("");
    try {
      const saved = await authRequest<CmsSectionStyle>(`/cms/section-styles/${heroStyle.id}/restore/`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setHeroStyle(saved);
      setSectionStyles((current) => current.map((item) => item.id === saved.id ? saved : item));
      refreshPublicCmsConfig();
      setNotice("Homepage hero colours restored.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function publishCategory() {
    if (!selectedCategory || !categoryDirty) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const body = formDataFrom(selectedCategory, [
        "id", "banner", "logo",
      ]);
      if (categoryBannerFile) body.set("banner", categoryBannerFile);
      if (categoryLogoFile) body.set("logo", categoryLogoFile);
      const saved = await authRequest<CmsAdminCategory>(`/cms/categories/${selectedCategory.id}/`, {
        method: "PATCH",
        body,
      });
      setCategories((current) => current.map((item) => item.id === saved.id ? saved : item));
      setCategoryDraft((current) => current.map((item) => item.id === saved.id ? saved : item));
      setCategoryBannerFile(null);
      setCategoryLogoFile(null);
      refreshPublicCmsConfig();
      setNotice(`${saved.display_name} listing settings published.`);
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function publishListingSeo() {
    if (!seoDraft || !seoDirty) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await authRequest<CmsAdminSeo>(`/cms/seo/${seoDraft.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          title: seoDraft.title || "",
          description: seoDraft.description || "",
          keywords: seoDraft.keywords || [],
          canonical_url: seoDraft.canonical_url || "",
          robots: seoDraft.robots || "index,follow",
          heading: seoDraft.heading || "",
          intro: seoDraft.intro || "",
          read_more: seoDraft.read_more || "",
          is_active: seoDraft.is_active !== false,
          sitemap_include: seoDraft.sitemap_include !== false,
        }),
      });
      setSeoSettings((current) => current.map((item) => item.id === saved.id ? saved : item));
      setSeoDraft(saved);
      refreshPublicCmsConfig();
      setNotice(`SEO content for ${saved.key} published.`);
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function publishBanner() {
    if (!selectedBanner || !bannerDirty) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const body = formDataFrom(selectedBanner, [
        "id", "desktop_image", "mobile_image", "background_image",
      ]);
      if (bannerFile) body.set("desktop_image", bannerFile);
      if (bannerMobileFile) body.set("mobile_image", bannerMobileFile);
      if (bannerBackgroundFile) body.set("background_image", bannerBackgroundFile);
      const url = newBanner ? "/cms/banners/" : `/cms/banners/${selectedBanner.id}/`;
      const saved = await authRequest<CmsAdminBanner>(url, {
        method: newBanner ? "POST" : "PATCH",
        body,
      });
      setBanners((current) => newBanner
        ? [...current, saved].sort((a, b) => a.display_order - b.display_order)
        : current.map((item) => item.id === saved.id ? saved : item));
      setBannerDraft(saved);
      setBannerFile(null);
      setBannerMobileFile(null);
      setBannerBackgroundFile(null);
      setNewBanner(false);
      refreshPublicCmsConfig();
      setNotice("Homepage banner published.");
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  function startNewBanner() {
    const number = Math.max(0, ...banners.map((banner) => banner.number)) + 1;
    setBannerDraft({
      id: 0,
      number,
      internal_name: `Homepage banner ${number}`,
      heading: "",
      subheading: "",
      description: "",
      desktop_image: null,
      mobile_image: null,
      background_image: null,
      cta_text: "",
      cta_url: "",
      secondary_cta_text: "",
      secondary_cta_url: "",
      alt_text: "",
      display_order: banners.length,
      audience: "all",
      status: "published",
      is_active: true,
      starts_at: null,
      ends_at: null,
    });
    setNewBanner(true);
    setBannerFile(null);
    setBannerMobileFile(null);
    setBannerBackgroundFile(null);
  }

  return (
    <DashboardShell
      roles={["SUPER_ADMIN"]}
      eyebrow="WEBSITE SETTINGS"
      title="Website content"
      subtitle="Manage brand assets and editable copy for homepage, listing, city/state, and shared institution-detail templates. Changes remain here until you publish."
      breadcrumbs={[
        { label: "Platform admin", href: "/dashboard/admin/" },
        { label: "Website settings" },
      ]}
    >
      {error && <p className="dash-state dash-state--error" role="alert">{error}</p>}
      {notice && <p className="ws-notice" role="status"><Check size={16} aria-hidden />{notice}</p>}
      {loading ? (
        <p className="dash-state" role="status"><Loader2 size={18} className="spin" aria-hidden />Loading website settings…</p>
      ) : (
        <>
          {restorePrompt && (
            <DashboardPanel title={`Restore ${restorePrompt.label}`} subtitle="This removes administrator overrides for the selected area. Institution records, accounts, enquiries, reviews, and uploaded files are kept.">
              <p>Type <strong>{restorePrompt.confirm}</strong> to continue.</p>
              <input className="ws-input" value={confirmText} onChange={(event) => setConfirmText(event.target.value)} aria-label="Restoration confirmation" />
              <div className="ws-actions">
                <button className="dash-action" type="button" onClick={() => { setRestorePrompt(null); setConfirmText(""); }}>Cancel</button>
                <button className="dash-action dash-action--approve" type="button" disabled={saving} onClick={() => void confirmRestore()}>Restore original content</button>
              </div>
            </DashboardPanel>
          )}
          <div className="ws-actions">
            <button className="dash-action" type="button" onClick={() => { setConfirmText(""); setRestorePrompt({ scope: "website", label: "the entire website", confirm: "RESTORE WEBSITE" }); }}>
              Restore entire website to original defaults
            </button>
          </div>

          <div className="ws-tabs" role="tablist" aria-label="Website content sections">
            <button type="button" className={tab === "branding" ? "is-active" : ""} onClick={() => setTab("branding")} role="tab" aria-selected={tab === "branding"}>
              <Palette size={16} aria-hidden />Branding
            </button>
            <button type="button" className={tab === "homepage" ? "is-active" : ""} onClick={() => setTab("homepage")} role="tab" aria-selected={tab === "homepage"}>
              <ImagePlus size={16} aria-hidden />Home page
            </button>
            <button type="button" className={tab === "listings" ? "is-active" : ""} onClick={() => setTab("listings")} role="tab" aria-selected={tab === "listings"}>
              <Settings2 size={16} aria-hidden />Listing pages
            </button>
            <button type="button" className={tab === "locations" ? "is-active" : ""} onClick={() => setTab("locations")} role="tab" aria-selected={tab === "locations"}>
              Page copy
            </button>
          </div>

          {tab === "branding" && brandingDraft && (
            <div className="ws-layout">
              <DashboardPanel title="Brand and theme" subtitle="Current assets are shown below. New changes are only public after publishing.">
                <div className="ws-grid">
                  <EditorField label="Brand name">
                    <input className="ws-input" value={display(brandingDraft.brand_name)} onChange={(event) => setBrandValue("brand_name", event.target.value)} />
                  </EditorField>
                  <EditorField label="Tagline">
                    <input className="ws-input" value={display(brandingDraft.brand_tagline)} onChange={(event) => setBrandValue("brand_tagline", event.target.value)} />
                  </EditorField>
                  <EditorField label="Logo alt text">
                    <input className="ws-input" value={display(brandingDraft.logo_alt)} onChange={(event) => setBrandValue("logo_alt", event.target.value)} />
                  </EditorField>
                  <EditorField label="Brand description">
                    <textarea className="ws-input" rows={3} value={display(brandingDraft.brand_description)} onChange={(event) => setBrandValue("brand_description", event.target.value)} />
                  </EditorField>
                </div>

                <h3 className="ws-subheading">Logo assets</h3>
                <div className="ws-grid">
                  {BRAND_IMAGES.map(([key, label]) => {
                    const current = display(brandingDraft[key]) || (
                      key === "favicon" ? "/branding/favicon.svg" :
                      key === "hero_image" ? "/branding/hero-campus.jpg" :
                      ["header_logo", "footer_logo", "logo", "mobile_logo", "dark_logo", "light_logo"].includes(key)
                        ? DEFAULT_SITE_LOGO
                        : ""
                    );
                    return (
                      <div className="ws-upload" key={key}>
                        <strong>{label}</strong>
                        {current ? <Image src={current} alt={`Current ${label.toLowerCase()}`} width={180} height={72} unoptimized /> : <span className="ws-empty-image">No {label.toLowerCase()} uploaded</span>}
                        <EditorField label={`Replace ${label.toLowerCase()}`}>
                          <input className="ws-input" type="file" accept="image/*" onChange={(event) => {
                            const file = event.target.files?.[0];
                            if (file) setBrandingFiles((files) => ({ ...files, [key]: file }));
                          }} />
                        </EditorField>
                        {brandingFiles[key] && <small>Selected: {brandingFiles[key].name}</small>}
                        {display(brandingDraft[key]) && (
                          <button className="dash-action" type="button" disabled={saving} onClick={() => void restoreBrandImage(key)}>
                            Clear override / Restore default
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
                <h3 className="ws-subheading">Homepage hero video</h3>
                {display(brandingDraft.hero_video) && (
                  <video className="ws-banner-preview" controls preload="metadata" src={display(brandingDraft.hero_video)}>
                    Your browser does not support video playback.
                  </video>
                )}
                <EditorField label="Replace homepage hero video">
                  <input className="ws-input" type="file" accept="video/mp4,video/webm,video/quicktime" onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) setBrandingFiles((files) => ({ ...files, hero_video: file }));
                  }} />
                </EditorField>
                {brandingFiles.hero_video && <small>Selected: {brandingFiles.hero_video.name}</small>}
                {display(brandingDraft.hero_video) && (
                  <button className="dash-action" type="button" disabled={saving} onClick={() => void restoreBrandImage("hero_video")}>
                    Clear override / Restore default video
                  </button>
                )}

                <h3 className="ws-subheading">Colours and buttons</h3>
                <div className="ws-grid ws-grid--colours">
                  {([
                    ["primary_color", "Primary colour"],
                    ["secondary_color", "Secondary colour"],
                    ["accent_color", "Accent colour"],
                    ["background_color", "Background colour"],
                    ["text_color", "Text colour"],
                  ] as const).map(([key, label]) => (
                    <EditorField label={label} key={key}>
                      <div className="ws-colour-input">
                        <input type="color" value={/^#[0-9A-Fa-f]{6}$/.test(display(brandingDraft[key])) ? display(brandingDraft[key]) : "#173F35"} onChange={(event) => setBrandValue(key, event.target.value)} aria-label={label} />
                        <input className="ws-input" value={display(brandingDraft[key])} onChange={(event) => setBrandValue(key, event.target.value)} />
                      </div>
                      <small>Original default: {display((branding?.theme_defaults as Record<string, string> | undefined)?.[key]) || "the AdmissionTeam colour"}</small>
                      <button className="dash-action" type="button" onClick={() => void restoreBrandKey(key)}>Clear override / Restore default</button>
                    </EditorField>
                  ))}
                  <EditorField label="Button corner radius">
                    <input className="ws-input" value={display(brandingDraft.button_radius)} onChange={(event) => setBrandValue("button_radius", event.target.value)} placeholder="12px" />
                  </EditorField>
                  <EditorField label="Website font">
                    <select className="ws-input" value={display(brandingDraft.font_family) || "manrope"} onChange={(event) => setBrandValue("font_family", event.target.value)}>
                      <option value="manrope">Manrope</option>
                      <option value="playfair">Playfair Display</option>
                      <option value="dm-sans">DM Sans</option>
                    </select>
                  </EditorField>
                </div>
                <div className="ws-actions">
                  <button className="dash-action" type="button" onClick={() => setPreview((current) => !current)}><Eye size={15} aria-hidden />{preview ? "Hide preview" : "Preview changes"}</button>
                  <button className="dash-action dash-action--approve" type="button" disabled={saving || !brandingDirty} onClick={() => void publishBranding()}>{saving ? <Loader2 size={15} className="spin" aria-hidden /> : <Save size={15} aria-hidden />}Publish branding</button>
                </div>
                {preview && (
                  <div className="ws-preview" style={{ backgroundColor: display(brandingDraft.background_color), color: display(brandingDraft.text_color), borderColor: display(brandingDraft.accent_color), borderRadius: display(brandingDraft.button_radius) }}>
                    {logoUrl && <Image src={logoUrl} alt={display(brandingDraft.logo_alt) || "Site logo"} width={150} height={52} unoptimized />}
                    <div><strong>{display(brandingDraft.brand_name)}</strong><p>{display(brandingDraft.brand_tagline)}</p></div>
                    <button type="button" style={{ backgroundColor: display(brandingDraft.primary_color), borderRadius: display(brandingDraft.button_radius) }}>Example button</button>
                    <span style={{ color: display(brandingDraft.secondary_color) }}>Accent preview</span>
                  </div>
                )}
              </DashboardPanel>
            </div>
          )}

          {tab === "homepage" && (
            <div className="ws-layout">
              {groupedFields.filter(([group]) => group === "homepage").map(([group, fields]) => (
                <DashboardPanel key={group} title={CONTENT_GROUPS[group] || group} subtitle="Edit the homepage text. Preview your draft before publishing.">
                  <div className="ws-grid">
                    {fields.map((field) => (
                      <LimitedCopy
                        key={field.id}
                        label={field.label}
                        value={field.value}
                        max={field.max_chars}
                        original={field.default_value}
                        onChange={(value) => setContentDraft((current) => current.map((item) => item.id === field.id ? { ...item, value } : item))}
                        onRestore={field.has_override ? () => void restoreField(field) : undefined}
                      />
                    ))}
                  </div>
                  {fields.length === 0 && <p className="dash-empty">No homepage text fields are configured yet.</p>}
                  <div className="ws-actions">
                    <button className="dash-action" type="button" onClick={() => setPreview((current) => !current)}><Eye size={15} aria-hidden />{preview ? "Hide preview" : "Preview changes"}</button>
                    <button className="dash-action" type="button" onClick={() => { setConfirmText(""); setRestorePrompt({ scope: "group", group: "homepage", label: "the homepage section", confirm: "RESTORE SECTION" }); }}>Restore entire section to original defaults</button>
                    <button className="dash-action" type="button" onClick={() => { setConfirmText(""); setRestorePrompt({ scope: "page", page: "homepage", label: "the homepage", confirm: "RESTORE PAGE" }); }}>Restore entire page to original defaults</button>
                    <button className="dash-action dash-action--approve" type="button" disabled={saving || !hasContentChanges("homepage")} onClick={() => void publishContentGroup("homepage")}>{saving ? <Loader2 size={15} className="spin" aria-hidden /> : <Save size={15} aria-hidden />}Publish text</button>
                  </div>
                  {preview && (
                    <div className="ws-content-preview">
                      {fields.map((field) => <p key={field.id}><strong>{field.label}</strong><br />{field.value || "—"}</p>)}
                    </div>
                  )}
                </DashboardPanel>
              ))}

              {heroStyle && (
                <DashboardPanel title="Homepage hero colours" subtitle={`These colours apply only to the homepage hero. ${sectionStyles.length} section style record${sectionStyles.length === 1 ? "" : "s"} loaded. Leave a colour blank to use the original AdmissionTeam design.`}>
                  <div className="ws-grid ws-grid--colours">
                    {([
                      ["heading_color", "Heading colour"],
                      ["text_color", "Description colour"],
                      ["button_background", "Search button background"],
                      ["button_text", "Search button text"],
                      ["button_hover_background", "Search button hover background"],
                      ["button_hover_text", "Search button hover text"],
                      ["overlay_color", "Overlay colour"],
                      ["background_color", "Section background"],
                    ] as const).map(([key, label]) => (
                      <EditorField label={label} key={key}>
                        <input className="ws-input" value={heroStyle[key]} placeholder="Original design" onChange={(event) => setHeroStyle((current) => current ? { ...current, [key]: event.target.value } : current)} />
                      </EditorField>
                    ))}
                  </div>
                  <div className="ws-actions">
                    <button className="dash-action" type="button" disabled={saving} onClick={() => void restoreHeroStyle()}>Restore entire section colours</button>
                    <button className="dash-action dash-action--approve" type="button" disabled={saving} onClick={() => void publishHeroStyle()}>Publish hero colours</button>
                  </div>
                </DashboardPanel>
              )}

              <DashboardPanel title="Homepage banners" subtitle="Change the banner text, links, and desktop image shown below the homepage hero.">
                <div className="ws-actions ws-banner-select">
                  <EditorField label="Banner">
                    <select className="ws-input" value={newBanner ? "new" : selectedBanner?.id ?? ""} onChange={(event) => {
                      if (event.target.value === "new") {
                        startNewBanner();
                        return;
                      }
                      setBannerDraft(banners.find((item) => item.id === Number(event.target.value)) ?? null);
                      setBannerFile(null);
                      setBannerMobileFile(null);
                      setBannerBackgroundFile(null);
                      setNewBanner(false);
                    }}>
                      {banners.map((banner) => <option value={banner.id} key={banner.id}>{banner.internal_name}</option>)}
                      <option value="new">+ Add a banner</option>
                    </select>
                  </EditorField>
                </div>
                {selectedBanner ? (
                  <>
                    <div className="ws-grid">
                      {([
                        ["internal_name", "Internal name"],
                        ["subheading", "Eyebrow text"],
                        ["heading", "Heading"],
                        ["description", "Description"],
                        ["cta_text", "Button text"],
                        ["cta_url", "Button link"],
                        ["secondary_cta_text", "Secondary button text"],
                        ["secondary_cta_url", "Secondary button link"],
                        ["alt_text", "Image description"],
                      ] as const).map(([key, label]) => (
                        <EditorField label={label} key={key}>
                          <input className="ws-input" value={display(selectedBanner[key])} onChange={(event) => setBannerDraft((current) => current ? { ...current, [key]: event.target.value } : current)} />
                        </EditorField>
                      ))}
                      <EditorField label="Publication status">
                        <select className="ws-input" value={selectedBanner.status} onChange={(event) => setBannerDraft((current) => current ? { ...current, status: event.target.value } : current)}>
                          <option value="draft">Draft</option><option value="published">Published</option><option value="archived">Archived</option>
                        </select>
                      </EditorField>
                      <EditorField label="Display order">
                        <input className="ws-input" type="number" min="0" value={selectedBanner.display_order} onChange={(event) => setBannerDraft((current) => current ? { ...current, display_order: Number(event.target.value) } : current)} />
                      </EditorField>
                      <EditorField label="Show this banner">
                        <input type="checkbox" checked={selectedBanner.is_active} onChange={(event) => setBannerDraft((current) => current ? { ...current, is_active: event.target.checked } : current)} />
                      </EditorField>
                      <EditorField label="Replace desktop image">
                        <input className="ws-input" type="file" accept="image/*" onChange={(event) => setBannerFile(event.target.files?.[0] ?? null)} />
                      </EditorField>
                      <EditorField label="Replace mobile image">
                        <input className="ws-input" type="file" accept="image/*" onChange={(event) => setBannerMobileFile(event.target.files?.[0] ?? null)} />
                      </EditorField>
                      <EditorField label="Replace background image">
                        <input className="ws-input" type="file" accept="image/*" onChange={(event) => setBannerBackgroundFile(event.target.files?.[0] ?? null)} />
                      </EditorField>
                    </div>
                    {(bannerImagePreview || selectedBanner.desktop_image) && <Image src={bannerImagePreview || selectedBanner.desktop_image || ""} alt={selectedBanner.alt_text || selectedBanner.heading} width={480} height={200} unoptimized className="ws-banner-preview" />}
                    {selectedBanner.mobile_image && <Image src={selectedBanner.mobile_image} alt={`Current mobile image for ${selectedBanner.internal_name}`} width={240} height={140} unoptimized className="ws-banner-preview" />}
                    {selectedBanner.background_image && <Image src={selectedBanner.background_image} alt={`Current background image for ${selectedBanner.internal_name}`} width={240} height={140} unoptimized className="ws-banner-preview" />}
                    {bannerFile && <small>Selected: {bannerFile.name}</small>}
                    {bannerMobileFile && <small>Selected mobile image: {bannerMobileFile.name}</small>}
                    {bannerBackgroundFile && <small>Selected background image: {bannerBackgroundFile.name}</small>}
                    <div className="ws-actions">
                      <button className="dash-action" type="button" onClick={() => setPreview((current) => !current)}><Eye size={15} aria-hidden />{preview ? "Hide preview" : "Preview changes"}</button>
                      <button className="dash-action dash-action--approve" type="button" disabled={saving || !bannerDirty} onClick={() => void publishBanner()}>{saving ? <Loader2 size={15} className="spin" aria-hidden /> : <Save size={15} aria-hidden />}{newBanner ? "Publish banner" : "Publish changes"}</button>
                    </div>
                    {preview && <div className="ws-content-preview"><strong>{selectedBanner.subheading}</strong><h3>{selectedBanner.heading || "Banner heading"}</h3><p>{selectedBanner.description}</p></div>}
                  </>
                ) : <p className="dash-empty">No banners configured. Choose “Add a banner” to create one.</p>}
              </DashboardPanel>
            </div>
          )}

          {tab === "listings" && (
            <div className="ws-layout">
              <DashboardPanel title="Directory page content" subtitle="Edit the heading, description, and banner image used by school and college listing templates.">
                <EditorField label="Listing">
                  <select className="ws-input" value={categoryId ?? ""} onChange={(event) => {
                    setCategoryId(Number(event.target.value));
                    setCategoryBannerFile(null);
                    setCategoryLogoFile(null);
                  }}>
                    {categoryDraft.map((item) => <option key={item.id} value={item.id}>{item.display_name}</option>)}
                  </select>
                </EditorField>
                {selectedCategory && (
                  <>
                    <div className="ws-grid">
                      {([
                        ["display_name", "Display name"],
                        ["title", "Page title"],
                        ["heading", "Main heading"],
                        ["subtitle", "Short description"],
                        ["description", "Page introduction"],
                        ["seo_title", "Search result title"],
                        ["meta_description", "Search result description"],
                        ["canonical_url", "Canonical URL"],
                        ["cta_text", "Call-to-action text"],
                        ["cta_url", "Call-to-action link"],
                        ["contact_number", "Contact phone"],
                        ["whatsapp_number", "WhatsApp number"],
                        ["enquiry_email", "Enquiry email"],
                      ] as const).map(([key, label]) => (
                        <EditorField label={label} key={key}>
                          <input className="ws-input" value={display(selectedCategory[key])} onChange={(event) => setCategoryDraft((current) => current.map((item) => item.id === selectedCategory.id ? { ...item, [key]: event.target.value } : item))} />
                        </EditorField>
                      ))}
                      <EditorField label="Display order">
                        <input className="ws-input" type="number" min="0" value={selectedCategory.display_order} onChange={(event) => setCategoryDraft((current) => current.map((item) => item.id === selectedCategory.id ? { ...item, display_order: Number(event.target.value) } : item))} />
                      </EditorField>
                      <EditorField label="Show this category">
                        <input type="checkbox" checked={selectedCategory.is_active} onChange={(event) => setCategoryDraft((current) => current.map((item) => item.id === selectedCategory.id ? { ...item, is_active: event.target.checked } : item))} />
                      </EditorField>
                    </div>
                    <div className="ws-upload">
                      <strong>Listing banner</strong>
                      {(categoryBannerPreview || selectedCategory.banner) ? <Image src={categoryBannerPreview || selectedCategory.banner} alt={`Current ${selectedCategory.display_name} banner`} width={440} height={170} unoptimized className="ws-banner-preview" /> : <span className="ws-empty-image">No listing banner uploaded</span>}
                      <EditorField label="Replace banner image">
                        <input className="ws-input" type="file" accept="image/*" onChange={(event) => setCategoryBannerFile(event.target.files?.[0] ?? null)} />
                      </EditorField>
                      {categoryBannerFile && <small>Selected: {categoryBannerFile.name}</small>}
                    </div>
                    <div className="ws-upload">
                      <strong>Category logo</strong>
                      {selectedCategory.logo ? <Image src={selectedCategory.logo} alt={`Current ${selectedCategory.display_name} logo`} width={180} height={72} unoptimized /> : <span className="ws-empty-image">No category logo uploaded</span>}
                      <EditorField label="Replace category logo">
                        <input className="ws-input" type="file" accept="image/*" onChange={(event) => setCategoryLogoFile(event.target.files?.[0] ?? null)} />
                      </EditorField>
                      {categoryLogoFile && <small>Selected: {categoryLogoFile.name}</small>}
                    </div>
                    <div className="ws-actions">
                      <button className="dash-action" type="button" onClick={() => setPreview((current) => !current)}><Eye size={15} aria-hidden />{preview ? "Hide preview" : "Preview changes"}</button>
                      <button className="dash-action dash-action--approve" type="button" disabled={saving || !categoryDirty} onClick={() => void publishCategory()}>{saving ? <Loader2 size={15} className="spin" aria-hidden /> : <Save size={15} aria-hidden />}Publish listing</button>
                    </div>
                    {preview && <div className="ws-content-preview"><strong>{selectedCategory.display_name}</strong><h3>{selectedCategory.heading || selectedCategory.title}</h3><p>{selectedCategory.description || selectedCategory.subtitle}</p></div>}
                  </>
                )}

              </DashboardPanel>
              <DashboardPanel
                title="SEO and read-more content by URL"
                subtitle="Edit the metadata and visible copy for one configured listing page. Blank fields use the listing's generated fallback."
              >
                {seoSettings.length > 0 ? (
                  <>
                    <EditorField label="Listing page">
                      <select
                        className="ws-input"
                        value={seoId ?? ""}
                        onChange={(event) => {
                          const nextId = Number(event.target.value);
                          const nextSeo = seoSettings.find((item) => item.id === nextId) ?? null;
                          setSeoId(nextSeo?.id ?? null);
                          setSeoDraft(nextSeo);
                        }}
                      >
                        {seoSettings.map((item) => (
                          <option value={item.id} key={item.id}>
                            {item.key} ({item.listing_type?.replace(/_/g, " ")})
                          </option>
                        ))}
                      </select>
                    </EditorField>
                    {seoDraft && (
                      <>
                        <p className="dash-note">Editing <code>{seoDraft.key}</code>. SEO records are created by the legacy import or in the backend SEO settings.</p>
                        <div className="ws-grid">
                          <EditorField label="Meta title">
                            <input className="ws-input" value={display(seoDraft.title)} maxLength={240} onChange={(event) => setSeoValue("title", event.target.value)} />
                          </EditorField>
                          <EditorField label="Meta description">
                            <textarea className="ws-input" rows={3} value={display(seoDraft.description)} maxLength={1000} onChange={(event) => setSeoValue("description", event.target.value)} />
                          </EditorField>
                          <EditorField label="Keywords (comma or line separated)">
                            <textarea
                              className="ws-input"
                              rows={3}
                              value={(seoDraft.keywords ?? []).join(", ")}
                              onChange={(event) => setSeoValue("keywords", event.target.value.split(/[,\n]/).map((keyword) => keyword.trim()).filter(Boolean))}
                            />
                          </EditorField>
                          <EditorField label="Page heading (H1)">
                            <input className="ws-input" value={display(seoDraft.heading)} maxLength={180} onChange={(event) => setSeoValue("heading", event.target.value)} />
                          </EditorField>
                          <EditorField label="Page introduction">
                            <textarea className="ws-input" rows={4} value={display(seoDraft.intro)} onChange={(event) => setSeoValue("intro", event.target.value)} />
                          </EditorField>
                          <EditorField label="Read-more content">
                            <textarea className="ws-input" rows={10} value={display(seoDraft.read_more)} onChange={(event) => setSeoValue("read_more", event.target.value)} />
                          </EditorField>
                          <EditorField label="Canonical URL (optional)">
                            <input className="ws-input" value={display(seoDraft.canonical_url)} maxLength={500} onChange={(event) => setSeoValue("canonical_url", event.target.value)} />
                          </EditorField>
                          <EditorField label="Robots directive">
                            <input className="ws-input" value={display(seoDraft.robots) || "index,follow"} onChange={(event) => setSeoValue("robots", event.target.value)} />
                          </EditorField>
                          <EditorField label="Include page in sitemap">
                            <input type="checkbox" checked={seoDraft.sitemap_include !== false} onChange={(event) => setSeoValue("sitemap_include", event.target.checked)} />
                          </EditorField>
                          <EditorField label="Publish SEO settings">
                            <input type="checkbox" checked={seoDraft.is_active !== false} onChange={(event) => setSeoValue("is_active", event.target.checked)} />
                          </EditorField>
                        </div>
                        <div className="ws-actions">
                          <button className="dash-action" type="button" onClick={() => setPreview((current) => !current)}>
                            <Eye size={15} aria-hidden />{preview ? "Hide preview" : "Preview changes"}
                          </button>
                          <button className="dash-action dash-action--approve" type="button" disabled={saving || !seoDirty} onClick={() => void publishListingSeo()}>
                            {saving ? <Loader2 size={15} className="spin" aria-hidden /> : <Save size={15} aria-hidden />}Publish SEO and copy
                          </button>
                        </div>
                        {preview && (
                          <div className="ws-content-preview">
                            <strong>{display(seoDraft.title) || "Generated meta title"}</strong>
                            <p>{display(seoDraft.description) || "Generated meta description"}</p>
                            <h3>{display(seoDraft.heading) || "Generated page heading"}</h3>
                            <p>{display(seoDraft.intro) || "Generated listing introduction"}</p>
                            <p>{display(seoDraft.read_more) || "Generated read-more content"}</p>
                          </div>
                        )}
                      </>
                    )}
                  </>
                ) : (
                  <p className="dash-empty">No per-URL listing SEO records are configured. Import the reviewed legacy listing data or add a listing in backend SEO settings to edit its copy here.</p>
                )}
              </DashboardPanel>
              {groupedFields.filter(([group]) => group === "category").map(([group, fields]) => (
                <DashboardPanel key={group} title="Listing headings" subtitle="These short headings appear on the corresponding directory pages.">
                  <div className="ws-grid">
                    {fields.map((field) => (
                      <LimitedCopy
                        key={field.id}
                        label={field.label}
                        value={field.value}
                        max={field.max_chars}
                        original={field.default_value}
                        onChange={(value) => setContentDraft((current) => current.map((item) => item.id === field.id ? { ...item, value } : item))}
                        onRestore={field.has_override ? () => void restoreField(field) : undefined}
                      />
                    ))}
                  </div>
                  <div className="ws-actions">
                    <button className="dash-action" type="button" onClick={() => { setConfirmText(""); setRestorePrompt({ scope: "page", page: "listings", label: "listing pages", confirm: "RESTORE PAGE" }); }}>Restore entire page to original defaults</button>
                    <button className="dash-action dash-action--approve" type="button" disabled={saving || !hasContentChanges("category")} onClick={() => void publishContentGroup("category")}>{saving ? <Loader2 size={15} className="spin" aria-hidden /> : <Save size={15} aria-hidden />}Publish headings</button>
                  </div>
                </DashboardPanel>
              ))}
            </div>
          )}

          {tab === "locations" && (
            <div className="ws-layout">
              {groupedFields.filter(([group]) => !["homepage", "category"].includes(group)).map(([group, fields]) => (
                <DashboardPanel key={group} title={CONTENT_GROUPS[group] || group} subtitle="These are shared template headings. Dynamic institution, city, and state names remain supplied by their records.">
                  <div className="ws-grid">
                    {fields.map((field) => (
                      <LimitedCopy
                        key={field.id}
                        label={field.label}
                        value={field.value}
                        max={field.max_chars}
                        original={field.default_value}
                        onChange={(value) => setContentDraft((current) => current.map((item) => item.id === field.id ? { ...item, value } : item))}
                        onRestore={field.has_override ? () => void restoreField(field) : undefined}
                      />
                    ))}
                  </div>
                  {fields.length === 0 && <p className="dash-empty">No page copy fields are configured for this section.</p>}
                  <div className="ws-actions">
                    <button className="dash-action" type="button" onClick={() => setPreview((current) => !current)}><Eye size={15} aria-hidden />{preview ? "Hide preview" : "Preview changes"}</button>
                    <button className="dash-action" type="button" onClick={() => { setConfirmText(""); setRestorePrompt({ scope: "group", group, label: CONTENT_GROUPS[group] || group, confirm: "RESTORE SECTION" }); }}>Restore entire section to original defaults</button>
                    <button className="dash-action" type="button" onClick={() => { setConfirmText(""); setRestorePrompt({ scope: "page", page: "locations", label: "location and detail pages", confirm: "RESTORE PAGE" }); }}>Restore entire page to original defaults</button>
                    <button className="dash-action dash-action--approve" type="button" disabled={saving || !hasContentChanges(group)} onClick={() => void publishContentGroup(group)}>{saving ? <Loader2 size={15} className="spin" aria-hidden /> : <Save size={15} aria-hidden />}Publish section</button>
                  </div>
                  {preview && <div className="ws-content-preview">{fields.map((field) => <p key={field.id}><strong>{field.label}</strong><br />{field.value || "—"}</p>)}</div>}
                </DashboardPanel>
              ))}
            </div>
          )}
        </>
      )}
    </DashboardShell>
  );
}
