"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { getPublicCmsConfig, type CmsConfig } from "@/lib/cms";

const CmsConfigContext = createContext<CmsConfig | null>(null);

export function refreshPublicCmsConfig() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("cms-config-refresh"));
  }
}

export function useCmsConfig(): CmsConfig | null {
  return useContext(CmsConfigContext);
}

export default function CmsConfigProvider({ children }: { children: React.ReactNode }) {
  const [config, setConfig] = useState<CmsConfig | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = () => getPublicCmsConfig()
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
          document.documentElement.style.setProperty("--ink", branding.text_color);
        }
        if (typeof branding.primary_color === "string") {
          document.documentElement.style.setProperty("--forest", branding.primary_color);
          document.documentElement.style.setProperty("--brand", branding.primary_color);
          document.documentElement.style.setProperty("--primary", branding.primary_color);
        }
        if (typeof branding.secondary_color === "string") {
          document.documentElement.style.setProperty("--accent", branding.secondary_color);
          document.documentElement.style.setProperty("--gold-strong", branding.secondary_color);
        }
        if (typeof branding.accent_color === "string") {
          document.documentElement.style.setProperty("--gold", branding.accent_color);
        }
        if (typeof branding.background_color === "string") {
          document.documentElement.style.setProperty("--paper", branding.background_color);
          document.documentElement.style.setProperty("--surface", branding.background_color);
        }
        if (typeof branding.button_radius === "string") {
          document.documentElement.style.setProperty("--cms-radius", branding.button_radius);
          document.documentElement.style.setProperty("--radius-md", branding.button_radius);
        }
        const icon = typeof branding.favicon === "string" ? branding.favicon : "";
        if (icon) {
          let favicon = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
          if (!favicon) {
            favicon = document.createElement("link");
            favicon.rel = "icon";
            document.head.appendChild(favicon);
          }
          favicon.href = icon;
        }
        const appleIcon = typeof branding.apple_touch_icon === "string" ? branding.apple_touch_icon : "";
        if (appleIcon) {
          let apple = document.querySelector<HTMLLinkElement>('link[rel="apple-touch-icon"]');
          if (!apple) {
            apple = document.createElement("link");
            apple.rel = "apple-touch-icon";
            document.head.appendChild(apple);
          }
          apple.href = appleIcon;
        }
        if (branding.font_family === "manrope") {
          document.documentElement.style.setProperty("--font-sans", 'var(--font-manrope, "Manrope"), "Segoe UI", Arial, sans-serif');
        } else if (branding.font_family === "playfair") {
          document.documentElement.style.setProperty("--font-sans", 'var(--font-playfair, "Playfair Display"), Georgia, serif');
        } else if (branding.font_family === "dm-sans") {
          document.documentElement.style.setProperty("--font-sans", 'var(--font-college-sans, "DM Sans"), "Segoe UI", Arial, sans-serif');
        }
      })
      .catch(() => {
        // CMS configuration is optional; existing hardcoded fallback content remains usable.
      });
    void load();
    window.addEventListener("cms-config-refresh", load);
    return () => {
      cancelled = true;
      window.removeEventListener("cms-config-refresh", load);
    };
  }, []);

  return (
    <CmsConfigContext.Provider value={config}>
      {children}
    </CmsConfigContext.Provider>
  );
}
