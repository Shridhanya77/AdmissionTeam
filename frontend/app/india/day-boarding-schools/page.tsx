import type { Metadata } from "next";
import { redirect } from "next/navigation";

export const metadata: Metadata = {
  title: "Day Boarding Schools in India | AdmissionTeam",
  description: "Browse live day boarding school listings in India.",
  alternates: {
    canonical: "/india/day-boarding-schools/",
  },
};

export default async function DayBoardingSchoolsPage() {
  redirect("/boarding-schools/");
}
