import Link from "next/link";
import { ArrowRight, BookOpen, GraduationCap, House } from "lucide-react";
import { collegeDirectoryPath } from "@/lib/college-urls";

export default function HomeCategoryCards() {
  const categories = [
    {
      title: "Boarding Schools",
      description: "Browse live boarding-school listings.",
      href: "/schools/",
      Icon: House,
    },
    {
      title: "Management Colleges",
      description: "Search available management-college listings.",
      href: collegeDirectoryPath("MANAGEMENT"),
      Icon: BookOpen,
    },
    {
      title: "Engineering Colleges",
      description: "Search available engineering-college listings.",
      href: collegeDirectoryPath("ENGINEERING"),
      Icon: GraduationCap,
    },
  ];

  return (
    <section className="home-categories" aria-labelledby="home-categories-title">
      <div className="home-section__heading">
        <div>
          <div className="section-eyebrow">EXPLORE</div>
          <h2 id="home-categories-title">Explore institutions</h2>
        </div>
      </div>
      <div className="home-categories__grid">
        {categories.map((category) => (
          <Link className="home-category-card" href={category.href} key={category.title}>
            <div className="home-category-card__image" aria-hidden="true">
              <category.Icon size={30} strokeWidth={1.8} />
            </div>
            <div className="home-category-card__body">
              <div className="home-category-card__heading">
                <strong>{category.title}</strong>
              </div>
              <p>{category.description}</p>
              <span className="home-category-card__link">
                Explore <ArrowRight size={16} aria-hidden />
              </span>
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}
