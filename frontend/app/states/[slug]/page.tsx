import type { Metadata } from "next";
import { StateDetail } from "@/components/places/PlaceDirectory";
import { pageMetadata } from "@/lib/seo";

type Props = { params: { slug: string } };

export function generateMetadata({ params }: Props): Metadata {
  const name = params.slug.replace(/-/g, " ");
  return pageMetadata({
    title: `${name} institutions | AdmissionTeam`,
    description: `Verified institutions in ${name}. The page stays empty until sourced records are published.`,
    path: `/states/${params.slug}/`,
  });
}

export default function StatePage({ params }: Props) {
  return <StateDetail slug={params.slug} />;
}
