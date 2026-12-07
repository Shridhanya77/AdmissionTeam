"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeftRight,
  Bookmark,
  Building2,
  Check,
  GraduationCap,
  MapPin,
  Star,
  Trash2,
  X,
} from "lucide-react";
import {
  apiErrorMessage,
  colleges,
  schoolDetailToListItem,
  schools,
  type CollegeDetail,
  type SchoolDetail,
  type SchoolListItem,
} from "@/lib/api";
import { useInstitutionShortlist } from "@/lib/institution-shortlist";
import { useSearchExperience, MAX_COMPARED_INSTITUTIONS } from "@/lib/search-experience";
import { useToast } from "@/components/ui/Toast";
import { collegeProfilePath } from "@/lib/college-urls";
import { schoolListPath } from "@/lib/school-urls";

type DetailsState = {
  loading: boolean;
  error?: string;
  school?: SchoolDetail;
  schoolSummary?: SchoolListItem;
  college?: CollegeDetail;
};

function itemKey(type: "school" | "college", id: string) {
  return `${type}:${id}`;
}

function formatAmount(value?: string | null) {
  if (!value) return "Not Available";
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount <= 0) return "Not Available";
  return `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(amount)}`;
}

function schoolHref(item: ReturnType<typeof useInstitutionShortlist>["items"][number]) {
  return schoolListPath({
    country_slug: item.country_slug,
    state_slug: item.state_slug,
    city_slug: item.city_slug,
    location_slug: item.location_slug,
    slug: item.slug,
    school_types_detail: item.school_types_detail,
    school_name: item.institution_name,
  });
}

