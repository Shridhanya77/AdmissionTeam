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

export function ContactStrip() {
  const pathname = usePathname() || "/";
  const cms = useCmsConfig();
  const { category } = useContext(CategoryContactContext);
  const enabled = cms?.settings?.contact_strip_enabled !== false;
  const hidden = pathname === "/" || pathname.startsWith("/dashboard") || pathname.startsWith("/login") || pathname.startsWith("/signup");
  if (!enabled || hidden || !cms) return null;

  const match = cms.categories?.find((item) => item.category === category && item.is_active);
  const phone = match?.contact_number || String(cms.settings.support_phone || "");
  const whatsapp = match?.whatsapp_number || String(cms.settings.default_whatsapp_number || "");
  const label = match?.display_name || "AdmissionTeam";
  if (!phone) return null;
  const tel = digits(phone);
  const whatsappDigits = digits(whatsapp).replace(/^\+/, "");

  return (
    <div className="border-b border-[#C6A15B]/40 bg-[#173F35] text-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-end gap-2 px-4 py-2 text-sm">
        <p className="min-w-0 truncate">
          <a
            className="inline-flex items-center gap-2 rounded-full border border-white/40 bg-white px-3 py-1 font-semibold tracking-wide text-[#173F35]"
            href={`tel:${tel}`}
            aria-label={`Call ${label} at ${phone}`}
          >
            <PhoneCall size={14} aria-hidden="true" />
            <span>Contact: {phone}</span>
          </a>
        </p>
        {whatsappDigits ? (
          <a
            className="rounded-full border border-[#C6A15B] px-3 py-1 text-xs uppercase tracking-wide text-[#C6A15B]"
            href={`https://wa.me/${whatsappDigits}`}
            target="_blank"
            rel="noreferrer"
          >
            WhatsApp
          </a>
        ) : null}
      </div>
    </div>
  );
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
