"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { usePathname } from "next/navigation";
import { PhoneCall } from "lucide-react";
import { useCmsConfig } from "@/components/CmsConfigProvider";
import type { ContactCategory } from "@/lib/contact-category";

type CategoryContactContextValue = {
  category: ContactCategory | null;
  setCategory: (category: ContactCategory | null) => void;
};

const CategoryContactContext = createContext<CategoryContactContextValue>({
  category: null,
  setCategory: () => undefined,
});

export function CategoryContactProvider({ children }: { children: React.ReactNode }) {
  const [category, setCategory] = useState<ContactCategory | null>(null);
  const value = useMemo(() => ({ category, setCategory }), [category]);
  return (
    <CategoryContactContext.Provider value={value}>
      {children}
    </CategoryContactContext.Provider>
  );
}

export function useActivePageCategory() {
  return useContext(CategoryContactContext).category;
}

export function usePageCategory(category: ContactCategory | null) {
  const { setCategory } = useContext(CategoryContactContext);
  useEffect(() => {
    setCategory(category);
    return () => setCategory(null);
  }, [category, setCategory]);
}

export function PageCategory({ category }: { category: ContactCategory | null }) {
  usePageCategory(category);
  return null;
}

function digits(value: string) {
  return value.replace(/[^\d+]/g, "");
}

export function ContactStrip({ dashboardOnly = false }: { dashboardOnly?: boolean }) {
  const pathname = usePathname() || "/";
  const cms = useCmsConfig();
  const { category } = useContext(CategoryContactContext);
  const enabled = cms?.settings?.contact_strip_enabled !== false;
  const isDashboard = pathname.startsWith("/dashboard");
  const hidden = pathname === "/" || pathname.startsWith("/login") || pathname.startsWith("/signup") || pathname.startsWith("/register");
  if (!enabled || !cms || (dashboardOnly ? !isDashboard : hidden || isDashboard)) return null;

  const match = cms.categories?.find((item) => item.category === category && item.is_active);
  const phone = match?.contact_number || String(cms.settings.support_phone || "");
  const label = match?.display_name || "AdmissionTeam";
  if (!phone) return null;
  const tel = digits(phone);

  const contactLink = (
    <a
      className="site-header__contact"
      href={`tel:${tel}`}
      aria-label={`Call ${label} at ${phone}`}
    >
      <PhoneCall size={14} aria-hidden="true" />
      <span>{phone}</span>
    </a>
  );
  return dashboardOnly
    ? <div className="dashboard-contact-strip">{contactLink}</div>
    : contactLink;
}

export function useCmsText(key: string, fallback: string) {
  const cms = useCmsConfig();
  const field = cms?.content?.find((item) => item.key === key);
  if (!field?.value) return fallback;
  return field.value;
}

export function useSectionEnabled(key: string) {
  const cms = useCmsConfig();
  const section = cms?.section_styles?.find((item) => item.key === key);
  if (!section || section.is_enabled === undefined) return true;
  return section.is_enabled;
}
