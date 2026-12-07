import { redirect } from "next/navigation";
import { legacyCollegeDirectoryRedirect } from "@/lib/college-urls";

type PageProps = {
  searchParams?: Record<string, string | string[] | undefined>;
};

export default function ManagementCollegesPage({ searchParams }: PageProps) {
  redirect(legacyCollegeDirectoryRedirect("MANAGEMENT", searchParams));
}
