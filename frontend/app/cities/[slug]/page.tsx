import type { Metadata } from "next";
import { CityDetail } from "@/components/places/PlaceDirectory";
import { pageMetadata } from "@/lib/seo";

type Props = { params: { slug: string } };

export function generateMetadata({ params }: Props): Metadata {
  const name = params.slug.replace(/-/g, " ");
  return pageMetadata({
    title: `${name} institutions | AdmissionTeam`,
    description: `Verified institutions in ${name}. Missing records stay blank.`,
    path: `/cities/${params.slug}/`,
  });
}

export default function CityPage({ params }: Props) {
  return <CityDetail slug={params.slug} />;
}