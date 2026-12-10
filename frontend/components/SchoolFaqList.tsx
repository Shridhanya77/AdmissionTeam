"use client";

import { useState } from "react";
import { ChevronDown, CircleHelp } from "lucide-react";

export default function SchoolFaqList({
  schoolName,
  city,
  items,
  description,
  eyebrow,
  heading,
  variant = "default",
  contactEmail,
}: {
  schoolName: string;
  city: string;
  items: { question: string; answer: string }[];
  description?: string;
  eyebrow?: string;
  heading?: string;
  variant?: "default" | "home";
  contactEmail?: string;
}) {
  const [openIndex, setOpenIndex] = useState(0);
  const faqItems = items.length > 0
    ? items
    : [
        {
          question: `What information is available about ${schoolName}?`,
          answer: `This page shows the information currently published for ${schoolName}. Details can vary by institution and may be updated over time.`,
        },
        {
          question: `How can I compare institutions in ${city}?`,
          answer: `Review the published profiles and details for institutions in ${city}, then contact an institution directly to confirm current admissions information.`,
        },
      ];

  return (
    <article className={`detail-panel school-faq${variant === "home" ? " school-faq--home" : ""}`} id="faq">
      {variant === "home" ? (
        <div className="school-faq__home-intro">
          <span>{eyebrow || "FAQ"}</span>
          <h2>{heading || "Any questions?"}</h2>
          <p>{description ?? `Common questions about ${schoolName} in ${city}.`}</p>
          {contactEmail && (
            <p className="school-faq__home-contact">
              Can&apos;t find what you&apos;re looking for? Reach us at
              <a href={`mailto:${contactEmail}`}>{contactEmail}</a>.
            </p>
          )}
        </div>
      ) : (
        <div className="detail-panel__heading">
          <span className="detail-panel__icon"><CircleHelp size={18} /></span>
          <div>
            <h2>Frequently asked questions about {schoolName}</h2>
            <p>{description ?? `Common questions about ${schoolName} in ${city}.`}</p>
          </div>
        </div>
      )}
      <div className="faq-list school-faq__questions">
        {faqItems.map((item, index) => {
          const open = openIndex === index;
          return (
            <div className={`faq-item ${open ? "faq-item--open" : ""}`} key={item.question}>
              <button
                type="button"
                className="faq-question"
                aria-expanded={open}
                aria-controls={`school-faq-answer-${index}`}
                onClick={() => setOpenIndex(open ? -1 : index)}
              >
                <span>{item.question}</span>
                {variant === "home" ? (
                  <ChevronDown className="school-faq__chevron" size={18} aria-hidden="true" />
                ) : (
                  <span className="faq-toggle">{open ? "−" : "+"}</span>
                )}
              </button>
              <p className="faq-answer" id={`school-faq-answer-${index}`} hidden={!open}>{item.answer}</p>
            </div>
          );
        })}
      </div>
    </article>
  );
}
