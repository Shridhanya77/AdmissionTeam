import type { SchoolDetail } from "@/lib/api";
import { SITE_EMAIL, SITE_NAME, SITE_PHONE, SITE_URL } from "@/lib/site";
import { absoluteUrl } from "@/lib/seo";
import { schoolProfilePathFromSlugs } from "@/lib/seo-slugs";
import { publicSchoolImageUrl } from "@/lib/school-media";

export type JsonLd = Record<string, unknown>;

export type Breadcrumb = { name: string; url: string };

/** Canonical, SEO-friendly path for a school profile. */
export function schoolCanonicalPath(school: SchoolDetail): string {
  return schoolProfilePathFromSlugs({
    countrySlug: school.country_detail.slug,
    stateSlug: school.state_detail.slug,
    citySlug: school.city_detail.slug,
    localitySlug: school.location_detail?.slug,
    schoolSlug: school.slug,
    schoolTypes: school.school_types_detail,
  });
}

export function organizationJsonLd(): JsonLd {
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    "@id": `${SITE_URL}/#organization`,
    name: SITE_NAME,
    url: SITE_URL,
    email: SITE_EMAIL,
    telephone: SITE_PHONE,
    logo: {
      "@type": "ImageObject",
      url: `${SITE_URL}/branding/admissionteam-logo.png`,
    },
    description:
      "AdmissionTeam.com helps families discover, compare, and enquire about boarding schools, management colleges, and engineering colleges across India.",
  };
}

export function websiteJsonLd(): JsonLd {
  return {
    "@context": "https://schema.org",
    "@type": "WebSite",
    "@id": `${SITE_URL}/#website`,
    name: SITE_NAME,
    url: SITE_URL,
    publisher: { "@id": `${SITE_URL}/#organization` },
    inLanguage: "en",
    potentialAction: {
      "@type": "SearchAction",
      target: `${SITE_URL}/schools/search/{search_term_string}/`,
      "query-input": "required name=search_term_string",
    },
  };
}

export function faqJsonLd(items: { question: string; answer: string }[]): JsonLd {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: items.map((item) => ({
      "@type": "Question",
      name: item.question,
      acceptedAnswer: { "@type": "Answer", text: item.answer },
    })),
  };
}

export function blogPostingJsonLd(article: {
  title: string;
  description: string;
  path: string;
  publishedAt?: string | null;
  updatedAt?: string | null;
  authorName: string;
  image?: string | null;
  section?: string;
}): JsonLd {
  const pageUrl = absoluteUrl(article.path);
  const data: JsonLd = {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    headline: article.title,
    description: article.description,
    mainEntityOfPage: pageUrl,
    author: { "@type": "Person", name: article.authorName },
    publisher: {
      "@type": "Organization",
      name: SITE_NAME,
      url: SITE_URL,
      logo: {
        "@type": "ImageObject",
        url: `${SITE_URL}/branding/admissionteam-logo.png`,
      },
    },
  };
  if (article.publishedAt) data.datePublished = article.publishedAt;
  if (article.updatedAt) data.dateModified = article.updatedAt;
  if (article.image) data.image = [article.image];
  if (article.section) data.articleSection = article.section;
  return data;
}

export function breadcrumbJsonLd(items: Breadcrumb[]): JsonLd {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((item, index) => ({
      "@type": "ListItem",
      position: index + 1,
      name: item.name,
      item: absoluteUrl(item.url),
    })),
  };
}

export function itemListJsonLd(options: {
  name: string;
  items: { name: string; url: string }[];
}): JsonLd {
  return {
    "@context": "https://schema.org",
    "@type": "ItemList",
    name: options.name,
    numberOfItems: options.items.length,
    itemListElement: options.items.map((item, index) => ({
      "@type": "ListItem",
      position: index + 1,
      name: item.name,
      url: absoluteUrl(item.url),
    })),
  };
}

export type AggregateRating = {
  ratingValue: number;
  reviewCount: number;
  bestRating?: number;
  worstRating?: number;
};

/** A single genuine, published parent review used for Review structured data. */
export type SchoolReview = {
  author: string;
  rating: number;
  title?: string;
  body?: string;
  datePublished?: string;
};

const MAX_REVIEWS_IN_JSON_LD = 10;
const MAX_REVIEW_BODY_LENGTH = 500;

/**
 * Full schema.org/School graph for a profile page.
 * Includes BreadcrumbList and (only when genuine published data exists)
 * AggregateRating and individual Review nodes so Google can render rich results.
 */
