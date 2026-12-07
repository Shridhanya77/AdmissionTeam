"use client";

import { useState } from "react";
import { ChevronDown, CircleHelp } from "lucide-react";

export default function SchoolFaqList({
  schoolName,
  city,
  items,
  description,
  variant = "default",
  contactEmail,
}: {
  schoolName: string;
  city: string;
  items: { question: string; answer: string }[];
  description?: string;
  variant?: "default" | "home";
  contactEmail?: string;
}) {
  const [openIndex, setOpenIndex] = useState(0);

  return (
    <article className={`detail-panel school-faq${variant === "home" ? " school-faq--home" : ""}`} id="faq">
      {variant === "home" ? (
        <div className="school-faq__home-intro">
          <span>FAQ</span>
          <h2>Any questions?</h2>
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
            <h2>Frequently asked questions</h2>
            <p>{description ?? `Common questions about ${schoolName} in ${city}.`}</p>
          </div>
        </div>
      )}
      <div className="faq-list school-faq__questions">
        {items.map((item, index) => {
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
