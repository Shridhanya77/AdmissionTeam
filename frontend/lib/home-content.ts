import {
  faqJsonLd as buildFaqJsonLd,
  organizationJsonLd as buildOrganizationJsonLd,
  websiteJsonLd as buildWebsiteJsonLd,
} from "@/lib/structured-data";

export const exploreItems = [
  { emoji: "🏫", title: "Search Boarding Schools", href: "/#schools", query: "boarding" as const },
  { emoji: "☀️", title: "Search Day Schools", href: "/#schools", query: "day" as const },
  { emoji: "⚖️", title: "Compare Schools", href: "/compare", query: null },
  { emoji: "🎓", title: "Free Counseling", href: "/", query: null, counselling: true },
  { emoji: "🇮🇳", title: "Boarding Schools PAN India", href: "/#schools", query: "india" as const },
  { emoji: "📚", title: "CBSE Boarding Schools", href: "/#schools", query: "cbse" as const },
  { emoji: "🌍", title: "IB Boarding Schools", href: "/#schools", query: "ib" as const },
  { emoji: "📖", title: "ICSE Boarding Schools", href: "/#schools", query: "icse" as const },
  { emoji: "🎩", title: "IGCSE Boarding Schools", href: "/#schools", query: "igcse" as const },
  { emoji: "👩‍🎓", title: "Girls Boarding Schools", href: "/#schools", query: "girls" as const },
  { emoji: "👨‍🎓", title: "Boys Boarding Schools", href: "/#schools", query: "boys" as const },
  { emoji: "🎖️", title: "Military / Sainik Schools", href: "/#schools", query: "sainik" as const },
  { emoji: "⭐", title: "Parent Reviews", href: "/#featured", query: null },
  { emoji: "📝", title: "Apply to Multiple Schools", href: "/signup", query: null },
  { emoji: "👨‍👩‍👧‍👦", title: "Applicable to multiple child", href: "/", query: null, counselling: true },
] as const;

export const howItWorksSteps = [
  { title: "Discover", text: "Open a city, board, or school type.", href: "/schools/" },
  { title: "Compare", text: "Line up fees, boards, and ratings.", href: "/compare/" },
  { title: "Enquire", text: "Contact the schools on your shortlist.", href: "/schools/" },
  { title: "Get guidance", text: "Ask for free admission counselling.", href: "/counselling/" },
];

export const whyUsCards = [
  { title: "Verified profiles", text: "Check what the school has published, then confirm with them." },
  { title: "Published fees", text: "Compare the fees that schools have listed." },
  { title: "Side-by-side compare", text: "Review up to three schools in one view." },
  { title: "Free counselling", text: "Request help choosing a board or city." },
  { title: "Direct enquiries", text: "Contact more than one school from its profile." },
  { title: "Places that have schools", text: "City and state links only open listings that exist." },
];

export const faqItems = [
  {
    question: "How can I find the right boarding school?",
    answer:
      "The right school depends on your child's needs and your family's priorities. Browse boarding school profiles and compare the available location, board, fee, and facility details.",
  },
  {
    question: "How can I compare engineering colleges?",
    answer:
      "Explore engineering colleges by location and course, then compare published admissions, fee, and institution details before contacting a college.",
  },
  {
    question: "How can I explore management colleges?",
    answer:
      "Use the management college directory to browse by location and course, and review each college's published profile and admissions information.",
  },
  {
    question: "Can I compare schools and colleges on AdmissionTeam?",
    answer:
      "Yes. Add published profiles to compare available locations, courses or classes, fees, facilities, and admission information side by side.",
  },
  {
    question: "What kind of guidance can I request?",
    answer:
      "Request admission counselling, course-selection guidance, or help choosing a college. Choose the relevant institution category and location when you submit your request.",
  },
];

export const homeSeoKeywords = [
  "schools in India",
  "boarding schools in India",
  "day schools in India",
  "school admissions",
  "CBSE schools",
  "ICSE schools",
  "IB schools",
  "school admission counselling",
];

export const organizationJsonLd = buildOrganizationJsonLd();
export const websiteJsonLd = buildWebsiteJsonLd();
export const faqJsonLd = buildFaqJsonLd(faqItems);

export const jsonLd = {
  "@context": "https://schema.org",
  "@graph": [organizationJsonLd, websiteJsonLd, faqJsonLd],
};
