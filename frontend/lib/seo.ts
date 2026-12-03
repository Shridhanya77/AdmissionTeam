import type { Metadata } from "next";
import { withTrailingSlash } from "@/lib/seo-slugs";
import { SITE_NAME, SITE_URL } from "@/lib/site";

export function absoluteUrl(path = "/"): string {
  if (path.startsWith("http")) return path;
  return `${SITE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

export function pageMetadata({
  title,
  description,
  path,
  keywords = [],
  index = true,
  image,
  openGraphType = "website",
  publishedTime,
  modifiedTime,
}: {
  title: string;
  description: string;
  path: string;
  keywords?: string[];
  index?: boolean;
  image?: string | null;
  openGraphType?: "website" | "article";
  publishedTime?: string;
  modifiedTime?: string;
}): Metadata {
  const boundedTitle = title.slice(0, 300);
  const boundedDescription = description.slice(0, 10_000);
  const canonicalPath = path.startsWith("http") ? path : withTrailingSlash(path);
  const url = absoluteUrl(canonicalPath);
  const ogImage = image || `${SITE_URL}/branding/admissionteam-logo.png`;
  return {
    title: { absolute: boundedTitle },
    description: boundedDescription,
    keywords: keywords.length ? keywords : undefined,
    alternates: { canonical: canonicalPath },
    robots: index
      ? {
          index: true,
          follow: true,
          googleBot: {
            index: true,
            follow: true,
            "max-image-preview": "large",
            "max-snippet": -1,
            "max-video-preview": -1,
          },
        }
      : { index: false, follow: true },
    openGraph: {
      type: openGraphType,
      siteName: SITE_NAME,
      title: boundedTitle,
      description: boundedDescription,
      url,
      images: [{ url: ogImage }],
      ...(openGraphType === "article" && publishedTime ? { publishedTime } : {}),
      ...(openGraphType === "article" && modifiedTime ? { modifiedTime } : {}),
    },
    twitter: {
      card: "summary_large_image",
      title: boundedTitle,
      description: boundedDescription,
      images: [ogImage],
    },
  };
}

export function listingCopy(options: {
  place?: string;
  categoryLabel?: string;
  boardName?: string;
}): { title: string; description: string; heading: string } {
  const place = options.place || "India";
  const category = options.categoryLabel?.replace(/\s+$/, "");
  const subject = [
    options.boardName,
    category ? `${category}s` : undefined,
  ]
    .filter(Boolean)
    .join(" ") || "Schools";
  const heading = `${subject} in ${place}`;
  return {
    heading,
    title: `${heading} | ${SITE_NAME}`,
    description: `Explore ${subject.toLowerCase()} in ${place}. Compare boards, fees, facilities, and contact schools or request free counselling on ${SITE_NAME}.`,
  };
}
