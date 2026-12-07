"use client";

import { useState } from "react";
import { Bookmark, Check } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import type { CollegeDetail, CollegeListItem } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { collegeShortlistInstitution, useInstitutionShortlist } from "@/lib/institution-shortlist";
import { useToast } from "@/components/ui/Toast";

export default function CollegeShortlistButton({
  institution,
  className,
  label = "Save",
  labelWhenSaved = label,
}: {
  institution: CollegeListItem | CollegeDetail;
  className?: string;
  label?: string;
  labelWhenSaved?: string;
}) {
  const { toast } = useToast();
  const { status, user } = useAuth();
  const { add, has, hydrated, remove } = useInstitutionShortlist();
  const [busy, setBusy] = useState(false);
  const saved = has("college", institution.college_id);

  async function toggle() {
    if (status === "authenticated" && user?.role !== "PARENT") {
      toast("Sign in with a parent account to save colleges.", "warn");
      return;
    }
    setBusy(true);
    try {
      if (saved) {
        await remove("college", institution.college_id);
        toast(`${institution.college_name} removed from your shortlist.`, "info");
      } else {
        await add(collegeShortlistInstitution(institution));
        toast(`${institution.college_name} saved to your shortlist.`, "success");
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
      aria-label={saved ? `Remove ${institution.college_name} from shortlist` : `Save ${institution.college_name} to shortlist`}
    >
      {saved ? <Check size={15} aria-hidden /> : <Bookmark size={15} aria-hidden />}
      {saved ? labelWhenSaved : label}
    </button>
  );
}
