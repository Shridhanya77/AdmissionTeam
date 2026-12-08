import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { pageMetadata } from "@/lib/seo";
import ContactForm from "@/components/contact/ContactForm";
import { cmsMetadata } from "@/lib/cms";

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
        <span className="st-contact__eyebrow">GET IN TOUCH</span>
        <h1 className="st-contact__heading">Contact AdmissionTeam</h1>
        <p className="st-contact__subheading">
          Have questions about colleges or want to list your institution? Select your profile type below
          and submit your details.
        </p>
      </section>

      <Suspense fallback={<p className="account-loading">Loading contact form…</p>}>
        <ContactForm />
      </Suspense>
    </main>
  );
}
