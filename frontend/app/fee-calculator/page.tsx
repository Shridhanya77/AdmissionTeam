import type { Metadata } from "next";
import FeeCalculator from "@/components/FeeCalculator";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = pageMetadata({
  title: "School Fee Calculator | AdmissionTeam",
  description: "Compare current published school fees by grade and school type. Variable charges are clearly marked.",
  path: "/fee-calculator",
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/fee-calculator", fallbackMetadata);
}

export default function FeeCalculatorPage() {
  return <FeeCalculator />;
}
