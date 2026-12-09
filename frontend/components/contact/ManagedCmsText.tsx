"use client";

import { createElement } from "react";
import { useCmsConfig } from "@/components/CmsConfigProvider";

type Props = {
  fieldKey: string;
  fallback: string;
  as?: "span" | "p" | "h1" | "h2" | "h3" | "small";
  className?: string;
  id?: string;
  name?: string;
  state?: string;
};

export default function ManagedCmsText({
  fieldKey,
  fallback,
  as = "span",
  className,
  id,
  name = "",
  state = "",
}: Props) {
  const cms = useCmsConfig();
  const value = cms?.content?.find((field) => field.key === fieldKey)?.value || fallback;
  const text = value.replace(/\{name\}/g, name).replace(/\{state\}/g, state);
  return createElement(as, { className, id }, text);
}
