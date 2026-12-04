"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  Bookmark,
  FileText,
  GraduationCap,
  Home,
  LayoutDashboard,
  Loader2,
  LogOut,
  MessageSquare,
  Search,
  Settings,
  User,
  Users,
} from "lucide-react";
import type { ReactNode } from "react";
import { useEffect } from "react";
import { dashboardPathForRole, useAuth } from "@/lib/auth";
import { requestSearchPalette } from "@/lib/search-palette";

export type ParentNavId =
  | "dashboard"
  | "applications"
  | "students"
  | "finder"
  | "shortlist"
  | "saved-searches"
  | "recent"
  | "documents"
  | "notifications"
  | "messages"
  | "profile"
  | "settings";

export const PARENT_NAV: {
  id: ParentNavId;
  label: string;
  href: string;
  icon: typeof LayoutDashboard;
  badgeKey?: "notifications";
}[] = [
  { id: "dashboard", label: "Overview", href: "/dashboard/parent/", icon: LayoutDashboard },
  { id: "applications", label: "Applications", href: "/dashboard/parent/applications/", icon: FileText },
  { id: "students", label: "My Children", href: "/dashboard/parent/students/", icon: Users },
  { id: "finder", label: "Discover", href: "/dashboard/parent/finder/", icon: Search },
  { id: "shortlist", label: "My Shortlist", href: "/dashboard/parent/shortlist/", icon: Bookmark },
  { id: "saved-searches", label: "Saved searches", href: "/dashboard/parent/saved-searches/", icon: GraduationCap },
  { id: "recent", label: "Recently viewed", href: "/dashboard/parent/recent/", icon: Home },
  { id: "documents", label: "Documents", href: "/dashboard/parent/documents/", icon: FileText },
  { id: "notifications", label: "Notifications", href: "/dashboard/parent/notifications/", icon: Bell, badgeKey: "notifications" },
  { id: "messages", label: "Messages", href: "/dashboard/parent/messages/", icon: MessageSquare },
  { id: "profile", label: "Profile", href: "/dashboard/parent/profile/", icon: User },
  { id: "settings", label: "Settings", href: "/dashboard/parent/settings/", icon: Settings },
];

type Props = {
  activeSection: ParentNavId;
  title: string;
  subtitle?: string;
  notificationCount?: number;
  children: ReactNode;
};

export default function ParentPortalShell({
  activeSection,
  title,
  subtitle,
  notificationCount = 0,
  children,
}: Props) {
  const { status, user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (status === "guest") {
      router.replace(`/login/?next=${encodeURIComponent(pathname ?? "/dashboard/parent/")}`);
    }
  }, [status, router, pathname]);

  if (status === "idle" || status === "loading" || (status === "authenticated" && !user)) {
    return (
      <div className="pp-page">
        <p className="pp-loading" role="status">
          <Loader2 size={20} className="spin" aria-hidden /> Checking your session…
        </p>
      </div>
    );
  }

  if (!user) return null;

  if (user.role !== "PARENT") {
    return (
      <div className="pp-page">
        <div className="pp-denied">
          <p>This area is for parent accounts.</p>
          <Link href={dashboardPathForRole(user.role)}>Go to your dashboard</Link>
        </div>
      </div>
    );
  }

  const displayName = [user.first_name, user.last_name].filter(Boolean).join(" ") || user.username;

  return (
    <div className="pp-page">
      <div className="pp-layout">
        <aside className="pp-sidebar" aria-label="Parent dashboard navigation">
          <div className="pp-sidebar__brand">
            <Link href="/" className="pp-sidebar__logo">
              <span className="pp-sidebar__logo-mark" aria-hidden />
              <span>
                <strong>AdmissionTeam</strong>
                <small>Parent portal</small>
              </span>
            </Link>
          </div>
          <nav className="pp-sidebar__nav">
            {PARENT_NAV.map(({ id, label, href, icon: Icon, badgeKey }) => {
              const active = activeSection === id;
              const badge =
                badgeKey === "notifications" && notificationCount > 0 ? notificationCount : null;
              return (
                <Link
                  key={id}
                  href={href}
                  className={active ? "is-active" : undefined}
                  aria-current={active ? "page" : undefined}
                >
                  <Icon size={18} strokeWidth={1.75} aria-hidden />
                  <span>{label}</span>
                  {badge != null && <em>{badge > 99 ? "99+" : badge}</em>}
                </Link>
              );
            })}
          </nav>
          <div className="pp-sidebar__foot">
            <button type="button" className="pp-sidebar__search" onClick={requestSearchPalette}>
              <Search size={16} aria-hidden /> Search institutions
            </button>
            <button
              type="button"
              className="pp-sidebar__signout"
              onClick={() => void logout().then(() => router.replace("/"))}
            >
              <LogOut size={16} aria-hidden /> Sign out
            </button>
          </div>
        </aside>

        <div className="pp-main">
          <header className="pp-topbar">
            <div className="pp-topbar__titles">
              <h1>{title}</h1>
              {subtitle && <p>{subtitle}</p>}
            </div>
            <div className="pp-topbar__actions">
              <Link
                className="pp-topbar__bell"
                href="/dashboard/parent/notifications/"
                aria-label={
                  notificationCount
                    ? `${notificationCount} unread notifications`
                    : "Notifications"
                }
              >
                <Bell size={18} aria-hidden />
                {notificationCount > 0 && (
                  <span>{notificationCount > 9 ? "9+" : notificationCount}</span>
                )}
              </Link>
              <div className="pp-topbar__profile">
                <span className="pp-topbar__avatar" aria-hidden>
                  {displayName.trim().charAt(0).toUpperCase()}
                </span>
                <div>
                  <strong>{displayName}</strong>
                  <small>{user.email}</small>
                </div>
              </div>
            </div>
          </header>
          <div className="pp-content">{children}</div>
        </div>
      </div>
    </div>
  );
}