"use client";

import Link from "next/link";
import { useId, useState } from "react";
import { usePathname } from "next/navigation";
import { ChevronDown } from "lucide-react";
import { useCmsConfig } from "@/components/CmsConfigProvider";

export type SeoGuideFaq = { question: string; answer: string };

type Topic = { id: string; label: string; title: string; body: string };

export function buildListingTopics(options: {
  subject: string;
  place?: string;
  board?: string;
  article?: string;
}): Topic[] {
  const place = options.place?.trim();
  const where = place && place !== "India" ? ` in ${place}` : " across India";
  const subject = options.subject;
  const board = options.board?.trim();
  const custom = options.article?.trim();
  if (custom) {
    const chunks = custom
      .split(/\n+/)
      .map((part) => part.trim())
      .filter(Boolean);
    const parts = chunks.length > 1 ? chunks : splitSentences(custom);
    return parts.slice(0, 4).map((body, index) => ({
      id: `topic-${index}`,
      label: ["Overview", "How to compare", "What to check", "Next step"][index] || `Part ${index + 1}`,
      title: ["Overview", "How to compare", "What to check", "Next step"][index] || "More detail",
      body,
    }));
  }
  return [
    {
      id: "compare",
      label: "How to compare",
      title: `How to compare ${subject}${where}`,
      body: `Start with the detail that actually changes the decision: location, ${board ? `${board}, ` : ""}the course or classes offered, and the fee band published for the current year. ${subject.charAt(0).toUpperCase()}${subject.slice(1)}${where} are easier to judge once those three are side by side, rather than from a name alone.`,
    },
    {
      id: "included",
      label: "What is listed",
      title: "What this list includes",
      body: `Every result is a published AdmissionTeam profile${where}. The page does not invent a ranking and it does not add institutions that have no public record here.${board ? ` The board focus for this view is ${board}.` : ""} Open a profile for the programmes or classes, campus notes, and contact details that institution has shared.`,
    },
    {
      id: "fees",
      label: "Fees and admissions",
      title: "Fees, seats, and admissions",
      body: `Published fees are a starting point, not a final offer. Hostels, day boarding, and college programmes often publish a different figure from tuition alone. Admission dates, entrance tests, and seat availability change every academic year, so confirm the current process with the institution before you apply.`,
    },
    {
      id: "shortlist",
      label: "Build a shortlist",
      title: "Build a shortlist worth visiting",
      body: `Use the filters to remove options that do not fit, then save two or three profiles that still do. Compare those published details together and only then plan campus visits or counselling. A shorter list${place && place !== "India" ? ` in ${place}` : ""} is more useful than a long one you cannot review.`,
    },
  ];
}

function splitSentences(text: string) {
  const sentences = text.match(/[^.!?]+[.!?]+/g)?.map((part) => part.trim()) ?? [text];
  if (sentences.length <= 2) return [text];
  const size = Math.ceil(sentences.length / 3);
  const groups: string[] = [];
  for (let index = 0; index < sentences.length; index += size) {
    groups.push(sentences.slice(index, index + size).join(" "));
  }
  return groups;
}

export default function ListingGuide({
  title,
  subject,
  place,
  board,
  article,
  faqs = [],
  listingType = "",
  placement = "section",
  tone = "light",
}: {
  title: string;
  subject: string;
  place?: string;
  board?: string;
  article?: string;
  faqs?: SeoGuideFaq[];
  listingType?: string;
  placement?: "hero" | "section";
  tone?: "light" | "on-dark";
}) {
  const topics = buildListingTopics({ subject, place, board, article });
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(topics[0]?.id ?? "");
  const [openFaq, setOpenFaq] = useState<string | null>(faqs[0]?.question ?? null);
  const panelId = useId();
  const pathname = usePathname();
  const cms = useCmsConfig();
  const related = (cms?.seo ?? [])
    .filter((item) => item.is_active !== false && item.listing_type === listingType && item.key)
    .filter((item) => item.key.replace(/\/$/, "") !== pathname.replace(/\/$/, ""))
    .slice(0, 6);
  const activeTopic = topics.find((topic) => topic.id === active) ?? topics[0];

  return (
    <div className={`at-readmore at-readmore--${placement} at-readmore--${tone}`}>
      {placement === "section" && (
        <header className="at-readmore__intro">
          <p className="at-kicker">Guide</p>
          <h2 id="seo-guide-heading">{title}</h2>
        </header>
      )}
      <button
        type="button"
        className="at-readmore__toggle"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((current) => !current)}
      >
        <span>{open ? "Read less" : "Read more"}</span>
        <ChevronDown size={16} aria-hidden />
      </button>
      <div id={panelId} className={`at-readmore__drawer${open ? " is-open" : ""}`} inert={!open}>
        <div className="at-readmore__drawer-inner">
          <div className="at-readmore__panel">
            <div className="at-readmore__topics" role="tablist" aria-label={`Topics about ${title}`}>
              {topics.map((topic) => (
                <button
                  key={topic.id}
                  type="button"
                  role="tab"
                  aria-selected={topic.id === activeTopic?.id}
                  onClick={() => setActive(topic.id)}
                >
                  {topic.label}
                </button>
              ))}
            </div>
            <div className="at-readmore__articles">
              {topics.map((topic) => (
                <article key={topic.id} className={topic.id === activeTopic?.id ? "is-active" : ""}>
                  <h3>{topic.title}</h3>
                  <p>{topic.body}</p>
                </article>
              ))}
            </div>
            {faqs.length > 0 && (
              <div className="at-readmore__faqs">
                <h3>Questions about this list</h3>
                {faqs.map((item) => {
                  const expanded = openFaq === item.question;
                  return (
                    <div key={item.question} className={`at-readmore__faq${expanded ? " is-open" : ""}`}>
                      <button
                        type="button"
                        aria-expanded={expanded}
                        onClick={() => setOpenFaq(expanded ? null : item.question)}
                      >
                        <span>{item.question}</span>
                        <ChevronDown size={16} aria-hidden />
                      </button>
                      {expanded && <p>{item.answer}</p>}
                    </div>
                  );
                })}
              </div>
            )}
            {related.length > 0 && (
              <div className="at-readmore__links">
                <h3>Related guides</h3>
                <ul>
                  {related.map((item) => (
                    <li key={item.key}>
                      <Link href={item.key.endsWith("/") ? item.key : `${item.key}/`}>
                        {item.heading || item.title || item.key}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
