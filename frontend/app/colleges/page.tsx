import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, GraduationCap } from "lucide-react";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Explore Colleges in India | AdmissionTeam",
  description:
    "Explore engineering and management college directories on AdmissionTeam and find institution details, courses, admissions, and more.",
  path: "/colleges/",
  keywords: ["colleges in India", "engineering colleges", "management colleges", "AdmissionTeam"],
});

export default function CollegesPage() {
  return (
    <main className="at-college-hub">
      <div className="at-college-hub__inner">
        <nav className="at-college-hub__breadcrumb" aria-label="Breadcrumb">
          <Link href="/">Home</Link>
          <span aria-hidden="true">/</span>
          <span>Colleges</span>
        </nav>

        <section className="at-college-hub__hero">
          <div>
            <p className="at-college-hub__eyebrow">AdmissionTeam · College discovery</p>
            <h1>Find a college for what comes next.</h1>
            <p>
              Explore college directories by study path, then browse institution
              profiles and the information available for each one.
            </p>
          </div>
          <div className="at-college-hub__mark" aria-hidden="true">
            <GraduationCap size={48} strokeWidth={1.4} />
            <span>Make your next move</span>
          </div>
        </section>

        <section className="at-college-hub__choices" aria-label="Choose a college directory">
          <Link className="at-college-hub__card at-college-hub__card--engineering" href="/engineering-colleges/">
            <span className="at-college-hub__number">01</span>
            <div>
              <p>Explore by study path</p>
              <h2>Engineering colleges</h2>
              <span>Browse institutions and their published details.</span>
            </div>
            <ArrowUpRight size={22} aria-hidden="true" />
          </Link>
          <Link className="at-college-hub__card at-college-hub__card--management" href="/management-colleges/">
            <span className="at-college-hub__number">02</span>
            <div>
              <p>Explore by study path</p>
              <h2>Management colleges</h2>
              <span>Browse institutions and their published details.</span>
            </div>
            <ArrowUpRight size={22} aria-hidden="true" />
          </Link>
        </section>
      </div>
    </main>
  );
}
