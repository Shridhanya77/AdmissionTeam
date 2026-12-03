import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Parent Dashboard | AdmissionTeam",
  description:
    "Manage your shortlist, enquiries, applications, and saved searches in your AdmissionTeam parent dashboard.",
};

export default function ParentDashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
