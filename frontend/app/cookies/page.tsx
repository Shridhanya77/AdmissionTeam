import type { Metadata } from "next";
import LegalPage from "@/components/legal/LegalPage";
import { pageMetadata } from "@/lib/seo";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = pageMetadata({
  title: "Cookie Policy | AdmissionTeam",
  description: "How AdmissionTeam uses cookies and similar storage to keep search preferences and measure directory use.",
  path: "/cookies",
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/cookies", fallbackMetadata);
}

export default function CookiesPage() {
  return (
    <LegalPage title="Cookie Policy" updated="19 October 2026">
      <p>
        AdmissionTeam uses necessary cookies and browser storage for login sessions, comparison selections,
        and location preferences you explicitly choose. An explicitly selected location is kept for up to
        60 days so it can be restored when you return.
      </p>
      <p>
        Optional activity storage is used only after you accept the consent prompt. It records selected
        locations, active time on location-specific directories, and school profile views on this device
        to provide location recommendations. This activity expires after 60 days. You can turn it off and
        clear it from the location picker, or clear browser storage in your browser settings.
      </p>
    </LegalPage>
  );
}
