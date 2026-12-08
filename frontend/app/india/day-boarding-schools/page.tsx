import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = {
  title: "Day Boarding Schools in India | AdmissionTeam",
  description: "Browse live day boarding school listings in India.",
  alternates: {
    canonical: "/india/day-boarding-schools/",
  },
};

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/india/day-boarding-schools", fallbackMetadata);
}

export default async function DayBoardingSchoolsPage() {
  redirect("/schools/");
}
