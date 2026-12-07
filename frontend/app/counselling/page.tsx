import type { Metadata } from "next";
import CounsellingSection from "@/components/home/CounsellingSection";

export const metadata: Metadata = {
  title: "Free admission counselling | AdmissionTeam",
  description: "Request free school admission counselling from AdmissionTeam.",
};

export default function CounsellingPage() {
  return <CounsellingSection variant="page" />;
}
