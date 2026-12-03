"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";

type Props = {
  currentPage: number;
  pageCount: number;
  onPageChange: (page: number) => void;
};

function pageNumbers(pageCount: number, currentPage: number, compact: boolean) {
  if (compact) {
    return [...new Set([1, currentPage - 1, currentPage, currentPage + 1, pageCount])]
      .filter((page) => page >= 1 && page <= pageCount)
      .sort((left, right) => left - right);
  }

  const pages = new Set<number>([
    1,
    2,
    3,
    pageCount - 2,
    pageCount - 1,
    pageCount,
    currentPage - 1,
    currentPage,
    currentPage + 1,
  ]);

  for (let page = 10; page <= Math.min(pageCount, 100); page += 10) {
    pages.add(page);
  }
  for (let page = 200; page <= Math.min(pageCount, 1000); page += 100) {
    pages.add(page);
  }
  for (let magnitude = 3; 10 ** magnitude <= pageCount; magnitude += 1) {
    const lower = 10 ** magnitude;
    const step = 10 ** (magnitude - 1);
    for (let page = lower + step; page <= Math.min(pageCount - 3, lower * 10 - step); page += step) {
      pages.add(page);
    }
  }

  return [...pages].filter((page) => page >= 1 && page <= pageCount).sort((a, b) => a - b);
}

function scrollToResults() {
  window.requestAnimationFrame(() => {
    document.getElementById("institution-results")?.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
      block: "start",
    });
  });
}

export default function DirectoryPagination({ currentPage, pageCount, onPageChange }: Props) {
  const [compact, setCompact] = useState(false);

  useEffect(() => {
    const updateCompactMode = () => setCompact(window.innerWidth <= 760);
    updateCompactMode();
    window.addEventListener("resize", updateCompactMode, { passive: true });
    return () => window.removeEventListener("resize", updateCompactMode);
  }, []);

  if (pageCount <= 1) return null;

  const pages = pageNumbers(pageCount, currentPage, compact);
  const items: ({ page: number; key: string } | { ellipsis: true; key: string })[] = [];
  pages.forEach((page, index) => {
    if (index > 0 && page - pages[index - 1] > 1) {
      items.push({ ellipsis: true, key: `ellipsis-${pages[index - 1]}-${page}` });
    }
    items.push({ page, key: `page-${page}` });
  });

  function changePage(page: number) {
    if (page < 1 || page > pageCount || page === currentPage) return;
    onPageChange(page);
    scrollToResults();
  }

  return (
    <nav className="at-pagination" aria-label="Result pages">
      <button
        className="at-pagination__step"
        type="button"
        aria-label="Previous page"
        disabled={currentPage <= 1}
        onClick={() => changePage(currentPage - 1)}
      >
        <ChevronLeft size={18} aria-hidden="true" />
      </button>
      <div className="at-pagination__pages">
        {items.map((item) => "ellipsis" in item ? (
          <span className="at-pagination__ellipsis" aria-hidden="true" key={item.key}>…</span>
        ) : (
          <button
            type="button"
            key={item.key}
            aria-label={`Page ${item.page}`}
            aria-current={item.page === currentPage ? "page" : undefined}
            className={item.page === currentPage ? "is-current" : ""}
            onClick={() => changePage(item.page)}
          >
            {item.page}
          </button>
        ))}
      </div>
      <button
        className="at-pagination__step"
        type="button"
        aria-label="Next page"
        disabled={currentPage >= pageCount}
        onClick={() => changePage(currentPage + 1)}
      >
        <ChevronRight size={18} aria-hidden="true" />
      </button>
    </nav>
  );
}
