import type { Metadata } from "next";
import BlogPreview from "@/components/blogs/BlogPreview";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = pageMetadata({
  title: "Article preview | AdmissionTeam",
  description: "Private preview of a AdmissionTeam article.",
  path: "/blogs/preview",
  index: false,
});

export async function generateMetadata({ params }: { params: { slug: string } }): Promise<Metadata> {
  return cmsMetadata(`/blogs/preview/${params.slug}`, fallbackMetadata);
}

export default function BlogPreviewPage({ params }: { params: { slug: string } }) {
  return <BlogPreview slug={params.slug} />;
}