export default function ShortlistPanel({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { items, loading, error, remove, clear } = useInstitutionShortlist();
  const {
    comparedSchools,
    comparedColleges,
    toggleSchool,
    toggleCollege,
  } = useSearchExperience();
  const { toast } = useToast();
  const [details, setDetails] = useState<Record<string, DetailsState>>({});
  const [busyKey, setBusyKey] = useState<string | null>(null);

  const comparisonCount = comparedSchools.length + comparedColleges.length;
  const selectedKeys = useMemo(() => new Set([
    ...comparedSchools.map((item) => itemKey("school", item.school_id)),
    ...comparedColleges.map((item) => itemKey("college", item.college_id)),
  ]), [comparedSchools, comparedColleges]);

  useEffect(() => {
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [open, onClose]);

  useEffect(() => {
    if (!open || items.length === 0) {
      setDetails({});
      return;
    }

    let active = true;
    const placeholders = Object.fromEntries(items.map((item) => [
      itemKey(item.institution_type, item.institution_id),
      { loading: true } satisfies DetailsState,
    ]));
    setDetails(placeholders);

    void Promise.all(items.map(async (item) => {
      const key = itemKey(item.institution_type, item.institution_id);
      try {
        if (item.institution_type === "school") {
          const [detail, summaryPage] = await Promise.all([
            item.slug ? schools.bySlug(item.slug) : schools.retrieve(item.institution_id),
            schools.list({ search: item.institution_name, page_size: 100, status: true })
              .catch(() => null),
          ]);
          const schoolSummary = summaryPage?.results.find(
            (row) => row.school_id === item.institution_id,
          );
          return [key, { loading: false, school: detail, schoolSummary }] as const;
        }
        const detail = await colleges.bySlug(item.slug);
        return [key, { loading: false, college: detail }] as const;
      } catch (reason) {
        return [key, { loading: false, error: apiErrorMessage(reason) }] as const;
      }
    })).then((rows) => {
      if (active) setDetails(Object.fromEntries(rows));
    });

    return () => {
      active = false;
    };
  }, [open, items]);

  async function removeItem(item: (typeof items)[number]) {
    const key = itemKey(item.institution_type, item.institution_id);
    setBusyKey(key);
    try {
      await remove(item.institution_type, item.institution_id);
    } catch (reason) {
      toast(apiErrorMessage(reason), "danger");
    } finally {
      setBusyKey(null);
    }
  }

  async function clearAll() {
    try {
      await clear();
    } catch (reason) {
      toast(apiErrorMessage(reason), "danger");
    }
  }

  function addToCompare(item: (typeof items)[number]) {
    const key = itemKey(item.institution_type, item.institution_id);
    if (selectedKeys.has(key)) return;
    if (comparisonCount >= MAX_COMPARED_INSTITUTIONS) {
      toast(`Compare up to ${MAX_COMPARED_INSTITUTIONS} institutions at a time.`, "warn");
      return;
    }
    const detail = details[key];
    if (item.institution_type === "school" && detail?.school) {
      toggleSchool(schoolDetailToListItem(detail.school));
      toast(`${item.institution_name} added to comparison.`, "success");
    } else if (item.institution_type === "college" && detail?.college) {
      toggleCollege(detail.college);
      toast(`${item.institution_name} added to comparison.`, "success");
    } else {
      toast("Institution details are still loading. Please try again.", "warn");
    }
  }

  if (!open) return null;

  return (
    <div
      className="at-shortlist-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <aside
        id="at-shortlist-panel"
        className="at-shortlist-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="at-shortlist-title"
        aria-busy={loading}
      >
        <header className="at-shortlist-panel__header">
          <div>
            <p className="at-shortlist-panel__eyebrow"><Bookmark size={14} /> Your saved institutions</p>
            <h2 id="at-shortlist-title">My Shortlist</h2>
            <p>{items.length} saved institution{items.length === 1 ? "" : "s"}</p>
          </div>
          <button type="button" className="at-shortlist-panel__close" onClick={onClose} aria-label="Close shortlist">
            <X size={20} />
          </button>
        </header>

        {error && <p className="at-shortlist-panel__error" role="alert">{error}</p>}
        {loading && <p className="at-shortlist-panel__status" role="status">Loading your saved institutions…</p>}
        {!loading && items.length === 0 && (
          <div className="at-shortlist-empty">
            <span><Bookmark size={24} /></span>
            <h3>Your shortlist is ready to grow</h3>
            <p>Save schools and colleges you like to keep your options together.</p>
            <div>
              <Link href="/schools/" onClick={onClose}>Explore schools</Link>
              <Link href="/colleges/" onClick={onClose}>Explore colleges</Link>
            </div>
          </div>
        )}

        {items.length > 0 && (
          <>
            <div className="at-shortlist-panel__actions">
              <Link href="/compare/" onClick={onClose}>
                <ArrowLeftRight size={16} /> Compare selected
              </Link>
              <button type="button" onClick={() => void clearAll()} disabled={Boolean(busyKey)}>
                <Trash2 size={15} /> Clear shortlist
              </button>
            </div>
            <div className="at-shortlist-panel__list">
              {items.map((item) => {
                const key = itemKey(item.institution_type, item.institution_id);
                const detail = details[key];
                const school = detail?.school;
                const college = detail?.college;
                const image = item.institution_type === "school"
                  ? school?.school_image_url || item.cover_image_url || item.logo_url
                  : college?.cover_image_url || college?.photos[0]?.image_url || item.cover_image_url;
                const logo = item.institution_type === "school"
                  ? school?.school_logo_url || item.logo_url
                  : college?.logo_url || item.logo_url;
                const rating = detail?.schoolSummary?.average_rating
                  ?? school?.average_rating
                  ?? college?.average_rating
                  ?? item.average_rating;
                const reviewCount = detail?.schoolSummary?.review_count
                  ?? school?.review_count
                  ?? college?.review_count
                  ?? item.review_count;
                const collegeFees = college?.programs
                  .map((program) => Number(program.annual_tuition_fee))
                  .filter((amount) => Number.isFinite(amount) && amount > 0) ?? [];
                const fee = item.institution_type === "school"
                  ? formatAmount(detail?.schoolSummary?.annual_fee ?? item.annual_fee)
                  : collegeFees.length
                    ? `${formatAmount(String(Math.min(...collegeFees)))}${Math.min(...collegeFees) !== Math.max(...collegeFees) ? ` – ${formatAmount(String(Math.max(...collegeFees)))}` : ""} / year`
                    : "Not Available";
                const href = item.institution_type === "school"
                  ? schoolHref(item)
                  : collegeProfilePath({
                    slug: item.slug,
                    state_slug: college?.state_slug ?? item.state_slug,
                    city_slug: college?.city_slug ?? item.city_slug,
                  });
                const typeLabel = item.institution_type === "school"
                  ? "School"
                  : item.categories.length
                    ? `${item.categories.map((category) => category === "ENGINEERING" ? "Engineering" : "Management").join(" · ")} College`
                    : "College";
                const compared = selectedKeys.has(key);

                return (
                  <article className="at-shortlist-card" key={key}>
                    <Link className="at-shortlist-card__cover" href={href} onClick={onClose}>
                      {image ? (
                        <Image src={image} alt="" fill sizes="(max-width: 700px) 90vw, 360px" unoptimized />
                      ) : (
                        <span><Building2 size={24} /></span>
                      )}
                    </Link>
                    <div className="at-shortlist-card__content">
                      <div className="at-shortlist-card__identity">
                        <span className="at-shortlist-card__logo">
                          {logo ? <Image src={logo} alt="" width={38} height={38} unoptimized /> : <GraduationCap size={19} />}
                        </span>
                        <div>
                          <span className="at-shortlist-card__type">{typeLabel}</span>
                          <h3><Link href={href} onClick={onClose}>{item.institution_name}</Link></h3>
                        </div>
                      </div>
                      <p className="at-shortlist-card__location">
                        <MapPin size={14} />
                        {[item.city_name, item.state_name].filter(Boolean).join(", ") || "Not Available"}
                      </p>
                      <div className="at-shortlist-card__facts">
                        <span><Star size={14} /> {rating == null ? "Not Available" : `${rating.toFixed(1)}${reviewCount ? ` · ${reviewCount} reviews` : ""}`}</span>
                        <span>Annual fees: {detail?.loading ? "Loading…" : fee}</span>
                      </div>
                      {detail?.error && <p className="at-shortlist-card__error" role="status">Profile details could not be loaded: {detail.error}</p>}
                      <div className="at-shortlist-card__actions">
                        <Link href={href} onClick={onClose}>View details</Link>
                        <button
                          type="button"
                          onClick={() => addToCompare(item)}
                          disabled={compared || detail?.loading || busyKey === key}
                        >
                          {compared ? <><Check size={14} /> In compare</> : <><ArrowLeftRight size={14} /> Add to Compare</>}
                        </button>
                        <button
                          className="at-shortlist-card__remove"
                          type="button"
                          onClick={() => void removeItem(item)}
                          disabled={busyKey === key}
                          aria-label={`Remove ${item.institution_name} from shortlist`}
                        >
                          <Trash2 size={14} /> {busyKey === key ? "Removing…" : "Remove"}
                        </button>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          </>
        )}
      </aside>
    </div>
  );
}
