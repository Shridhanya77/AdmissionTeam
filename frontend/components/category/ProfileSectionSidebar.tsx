"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import { profileSectionPath } from "@/lib/seo-slugs";

export type ProfileSectionLink = {
  id: string;
  label: string;
  sectionSlug?: string;
};

export default function ProfileSectionSidebar({
  items,
  institutionName,
  logoUrl,
  profilePath,
  initialSection,
}: {
  items: readonly ProfileSectionLink[];
  institutionName?: string;
  logoUrl?: string;
  profilePath: string;
  initialSection?: string;
}) {
  const [activeSection, setActiveSection] = useState(
    items.find((item) => (item.sectionSlug ?? item.id) === initialSection)?.id ?? items[0]?.id ?? "",
  );
  const [isCompact, setIsCompact] = useState(false);

  useEffect(() => {
    const hashId = window.location.hash.slice(1);
    const requestedSection = initialSection || hashId;
    const initialItem = items.find(
      (item) => (item.sectionSlug ?? item.id) === requestedSection || item.id === requestedSection,
    );
    if (initialItem) {
      setActiveSection(initialItem.id);
      window.history.replaceState(
        window.history.state,
        "",
        profileSectionPath(profilePath, initialItem.sectionSlug ?? initialItem.id),
      );
      requestAnimationFrame(() => {
        document.getElementById(initialItem.id)?.scrollIntoView({ block: "start" });
      });
    } else if (window.location.hash || window.location.search) {
      window.history.replaceState(window.history.state, "", profilePath);
    }
    const updateScrollState = () => setIsCompact(window.scrollY > 180);
    const updateActiveSection = () => {
      const lastSection = items[items.length - 1];
      const isAtPageEnd =
        window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
      const current = isAtPageEnd
        ? lastSection
        : [...items]
            .reverse()
            .find(({ id }) => {
              const target = document.getElementById(id);
              return target && target.getBoundingClientRect().top <= Math.max(170, window.innerHeight * 0.4);
            }) ?? items[0];
      if (current) {
        setActiveSection(current.id);
      }
    };
    const update = () => {
      updateScrollState();
      updateActiveSection();
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);

    return () => {
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, [initialSection, items, profilePath]);

  function scrollToSection(id: string) {
    const item = items.find((entry) => entry.id === id);
    const target = document.getElementById(id);
    if (!target) return;
    setActiveSection(id);
    window.history.replaceState(
      window.history.state,
      "",
      profileSectionPath(profilePath, item?.sectionSlug ?? id),
    );
    target.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
      block: "start",
    });
  }

  return (
    <nav
      className={`at-profile-sidebar${isCompact ? " is-compact" : ""}`}
      aria-label="Profile sections"
    >
      {institutionName && (
        <div className="at-profile-sidebar__brand">
          {logoUrl
            ? <Image src={logoUrl} alt="" width={36} height={36} unoptimized />
            : <span aria-hidden="true">{institutionName.slice(0, 1)}</span>}
          <strong>{institutionName}</strong>
        </div>
      )}
      <p>On this page</p>
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              className={activeSection === item.id ? "is-active" : ""}
              aria-current={activeSection === item.id ? "location" : undefined}
              onClick={() => scrollToSection(item.id)}
            >
              {item.label}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}
