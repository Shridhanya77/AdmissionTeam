"use client";

import { useState } from "react";
import { Bookmark, Check } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import type { SchoolDetail, SchoolListItem } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { schoolShortlistInstitution, useInstitutionShortlist } from "@/lib/institution-shortlist";
import { useToast } from "@/components/ui/Toast";

export default function SchoolShortlistButton({
  school,
  className,
  label = "Save",
  labelWhenSaved = label,
}: {
  school: SchoolListItem | SchoolDetail;
  className: string;
  label?: string;
  labelWhenSaved?: string;
}) {
  const { toast } = useToast();
  const { status, user } = useAuth();
  const { add, has, hydrated, remove } = useInstitutionShortlist();
  const [busy, setBusy] = useState(false);
  const saved = has("school", school.school_id);

  async function toggle() {
    if (status === "authenticated" && user?.role !== "PARENT") {
      toast("Sign in with a parent account to save schools.", "warn");
      return;
    }
    setBusy(true);
    try {
      if (saved) {
        await remove("school", school.school_id);
        toast(`${school.school_name} removed from your shortlist.`, "info");
      } else {
        await add(schoolShortlistInstitution(school));
        toast(`${school.school_name} saved to your shortlist.`, "success");
      }
    } catch (reason) {
      toast(apiErrorMessage(reason), "danger");
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      className={className}
      type="button"
      onClick={() => void toggle()}
      disabled={busy || !hydrated}
      aria-pressed={saved}
      aria-label={saved ? `Remove ${school.school_name} from shortlist` : `Save ${school.school_name} to shortlist`}
    >
      {saved ? <Check size={15} aria-hidden /> : <Bookmark size={15} aria-hidden />}
      {saved ? labelWhenSaved : label}
    </button>
  );
}