export function schoolJsonLd(
  school: SchoolDetail,
  options?: {
    aggregateRating?: AggregateRating | null;
    breadcrumbs?: Breadcrumb[];
    reviews?: SchoolReview[];
  },
): JsonLd {
  const path = schoolCanonicalPath(school);
  const url = absoluteUrl(path);

  const images = [
    publicSchoolImageUrl(school.school_image_url),
    ...(school.photos_detail ?? []).map((photo) => publicSchoolImageUrl(photo.photo_url)),
  ].filter((value): value is string => Boolean(value));

  const locality = [
    school.location_detail?.location_name,
    school.city_detail.city_name,
    school.state_detail.state_name,
    school.country_detail.country_name,
  ]
    .filter(Boolean)
    .join(", ");

  const sameAs = (school.videos_detail ?? [])
    .map((video) => video.video_url)
    .filter((value): value is string => Boolean(value));

  // Only include reviews we can trust: genuine, published entries with a rating.
  const reviews = (options?.reviews ?? [])
    .filter((review) => Boolean(review.author) && Number.isFinite(review.rating) && review.rating > 0)
    .slice(0, MAX_REVIEWS_IN_JSON_LD);

  const graph: JsonLd[] = [
    {
      "@type": "School",
      "@id": `${url}#school`,
      name: school.school_name,
      alternateName: school.short_name || undefined,
      url,
      description: `${school.school_name} is a school located in ${locality}. Explore its boards, fees and facilities on ${SITE_NAME}.`,
      logo: school.school_logo_url || undefined,
      image: images.length ? images : undefined,
      address: {
        "@type": "PostalAddress",
        streetAddress: school.address || undefined,
        addressLocality: school.city_detail.city_name,
        addressRegion: school.state_detail.state_name,
        postalCode: school.pincode || undefined,
        addressCountry: school.country_detail.country_code || school.country_detail.country_name,
      },
      geo:
        school.lat != null && school.lng != null
          ? {
              "@type": "GeoCoordinates",
              latitude: String(school.lat),
              longitude: String(school.lng),
            }
          : undefined,
      telephone: school.phone || undefined,
      email: school.email || undefined,
      foundingDate: school.established_year ? String(school.established_year) : undefined,
      sameAs: sameAs.length ? sameAs : undefined,
      amenityFeature: (school.facilities_detail ?? []).length
        ? school.facilities_detail.map((facility) => ({
            "@type": "LocationFeatureSpecification",
            name: facility.facility_name,
            value: true,
          }))
        : undefined,
      aggregateRating: options?.aggregateRating
        ? {
            "@type": "AggregateRating",
            ratingValue: options.aggregateRating.ratingValue,
            reviewCount: options.aggregateRating.reviewCount,
            bestRating: options.aggregateRating.bestRating ?? 5,
            worstRating: options.aggregateRating.worstRating ?? 1,
          }
        : undefined,
      review: reviews.length
        ? reviews.map((review) => ({
            "@type": "Review",
            author: { "@type": "Person", name: review.author },
            name: review.title || undefined,
            reviewBody: review.body
              ? review.body.slice(0, MAX_REVIEW_BODY_LENGTH)
              : undefined,
            datePublished: review.datePublished || undefined,
            reviewRating: {
              "@type": "Rating",
              ratingValue: review.rating,
              bestRating: 5,
              worstRating: 1,
            },
          }))
        : undefined,
    },
  ];

  if (options?.breadcrumbs?.length) {
    graph.push(breadcrumbJsonLd(options.breadcrumbs));
  }

  return { "@context": "https://schema.org", "@graph": graph };
}

/** College profile JSON-LD (CollegeOrUniversity). */
export function collegeJsonLd(
  college: {
    college_name: string;
    slug: string;
    address?: string;
    city_name?: string;
    state_name?: string;
    country_name?: string;
    phone?: string;
    email?: string;
    website?: string;
    logo_url?: string;
    cover_image_url?: string;
    about?: string;
  },
  profilePath: string,
): JsonLd {
  const url = absoluteUrl(profilePath);
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "CollegeOrUniversity",
        "@id": `${url}#college`,
        name: college.college_name,
        url,
        description:
          college.about?.trim() ||
          `${college.college_name} — explore courses, admissions, and facilities on ${SITE_NAME}.`,
        telephone: college.phone || undefined,
        email: college.email || undefined,
        sameAs: college.website ? [college.website] : undefined,
        image: college.cover_image_url || college.logo_url || undefined,
        logo: college.logo_url || undefined,
        address: {
          "@type": "PostalAddress",
          streetAddress: college.address || undefined,
          addressLocality: college.city_name,
          addressRegion: college.state_name,
          addressCountry: college.country_name,
        },
      },
    ],
  };
}
