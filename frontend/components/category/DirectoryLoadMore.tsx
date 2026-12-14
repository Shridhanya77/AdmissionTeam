"use client";

import { useEffect, useRef } from "react";
import { Loader2 } from "lucide-react";

type Props = {
  hasMore: boolean;
  loading: boolean;
  loadingMore: boolean;
  error?: string;
  onLoadMore: () => void;
};

export default function DirectoryLoadMore({
  hasMore,
  loading,
  loadingMore,
  error = "",
  onLoadMore,
}: Props) {
  const sentinelRef = useRef<HTMLDivElement>(null);
  const requestedRef = useRef(false);

  useEffect(() => {
    if (!loadingMore) requestedRef.current = false;
    const sentinel = sentinelRef.current;
    if (!sentinel || !hasMore || loading || loadingMore || error || !("IntersectionObserver" in window)) {
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting) && !requestedRef.current) {
          requestedRef.current = true;
          onLoadMore();
        }
      },
      { rootMargin: "360px 0px" },
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [error, hasMore, loading, loadingMore, onLoadMore]);

  if (!hasMore && !error) return null;

  return (
    <div className="at-directory-load-more">
      {error && <p role="alert">{error}</p>}
      {hasMore && (
        <>
          <button type="button" onClick={onLoadMore} disabled={loading || loadingMore}>
            {loadingMore ? <><Loader2 className="spin" size={16} aria-hidden="true" /> Loading more…</> : "Load more"}
          </button>
          <div ref={sentinelRef} className="at-directory-load-more__sentinel" aria-hidden="true" />
        </>
      )}
    </div>
  );
}
