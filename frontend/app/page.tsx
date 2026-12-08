import JsonLd from "@/components/JsonLd";
import AdmissionHome from "@/components/home/AdmissionHome";
import { faqJsonLd as savedFaqJsonLd } from "@/lib/home-content";
import { faqJsonLd as buildFaqJsonLd } from "@/lib/structured-data";
import { schools } from "@/lib/api";
import { schoolSearchPath } from "@/lib/school-urls";
import { redirect } from "next/navigation";
import type { Metadata } from "next";
import { cmsMetadata } from "@/lib/cms";

type HomeProps = {
  searchParams?: { search?: string | string[] };
};

const homeMetadata: Metadata = {
  title: "Find the Institution That Shapes Your Future | AdmissionTeam",
  description:
    "Discover exceptional boarding schools and colleges. Explore programmes, compare institutions and make confident education decisions.",
  keywords: ["boarding schools", "engineering colleges", "management colleges", "education"],
  alternates: { canonical: "/" },
};

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/", homeMetadata);
}

export default async function Home({ searchParams }: HomeProps) {
  const searchQuery = Array.isArray(searchParams?.search)
    ? searchParams.search[0]
    : searchParams?.search;
  if (searchQuery?.trim()) redirect(schoolSearchPath(searchQuery));

  let structuredFaqs: ReturnType<typeof buildFaqJsonLd> | null = savedFaqJsonLd;
  try {
    const publishedFaqs = await schools.faqs({ page_scope: "HOME", institution_type: "ALL" });
    structuredFaqs = publishedFaqs.length ? buildFaqJsonLd(publishedFaqs) : null;
  } catch (reason) {
    console.error("Could not load FAQ structured data from the public API.", reason);
  }

  return (
    <>
      {structuredFaqs && <JsonLd data={structuredFaqs} />}
      <AdmissionHome />
    </>
  );
}
