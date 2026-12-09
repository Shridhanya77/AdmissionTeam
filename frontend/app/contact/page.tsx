import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { pageMetadata } from "@/lib/seo";
import ContactForm from "@/components/contact/ContactForm";
import { cmsMetadata } from "@/lib/cms";
import ManagedCmsText from "@/components/contact/ManagedCmsText";

const fallbackMetadata: Metadata = pageMetadata({
  title: "Contact AdmissionTeam | Get in Touch",
  description:
    "Contact AdmissionTeam for school and college search help. Choose between Student and Institution contact forms.",
  path: "/contact",
});

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadata("/contact", fallbackMetadata);
}

export default function ContactPage() {
  return (
    <main className="info-page contact-page st-contact-page">
      <nav className="school-breadcrumbs" aria-label="Breadcrumb">
        <Link href="/">Home</Link>
        <span>/</span>
        <span aria-current="page">Contact Us</span>
      </nav>

      <section className="st-contact__hero">
        <ManagedCmsText fieldKey="contact-eyebrow" fallback="GET IN TOUCH" as="span" className="st-contact__eyebrow" />
        <ManagedCmsText fieldKey="contact-heading" fallback="Contact AdmissionTeam" as="h1" className="st-contact__heading" />
        <ManagedCmsText fieldKey="contact-description" fallback="Have questions about colleges or want to list your institution? Select your profile type below and submit your details." as="p" className="st-contact__subheading" />
      </section>

      <Suspense fallback={<p className="account-loading">Loading contact form…</p>}>
        <ContactForm />
      </Suspense>
    </main>
  );
}
