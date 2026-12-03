import Link from "next/link";

import Link from "next/link";
import Image from "next/image";

export default function HomePage() {
  const categories = [
    { slug: "boarding-schools", label: "Boarding Schools", bg: "bg-primary" },
    { slug: "management-colleges", label: "Management Colleges", bg: "bg-accent" },
    { slug: "engineering-colleges", label: "Engineering Colleges", bg: "bg-success" },
  ];

  return (
    <main className="min-h-screen bg-gray-50">
      {/* Hero Section */}
      <section className="relative h-screen bg-cover bg-center" style={{ backgroundImage: "url('/home-hero.jpg')" }}>
        <div className="absolute inset-0 bg-gradient-to-br from-primary to-accent opacity-70"></div>
        {/* Background image (optional) */}
        <div className="absolute inset-0 opacity-30">
          <Image
            src="/home-hero.jpg"
            alt="Hero background"
            fill
            style={{ objectFit: "cover" }}
            priority
          />
        </div>
        <div className="relative z-10 max-w-2xl mx-auto px-4">
          {/* Logo */}
          <Image src="/logo.png" alt="AdmissionTeam" width={120} height={120} className="mx-auto mb-6" />
          <h1 className="text-5xl md:text-6xl font-bold mb-4 drop-shadow-lg">
            Discover Your Future Institution
          </h1>
          <p className="text-lg md:text-xl mb-8 drop-shadow-md">
            Browse boarding schools, management colleges, and engineering colleges across India. Compare, shortlist, and apply with confidence.
          </p>
          <Link
            href="/boarding-schools"
            className="inline-block bg-white text-primary font-semibold py-3 px-8 rounded-full shadow-lg hover:bg-gray-100 transition"
          >
            Get Started
          </Link>
        </div>
      </section>

      {/* Category cards */}
      <section className="py-12 bg-gray-50">
        <div className="max-w-6xl mx-auto grid md:grid-cols-3 gap-6 px-4">
          {categories.map(c => (
            <Link
              key={c.slug}
              href={`/${c.slug}`}
              className={`group ${c.bg} rounded-xl p-10 text-center text-white hover:opacity-90 transition`}
            >
              <h2 className="text-2xl font-semibold">{c.label}</h2>
            </Link>
          ))}
        </div>
      </section>
    </main>
  );
}


