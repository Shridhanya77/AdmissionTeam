"use client";

import ListingGuide, { type SeoGuideFaq } from "@/components/ListingGuide";

export type { SeoGuideFaq };

export default function SeoGuide({
  heading,
  intro,
  body,
  faqs = [],
  listingType = "",
  subject = "institutions",
  place = "India",
}: {
  heading?: string;
  intro?: string;
  body?: string;
  faqs?: SeoGuideFaq[];
  listingType?: string;
  subject?: string;
  place?: string;
}) {
  const article = [intro, body].filter((part, index, all) => part && all.indexOf(part) === index).join("\n\n");
  if (!article && faqs.length === 0) return null;
  return (
    <section className="at-seo-guide" aria-labelledby="seo-guide-heading">
      <ListingGuide
        placement="section"
        title={heading || "About this listing"}
        subject={subject}
        place={place}
        article={article || undefined}
        faqs={faqs}
        listingType={listingType}
      />
    </section>
  );
}
