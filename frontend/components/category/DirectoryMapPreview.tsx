import { MapPin } from "lucide-react";

type Props = {
  institutionName: string;
  query: string;
  variant?: "listing" | "profile";
};

export default function DirectoryMapPreview({
  institutionName,
  query,
  variant = "listing",
}: Props) {
  const mapQuery = query.trim();
  if (!mapQuery) return null;

  const encodedQuery = encodeURIComponent(mapQuery);
  const mapsUrl = `https://www.google.com/maps/search/?api=1&query=${encodedQuery}`;
  const wrapperClass = variant === "profile" ? "at-dossier__map" : "at-listing__map-preview";

  return (
    <div className={wrapperClass}>
      <iframe
        src={`https://maps.google.com/maps?q=${encodedQuery}&z=12&output=embed`}
        title={`Map location for ${institutionName}`}
        loading="lazy"
        referrerPolicy="no-referrer-when-downgrade"
      />
      <a className="at-map-preview__link" href={mapsUrl} target="_blank" rel="noreferrer">
        <MapPin size={14} aria-hidden="true" />
        Google Maps
      </a>
    </div>
  );
}
