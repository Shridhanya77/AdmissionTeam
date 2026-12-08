import type { Metadata } from "next";
import { CityIndex } from "@/components/places/PlaceDirectory";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = pageMetadata({
  title: "Cities and Towns | AdmissionTeam",
  description: "Browse cities and towns published on AdmissionTeam. A city can appear before any institution is verified there.",
  path: "/cities/",
  keywords: ["cities", "towns", "AdmissionTeam"],
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/cities", fallbackMetadata);
}

export default function CitiesPage() {
  return <CityIndex />;
}
