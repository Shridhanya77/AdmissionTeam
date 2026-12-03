"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Loader2, Send, Star } from "lucide-react";
import { reviews, ApiError, type ReviewListItem, type SchoolRatingSummary } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import ReviewSummaryPanel from "./ReviewSummaryPanel";
import TurnstileWidget from "@/components/TurnstileWidget";

type Props = {
  schoolName: string;
  initialReviews: ReviewListItem[];
  initialSummary: SchoolRatingSummary | null;
} & (
  | { schoolId: string; collegeId?: never }
  | { collegeId: string; schoolId?: never }
);

type RatingCategory =
  | "academics_rating"
  | "facilities_rating"
  | "safety_rating"
  | "communication_rating";

function Stars({ value, size = 16 }: { value: number; size?: number }) {
  const rounded = Math.round(value);
  return (
    <span className="review-stars" aria-label={`${value} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          size={size}
          className={star <= rounded ? "review-stars__on" : "review-stars__off"}
          aria-hidden
        />
      ))}
    </span>
  );
}

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("en-IN", { year: "numeric", month: "short", day: "numeric" });
}

export default function SchoolReviews({
  schoolId,
  collegeId,
  schoolName,
  initialReviews,
  initialSummary,
}: Props) {
  const { status: authStatus } = useAuth();
  const [summary, setSummary] = useState<SchoolRatingSummary | null>(initialSummary);
  const [list, setList] = useState<ReviewListItem[]>(initialReviews);

  const [rating, setRating] = useState(5);
  const [reviewerRole, setReviewerRole] = useState<"PARENT" | "STUDENT" | "ALUMNI">("PARENT");
  const [categoryRatings, setCategoryRatings] = useState<
    Partial<Record<RatingCategory, number>>
  >({});
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    if (!collegeId) return;
    let cancelled = false;
    Promise.all([reviews.forCollege(collegeId), reviews.collegeSummary(collegeId)])
      .then(([page, nextSummary]) => {
        if (cancelled) return;
        setList(page.results);
        setSummary(nextSummary);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setLoadError(reason instanceof Error ? reason.message : "Reviews could not be loaded.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [collegeId]);

  const ratingCategories = [
    { field: "academics_rating", label: "Academics & teaching" },
    { field: "facilities_rating", label: "Facilities & campus" },
    { field: "safety_rating", label: "Safety & wellbeing" },
    { field: "communication_rating", label: "Communication & admissions" },
  ] as const;
  const ratedCategories = ratingCategories.filter(({ field }) => {
    const category = summary?.category_ratings?.[field];
    return category?.average != null && Boolean(category.count);
  });

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (rating < 1 || rating > 5) {
      setError("Please choose a rating between 1 and 5 stars.");
      return;
    }
    const reviewTarget = collegeId
      ? { college: collegeId }
      : schoolId
        ? { school: schoolId }
        : null;
    if (!reviewTarget) {
      setError("Choose a school or college before submitting a review.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await reviews.create({
        ...reviewTarget,
        rating,
        reviewer_role: reviewerRole,
        ...categoryRatings,
        title,
        body,
        cf_turnstile_token: turnstileToken,
      });
      setList((prev) => [created, ...prev]);
      setSubmitted(true);
      setTitle("");
      setBody("");
      setRating(5);
      setReviewerRole("PARENT");
      setCategoryRatings({});
    } catch (err) {
      if (err instanceof ApiError) {
        setError(
          err.status === 400
            ? "We couldn't submit your review. You may have already reviewed this institution."
            : err.message,
        );
      } else {
        setError("We couldn't submit your review right now. Please try again shortly.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <div className="reviews-showcase">
        {summary && (
          <ReviewSummaryPanel
            summary={{
              average_rating: summary.average_rating,
              review_count: summary.review_count,
              distribution: summary.distribution,
            }}
          />
        )}

        <div className="reviews-showcase__entries">
          {loadError && <p className="form-error" role="alert">{loadError}</p>}
          {list.length === 0 ? (
            <p className="empty-state"><Star size={16} /> Be the first to review {schoolName}.</p>
          ) : (
            <ul className="reviews-list">
              {list.map((review) => (
                <li key={review.review_id} className="review-card">
                  <div className="review-card__head">
                    <span className="review-card__avatar" aria-hidden="true">
                      {review.author_name.trim().charAt(0).toUpperCase() || "P"}
                    </span>
                    <span className="review-card__author">
                      <strong>{review.author_name}</strong>
                      <small>{formatDate(review.created_at)} · {review.reviewer_role.toLowerCase()} · {review.status === "APPROVED" ? "Approved review" : review.status === "PENDING" ? "Awaiting moderation" : "Not published"}</small>
                    </span>
                    {review.is_verified && <span className="review-card__verified"><CheckCircle2 size={13} /> Verified</span>}
                  </div>
                  <div className="review-card__rating">
                    <Stars value={review.rating} />
                    <strong>{review.rating.toFixed(1)} / 5</strong>
                  </div>
                  {review.title && <h3 className="review-card__title">{review.title}</h3>}
                  {review.body && <p className="review-card__body">{review.body}</p>}
                  {review.school_response?.trim() && (
                    <div className="review-card__response">
                      <strong>School response</strong>
                      <p>{review.school_response}</p>
                    </div>
                  )}
                  {review.status === "PENDING" && <p className="review-card__pending">Awaiting moderation</p>}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {ratedCategories.length > 0 && (
        <div className="reviews-category-ratings">
          {ratedCategories.map(({ field, label }) => {
            const category = summary?.category_ratings?.[field];
            return (
              <div className="reviews-category-ratings__item" key={field}>
                <span>{label}</span>
                <strong>{category?.average?.toFixed(1)} / 5</strong>
                <small>
                  {category?.count} rating{category?.count === 1 ? "" : "s"}
                </small>
              </div>
            );
          })}
        </div>
      )}

      <div className="review-form">
        <h3>Write a review</h3>
        {submitted ? (
          <div className="review-success" role="status">
            <CheckCircle2 size={16} /> Thanks! Your review has been submitted for moderation.
            <button className="detail-button" type="button" onClick={() => setSubmitted(false)}>
              Write another
            </button>
          </div>
        ) : authStatus === "authenticated" ? (
          <form onSubmit={onSubmit} noValidate>
            {error && <div className="form-error" role="alert">{error}</div>}
            <fieldset className="review-form__reviewer-role">
              <legend>I am a…</legend>
              {([
                ["PARENT", "Parent"],
                ["STUDENT", "Student (18+)"],
                ["ALUMNI", "Alumnus / alumna"],
              ] as const).map(([role, label]) => (
                <label
                  key={role}
                  className={reviewerRole === role ? "is-selected" : ""}
                >
                  <input
                    type="radio"
                    name="reviewer-role"
                    value={role}
                    checked={reviewerRole === role}
                    onChange={() => setReviewerRole(role)}
                    disabled={submitting}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </fieldset>
            <div className="review-form__rating" role="radiogroup" aria-label="Your rating">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  role="radio"
                  aria-checked={rating === star}
                  aria-label={`${star} star${star === 1 ? "" : "s"}`}
                  className={star <= rating ? "review-star-btn review-star-btn--on" : "review-star-btn"}
                  onClick={() => setRating(star)}
                  disabled={submitting}
                >
                  <Star size={22} aria-hidden />
                </button>
              ))}
            </div>
            <fieldset className="review-form__category-ratings">
              <legend>Rate specific areas (optional)</legend>
              {ratingCategories.map(({ field, label }) => (
                <label key={field}>
                  <span>{label}</span>
                  <select
                    value={categoryRatings[field] ?? ""}
                    onChange={(event) => {
                      const value = event.target.value;
                      setCategoryRatings((current) => {
                        const next = { ...current };
                        if (value) next[field] = Number(value);
                        else delete next[field];
                        return next;
                      });
                    }}
                    disabled={submitting}
                  >
                    <option value="">Not rated</option>
                    {[5, 4, 3, 2, 1].map((score) => (
                      <option value={score} key={score}>{score} out of 5</option>
                    ))}
                  </select>
                </label>
              ))}
            </fieldset>
            <label className="field">
              <span className="field__label">Title</span>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                disabled={submitting}
                maxLength={200}
                placeholder="A short summary"
              />
            </label>
            <label className="field">
              <span className="field__label">Your review</span>
              <textarea
                rows={4}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                disabled={submitting}
                placeholder="Share your experience with the admissions process, campus, and academics."
              />
            </label>
            <TurnstileWidget onToken={setTurnstileToken} />
            <button type="submit" className="primary-button" disabled={submitting}>
              {submitting ? (
                <><Loader2 size={16} className="spin" /> Submitting…</>
              ) : (
                <><Send size={16} /> Submit review</>
              )}
            </button>
          </form>
        ) : (
          <p className="review-form__signin">
            <Link href="/login">Log in</Link> to share your experience with other parents.
          </p>
        )}
      </div>
    </>
  );
}
