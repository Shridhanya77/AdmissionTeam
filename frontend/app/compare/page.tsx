import type { Metadata } from "next";
import InstitutionComparePage from "@/components/search/InstitutionComparePage";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = pageMetadata({
  title: "Compare Institutions | AdmissionTeam",
  description: "Compare selected boarding schools and colleges side by side, using the fees, programmes, and locations published on each profile.",
  path: "/compare",
  keywords: ["compare schools", "school comparison"],
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/compare", fallbackMetadata);
}

export default function CompareSchoolsRoute() {
  return <InstitutionComparePage />;
}
