import type { Metadata } from "next";
import CounsellingSection from "@/components/home/CounsellingSection";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = {
  title: "Free admission counselling | AdmissionTeam",
  description: "Request free school admission counselling from AdmissionTeam.",
};

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/counselling", fallbackMetadata);
}

export default function CounsellingPage() {
  return <CounsellingSection variant="page" />;
}
