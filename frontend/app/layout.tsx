import type { Metadata, Viewport } from "next";
import { Suspense } from "react";
import { DM_Sans, DM_Serif_Display, Manrope, Playfair_Display } from "next/font/google";
import "./globals.css";
import "./website-settings.css";
import "./admission-home.css";
import "./editorial.css";
import "./college-profile.css";
import "./college-experience.css";
import NavBar from "@/components/NavBar";
import JsonLd from "@/components/JsonLd";
import { AuthProvider } from "@/lib/auth";
import { SearchExperienceProvider } from "@/lib/search-experience";
import { InstitutionShortlistProvider } from "@/lib/institution-shortlist";
import SearchAnalyticsConsent from "@/components/SearchAnalyticsConsent";
import LocationActivityTracker from "@/components/LocationActivityTracker";
import PublicSiteFooter from "@/components/home/PublicSiteFooter";
import PublicPageDiscovery from "@/components/home/PublicPageDiscovery";
import MobileTabBar from "@/components/home/MobileTabBar";
import { DashboardSiteChrome } from "@/components/layout/DashboardSiteChrome";
import GlobalSearchPalette from "@/components/search/GlobalSearchPalette";
import CompareBar from "@/components/search/CompareBar";
import { ToastProvider } from "@/components/ui/Toast";
import { homeSeoKeywords } from "@/lib/home-content";
import { organizationJsonLd, websiteJsonLd } from "@/lib/structured-data";
import { SITE_NAME, SITE_URL } from "@/lib/site";
import CmsConfigProvider from "@/components/CmsConfigProvider";
import { CategoryContactProvider, ContactStrip } from "@/components/contact/CategoryContact";

const manrope = Manrope({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-manrope",
});

const playfair = Playfair_Display({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-playfair",
});

const collegeSans = DM_Sans({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-college-sans",
});

const collegeDisplay = DM_Serif_Display({
  subsets: ["latin"],
  weight: "400",
  display: "swap",
  variable: "--font-college-display",
});

const googleSiteVerification = process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION;

export const viewport: Viewport = {
  themeColor: "#173F35",
  colorScheme: "light",
  width: "device-width",
  initialScale: 1,
};

const fallbackRootMetadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: "Find the Institution That Shapes Your Future | AdmissionTeam",
  description:
    "Discover exceptional boarding schools and colleges. Explore programmes, compare institutions and make confident education decisions.",
  keywords: homeSeoKeywords,
  applicationName: SITE_NAME,
  authors: [{ name: SITE_NAME, url: SITE_URL }],
  creator: SITE_NAME,
  publisher: SITE_NAME,
  icons: {
    icon: [
      { url: "/branding/favicon.svg", type: "image/svg+xml" },
      { url: "/branding/admissionteam-icon.svg", type: "image/svg+xml" },
    ],
    shortcut: [{ url: "/branding/favicon.svg", type: "image/svg+xml" }],
    apple: [{ url: "/branding/admissionteam-icon.svg", type: "image/svg+xml" }],
  },
  alternates: {
    canonical: "/",
  },
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    title: SITE_NAME,
    statusBarStyle: "default",
  },
  formatDetection: { telephone: false, address: false, email: false },
  ...(googleSiteVerification
    ? { verification: { google: googleSiteVerification } }
    : {}),
  openGraph: {
    type: "website",
    siteName: SITE_NAME,
    locale: "en_IN",
    title: "Find the Institution That Shapes Your Future | AdmissionTeam",
    description:
      "Discover exceptional boarding schools and colleges. Explore programmes, compare institutions and make confident education decisions.",
    url: SITE_URL,
    images: [{ url: `${SITE_URL}/branding/hero-campus.jpg` }],
  },
  twitter: {
    card: "summary_large_image",
    title: "Find the Institution That Shapes Your Future | AdmissionTeam",
    description: "Discover boarding schools, engineering colleges, and management colleges.",
  },
};

export const metadata: Metadata = fallbackRootMetadata;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      className={`${manrope.variable} ${playfair.variable} ${collegeSans.variable} ${collegeDisplay.variable}`}
    >
      <body>
        <CmsConfigProvider>
        <CategoryContactProvider>
        {/*
          AuthProvider wraps the whole site because:
          1. NavBar reads useAuth() to show Login/Signup vs. user menu.
          2. /login, /signup, and school detail pages all use useAuth().
        */}
        <AuthProvider>
          <SearchExperienceProvider>
            <ToastProvider>
              <InstitutionShortlistProvider>
              <JsonLd data={organizationJsonLd()} />
              <JsonLd data={websiteJsonLd()} />
              <DashboardSiteChrome>
                <NavBar />
                <ContactStrip />
              </DashboardSiteChrome>
              <CompareBar />
              <GlobalSearchPalette />
              <Suspense fallback={null}>
                <LocationActivityTracker />
              </Suspense>
              {children}
              <DashboardSiteChrome>
                <PublicPageDiscovery />
              </DashboardSiteChrome>
              <SearchAnalyticsConsent />
              <DashboardSiteChrome>
                <PublicSiteFooter />
              </DashboardSiteChrome>
              <DashboardSiteChrome>
                <MobileTabBar />
              </DashboardSiteChrome>
              </InstitutionShortlistProvider>
            </ToastProvider>
          </SearchExperienceProvider>
        </AuthProvider>
        </CategoryContactProvider>
        </CmsConfigProvider>
      </body>
    </html>
  );
}
