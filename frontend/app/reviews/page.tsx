import type { Metadata } from "next";
import ReviewsCollection from "@/components/ReviewsCollection";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = {
  title: "School Reviews & Ratings | AdmissionTeam",
  description:
    "Read published parent reviews and ratings for schools across India. Explore school experiences, compare ratings, and find the right school for your family.",
};

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/reviews", fallbackMetadata);
}

export default function ReviewsPage() {
  return (
    <ReviewsCollection
      mode="page"
      heading="School reviews and ratings"
      description="Explore published reviews shared by parents about schools across India."
    />
  );
}
