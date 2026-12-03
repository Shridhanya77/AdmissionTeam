import type { Metadata } from "next";
import { Suspense } from "react";
import CategoryListing from "@/components/category/CategoryListing";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Boarding Schools in India | AdmissionTeam",
  description: "Browse verified boarding schools on AdmissionTeam. Fees, ratings, and locations stay blank until a sourced record is published.",
  path: "/boarding-schools/",
  keywords: ["boarding schools", "residential schools", "AdmissionTeam"],
  image: "/branding/category-boarding.jpg",
});

export default function BoardingSchoolsPage() {
  return (
    <Suspense fallback={<main className="at-listing"><p className="at-note">Loading published institutions…</p></main>}>
    <CategoryListing
      category="BOARDING_SCHOOL"
      title="Find the Right Boarding School"
      intro="Explore boarding schools across India, compare facilities and discover the right environment for your child's education."
      emptyLabel="No verified boarding schools are published yet."
      image="/branding/category-boarding.jpg"
      filters={{ gender: true, board: true, classes: true, boarding: true, fees: true }}
    />
    </Suspense>
  );
}
