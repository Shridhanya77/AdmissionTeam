"use client";

import { useId, useState } from "react";

export default function ReadMore({
  text,
  limit = 260,
  title = "About this school",
}: {
  text: string;
  limit?: number;
  title?: string;
}) {
  const [open, setOpen] = useState(false);
  const titleId = useId();
  const trimmed = text.trim();
  const long = trimmed.length > limit;
  const shown = !long || open ? trimmed : `${trimmed.slice(0, limit).trim()}…`;

  return (
    <div className="read-more">
      <p id={titleId}>{shown}</p>
      {long && (
        <button
          type="button"
          onClick={() => setOpen((current) => !current)}
          aria-expanded={open}
          aria-controls={titleId}
          aria-label={`${open ? "Read less" : "Read more"} about ${title}`}
        >
          {open ? "Read less" : "Read more"}
        </button>
      )}
    </div>
  );
}
