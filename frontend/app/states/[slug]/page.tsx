import type { Metadata } from "next";
import { StateDetail } from "@/components/places/PlaceDirectory";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

type Props = { params: { slug: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const name = params.slug.replace(/-/g, " ");
  const fallback = pageMetadata({
    title: `${name} institutions | AdmissionTeam`,
    description: `Verified institutions in ${name}. The page stays empty until sourced records are published.`,
    path: `/states/${params.slug}/`,
  });
  return cmsMetadata(`/states/${params.slug}`, fallback);
}

export default function StatePage({ params }: Props) {
  return <StateDetail slug={params.slug} />;
}
