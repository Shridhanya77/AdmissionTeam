import type { Metadata } from "next";
import "@/app/parent-portal.css";

export const metadata: Metadata = {
  title: "Parent Dashboard | AdmissionTeam",
  description:
    "Manage your shortlist, enquiries, applications, and saved searches in your AdmissionTeam parent dashboard.",
  robots: { index: false, follow: false },
};

export default function ParentDashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
