"use client";

import { useCmsConfig } from "@/components/CmsConfigProvider";

export default function HomepageBanners() {
  const banners = useCmsConfig()?.banners ?? [];
  if (!banners.length) return null;
  return (
    <section className="mx-auto grid max-w-6xl gap-4 px-4 py-6" aria-label="Homepage banners">
      {banners.map((banner) => (
        <article key={banner.id} className="overflow-hidden rounded-2xl border border-[#173F35]/10 bg-white">
          <div className="grid gap-4 p-5 md:grid-cols-[1.4fr_1fr] md:items-center">
            <div className="min-w-0">
              {banner.subheading ? <p className="text-xs uppercase tracking-[0.16em] text-[#A67C26]">{banner.subheading}</p> : null}
              {banner.heading ? <h2 className="mt-1 line-clamp-2 text-2xl text-[#173F35] md:text-3xl">{banner.heading}</h2> : null}
              {banner.description ? <p className="mt-2 line-clamp-3 text-sm leading-6 text-[#173F35]/80">{banner.description}</p> : null}
              <div className="mt-4 flex flex-wrap gap-3">
                {banner.cta_text && banner.cta_url ? (
                  <a className="rounded-full bg-[#173F35] px-4 py-2 text-sm text-white" href={banner.cta_url}>{banner.cta_text}</a>
                ) : null}
                {banner.secondary_cta_text && banner.secondary_cta_url ? (
                  <a className="rounded-full border border-[#A67C26] px-4 py-2 text-sm text-[#173F35]" href={banner.secondary_cta_url}>{banner.secondary_cta_text}</a>
                ) : null}
              </div>
            </div>
            {banner.desktop_image || banner.mobile_image || banner.background_image ? (
              <picture>
                {banner.mobile_image ? <source media="(max-width: 767px)" srcSet={banner.mobile_image} /> : null}
                <img
                  src={banner.desktop_image || banner.background_image || banner.mobile_image || ""}
                  alt={banner.alt_text || banner.heading || banner.internal_name}
                  className="h-48 w-full rounded-xl object-cover md:h-56"
                />
              </picture>
            ) : null}
          </div>
        </article>
      ))}
    </section>
  );
}
