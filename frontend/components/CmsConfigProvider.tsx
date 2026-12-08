"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { getPublicCmsConfig, type CmsConfig } from "@/lib/cms";

const CmsConfigContext = createContext<CmsConfig | null>(null);

export function useCmsConfig(): CmsConfig | null {
  return useContext(CmsConfigContext);
}

export default function CmsConfigProvider({ children }: { children: React.ReactNode }) {
  const [config, setConfig] = useState<CmsConfig | null>(null);

  useEffect(() => {
    let cancelled = false;
    getPublicCmsConfig()
      .then((value) => {
        if (cancelled) return;
        setConfig(value);
        const branding = value.branding;
        if (typeof branding.primary_color === "string") {
          document.documentElement.style.setProperty("--cms-primary", branding.primary_color);
        }
        if (typeof branding.secondary_color === "string") {
          document.documentElement.style.setProperty("--cms-secondary", branding.secondary_color);
        }
        if (typeof branding.accent_color === "string") {
          document.documentElement.style.setProperty("--cms-accent", branding.accent_color);
        }
        if (typeof branding.background_color === "string") {
          document.documentElement.style.setProperty("--cms-background", branding.background_color);
        }
        if (typeof branding.text_color === "string") {
          document.documentElement.style.setProperty("--cms-text", branding.text_color);
        }
        if (typeof branding.button_radius === "string") {
          document.documentElement.style.setProperty("--cms-radius", branding.button_radius);
        }
      })
      .catch(() => {
        // CMS configuration is optional; existing hardcoded fallback content remains usable.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <CmsConfigContext.Provider value={config}>
      {children}
    </CmsConfigContext.Provider>
  );
}
