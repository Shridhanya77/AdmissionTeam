import { MapPin } from "lucide-react";

type Props = {
  institutionName: string;
  query: string;
};

export default function DirectoryMapPreview({ institutionName, query }: Props) {
  const mapQuery = query.trim();
  if (!mapQuery) return null;

  const encodedQuery = encodeURIComponent(mapQuery);
  const mapsUrl = `https://www.google.com/maps/search/?api=1&query=${encodedQuery}`;

  return (
    <div className="at-listing__map-preview">
      <iframe
        src={`https://maps.google.com/maps?q=${encodedQuery}&z=12&output=embed`}
        title={`Map location for ${institutionName}`}
        loading="lazy"
        referrerPolicy="no-referrer-when-downgrade"
      />
      <a href={mapsUrl} target="_blank" rel="noreferrer">
        <MapPin size={14} aria-hidden="true" />
        Google Maps
      </a>
    </div>
  );
}
