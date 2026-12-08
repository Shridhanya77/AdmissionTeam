import type { Metadata } from "next";
import LegalPage from "@/components/legal/LegalPage";
import { pageMetadata } from "@/lib/seo";
import { SITE_EMAIL } from "@/lib/site";
import { cmsMetadata } from "@/lib/cms";

const fallbackMetadata: Metadata = pageMetadata({
  title: "Privacy Policy | AdmissionTeam",
  description: "How AdmissionTeam collects, uses, and protects information when families search schools and request counselling.",
  path: "/privacy",
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/privacy", fallbackMetadata);
}

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy Policy" updated="19 October 2026">
      <p>
        AdmissionTeam collects the information you submit on this website so we can show school listings,
        send enquiries, and connect you with counselling. School profile content is provided for discovery
        and should be confirmed with the school before an admission decision.
      </p>
      <h2>Information we collect</h2>
      <p>
        Enquiry and counselling forms may include your name, email, phone number, preferred locations,
        grades, and school preferences. Account details are stored only if you create an account.
      </p>
      <h2>How we use it</h2>
      <p>
        We use this information to operate the directory, respond to requests, improve search, and contact
        you about schools you asked about. We do not sell personal information.
      </p>
      <h2>Optional location activity</h2>
      <p>
        If you allow activity recommendations, selected locations, active time spent on state-specific
        directories, and school profile views are stored in browser storage on your device for up to 60
        days. We use this activity to recommend locations when you return. You can withdraw permission
        and clear this activity from the location picker at any time. Location preferences you explicitly
        save are separate from optional activity tracking and expire after 60 days.
      </p>
      <h2>Contact</h2>
      <p>
        Questions about this policy can be sent to <a href={`mailto:${SITE_EMAIL}`}>{SITE_EMAIL}</a>.
      </p>
    </LegalPage>
  );
}
