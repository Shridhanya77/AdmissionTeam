import type { MetadataRoute } from "next";
import { SITE_NAME, SITE_TAGLINE } from "@/lib/site";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: `${SITE_NAME}.com — ${SITE_TAGLINE}`,
    short_name: SITE_NAME,
    description: SITE_TAGLINE,
    start_url: "/",
    display: "standalone",
    background_color: "#FBF8F0",
    theme_color: "#174C3C",
    categories: ["education", "reference"],
    lang: "en",
    icons: [
      {
        src: "/branding/admissionteam-icon.svg",
        sizes: "any",
        type: "image/svg+xml",
      },
    ],
  };
}
