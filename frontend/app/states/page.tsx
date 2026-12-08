import type { Metadata } from "next";
import { StateIndex } from "@/components/places/PlaceDirectory";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = pageMetadata({
  title: "States and Union Territories | AdmissionTeam",
  description: "Browse states and union territories published on AdmissionTeam. Institution counts are not shown until verified institutions exist.",
  path: "/states/",
  keywords: ["states", "union territories", "AdmissionTeam"],
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/states", fallbackMetadata);
}

export default function StatesPage() {
  return <StateIndex />;
}
