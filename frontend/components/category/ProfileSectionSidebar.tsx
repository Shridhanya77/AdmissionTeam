"use client";

import { useEffect, useState } from "react";

export type ProfileSectionLink = {
  id: string;
  label: string;
};

export default function ProfileSectionSidebar({ items }: { items: readonly ProfileSectionLink[] }) {
  const [activeSection, setActiveSection] = useState(items[0]?.id ?? "");
  const [isCompact, setIsCompact] = useState(false);

  useEffect(() => {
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
      if (current) setActiveSection(current.id);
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
  }, [items]);

  return (
    <nav
      className={`at-profile-sidebar${isCompact ? " is-compact" : ""}`}
      aria-label="Profile sections"
    >
      <p>On this page</p>
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <a
              href={`#${item.id}`}
              className={activeSection === item.id ? "is-active" : ""}
              aria-current={activeSection === item.id ? "location" : undefined}
            >
              {item.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
