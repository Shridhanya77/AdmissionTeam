"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

export function useHidePublicSiteChrome(): boolean {
  const pathname = usePathname() ?? "";
  return pathname.startsWith("/dashboard/");
}

export function DashboardSiteChrome({ children }: { children: ReactNode }) {
  const hide = useHidePublicSiteChrome();
  if (hide) return null;
  return children;
}