"use client";

import { useEffect, useState } from "react";
import { Building2 } from "lucide-react";
import FeaturedSchoolCards from "@/components/home/FeaturedSchoolCards";
import { FeaturedSchoolsSkeleton } from "@/components/ui/ContentSkeleton";
import EmptyState from "@/components/ui/EmptyState";
import { apiErrorMessage, schools } from "@/lib/api";
import type { SchoolListItem } from "@/lib/api";

export default function DayBoardingDirectoryResults({
  schoolTypeId,
}: {
  schoolTypeId: string;
}) {
  const [results, setResults] = useState<SchoolListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    schools.list({ school_type: schoolTypeId, status: true, page_size: 12 })
      .then((response) => {
        if (active) setResults(response.results);
      })
      .catch((reason: unknown) => {
        if (active) setError(apiErrorMessage(reason));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [retryCount, schoolTypeId]);

  if (loading) return <FeaturedSchoolsSkeleton />;
  if (error) {
    return (
      <p className="section-error" role="alert">
        Day boarding listings could not be loaded: {error}{" "}
        <button type="button" onClick={() => setRetryCount((count) => count + 1)}>
          Retry
        </button>
      </p>
    );
  }
  if (results.length === 0) {
    return (
      <EmptyState
        className="be-empty--compact"
        icon={Building2}
        title="No day boarding listings yet"
        description="Published day boarding institutions will appear here when available."
      />
    );
  }
  return <FeaturedSchoolCards schools={results} />;
}
