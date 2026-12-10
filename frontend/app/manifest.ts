import type { MetadataRoute } from "next";
import { SITE_NAME, SITE_TAGLINE } from "@/lib/site";
import { getPublicCmsConfig } from "@/lib/cms";

export default async function manifest(): Promise<MetadataRoute.Manifest> {
  let brandName = SITE_NAME;
  let tagline = SITE_TAGLINE;
  let themeColor = "#173F35";
  let icon = "/branding/admissionteam-icon.svg";
  try {
    const config = await getPublicCmsConfig(60);
    if (typeof config.branding.brand_name === "string" && config.branding.brand_name) {
      brandName = config.branding.brand_name;
    }
    if (typeof config.branding.brand_tagline === "string" && config.branding.brand_tagline) {
      tagline = config.branding.brand_tagline;
    }
    if (typeof config.branding.primary_color === "string" && config.branding.primary_color) {
      themeColor = config.branding.primary_color;
    }
    if (typeof config.branding.apple_touch_icon === "string" && config.branding.apple_touch_icon) {
      icon = config.branding.apple_touch_icon;
    } else if (typeof config.branding.favicon === "string" && config.branding.favicon) {
      icon = config.branding.favicon;
    }
  } catch (error) {
    console.error("CMS manifest branding could not be loaded.", error);
  }
  return {
    name: `${brandName}.com — ${tagline}`,
    short_name: brandName,
    description: tagline,
    start_url: "/",
    display: "standalone",
    background_color: "#FBF8F0",
    theme_color: themeColor,
    categories: ["education", "reference"],
    lang: "en",
    icons: [
      {
        src: icon,
        sizes: "any",
        type: icon.endsWith(".svg") ? "image/svg+xml" : "image/png",
      },
    ],
  };
}
