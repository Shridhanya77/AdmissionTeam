import type { Metadata } from "next";
import { CityDetail } from "@/components/places/PlaceDirectory";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

type Props = { params: { slug: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const name = params.slug.replace(/-/g, " ");
  const fallback = pageMetadata({
    title: `${name} institutions | AdmissionTeam`,
    description: `Verified institutions in ${name}. Missing records stay blank.`,
    path: `/cities/${params.slug}/`,
  });
  return cmsMetadata(`/cities/${params.slug}`, fallback);
}

export default function CityPage({ params }: Props) {
  return <CityDetail slug={params.slug} />;
}