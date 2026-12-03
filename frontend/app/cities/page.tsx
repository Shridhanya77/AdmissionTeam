import type { Metadata } from "next";
import { CityIndex } from "@/components/places/PlaceDirectory";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Cities and Towns | AdmissionTeam",
  description: "Browse cities and towns published on AdmissionTeam. A city can appear before any institution is verified there.",
  path: "/cities/",
  keywords: ["cities", "towns", "AdmissionTeam"],
});

export default function CitiesPage() {
  return <CityIndex />;
}
