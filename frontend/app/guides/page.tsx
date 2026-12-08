import type { Metadata } from "next";
import JsonLd from "@/components/JsonLd";
import GuideBrowser from "@/components/guides/GuideBrowser";
import { guideList, guidesIndexDescription } from "@/lib/guides";
import {
  apiErrorMessage,
  fetchAllPages,
  GUIDE_CONTENT_REVALIDATE_SECONDS,
  guideContent,
} from "@/lib/api";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";
import { breadcrumbJsonLd } from "@/lib/structured-data";
import "./guides.css";

const guideApiOptions = { next: { revalidate: GUIDE_CONTENT_REVALIDATE_SECONDS } };

export const revalidate = GUIDE_CONTENT_REVALIDATE_SECONDS;

const fallbackMetadata: Metadata = pageMetadata({
  title: "School Admission Guides | AdmissionTeam",
  description: guidesIndexDescription,
  path: "/guides",
  keywords: [
    "school admission guides",
    "boarding school tips",
    "how to choose a school",
    "CBSE ICSE IB IGCSE",
  ],
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/guides", fallbackMetadata);
}

export default async function GuidesIndexPage() {
  let guides = guideList();
  let guideLoadError: string | null = null;
  try {
    const firstPage = await guideContent.list(guideApiOptions);
    guides = await fetchAllPages(firstPage, 1000, guideApiOptions);
  } catch (reason) {
    console.error("Could not load guides from the content API.", reason);
    guideLoadError = apiErrorMessage(reason);
  }

  return (
    <main className="guides-page">
      <JsonLd
        data={breadcrumbJsonLd([
          { name: "Home", url: "/" },
          { name: "Guides", url: "/guides" },
        ])}
      />

      <header className="guides-hero">
        <p className="guides-eyebrow">GUIDES</p>
        <h1>Guides for families choosing a school</h1>
        <p className="guides-lead">
          Practical, jargon-free help for Indian school admissions — shortlisting with confidence,
          asking the right questions on a visit, understanding the boards, and planning the move to
          boarding life.
        </p>
      </header>

      {guideLoadError && (
        <p className="guides-load-error" role="status">
          The latest published guides could not be loaded. Showing the saved guide content instead.
          <span className="sr-only"> {guideLoadError}</span>
        </p>
      )}
      <GuideBrowser guides={guides} />
    </main>
  );
}
