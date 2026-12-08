import { apiRequestUrl } from "@/lib/api";

export type CmsNavigationItem = {
  id: number;
  parent: number | null;
  label: string;
  url: string;
  external: boolean;
  enabled: boolean;
  sort_order: number;
};

export type CmsNavigationMenu = {
  id: number;
  name: string;
  location: "header" | "footer" | "mobile";
  enabled: boolean;
  sort_order: number;
  items: CmsNavigationItem[];
};

export type CmsConfig = {
  settings: Record<string, unknown>;
  branding: Record<string, unknown>;
  footer: Record<string, unknown>;
  menus: CmsNavigationMenu[];
  announcements: Array<Record<string, unknown>>;
};

export async function getPublicCmsConfig(): Promise<CmsConfig> {
  const response = await fetch(apiRequestUrl("/cms/config/"), {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Website configuration could not be loaded.");
  return response.json();
}
