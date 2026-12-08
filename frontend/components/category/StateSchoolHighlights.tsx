"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { apiErrorMessage, schools, type SchoolListItem } from "@/lib/api";
import { schoolListPath, schoolStateDirectoryPath } from "@/lib/school-urls";

type BoardGroup = {
  boardId: string | null;
  boardName: string;
  schools: SchoolListItem[];
};

export default function StateSchoolHighlights({
  stateId,
  stateName,
  stateSlug,
}: {
  stateId: string;
  stateName: string;
  stateSlug: string;
}) {
  const [rows, setRows] = useState<SchoolListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    setRows([]);
    schools.popular({
      state: stateId,
      home_category: "boarding-schools",
      institution_category: "BOARDING_SCHOOL",
      page_size: 24,
    })
      .then((items) => {
        if (!cancelled) setRows(items);
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setError(apiErrorMessage(cause));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [stateId]);

  const boardGroups = useMemo(() => {
    const groups = new Map<string, BoardGroup>();
    for (const school of rows) {
      const schoolBoards = school.boards_detail?.length
        ? school.boards_detail.map((board) => ({
            boardId: board.board_id,
            boardName: board.board_name,
          }))
        : school.board_name
          ? [{ boardId: school.board_id, boardName: school.board_name }]
          : [];
      for (const board of schoolBoards) {
        const key = board.boardId || board.boardName;
        const group = groups.get(key) ?? { ...board, schools: [] };
        group.schools.push(school);
        groups.set(key, group);
      }
    }
    return [...groups.values()]
      .sort((a, b) => b.schools.length - a.schools.length || a.boardName.localeCompare(b.boardName))
      .slice(0, 4);
  }, [rows]);

  const allSchoolsPath = schoolStateDirectoryPath(stateSlug);

  return (
    <section className="at-state-highlights" aria-labelledby="state-school-highlights-title">
      <div className="at-state-highlights__heading">
        <p>State school guide</p>
        <h2 id="state-school-highlights-title">Popular boarding schools in {stateName}</h2>
        <span>Explore popular schools by education board, then browse the full state directory.</span>
      </div>

      {loading && <p className="at-state-highlights__status">Loading popular schools…</p>}
      {error && <p className="at-state-highlights__status" role="status">{error}</p>}
      {!loading && !error && rows.length === 0 && (
        <p className="at-state-highlights__status">
          No popular boarding schools are available for {stateName} yet.
        </p>
      )}

      {boardGroups.length > 0 && (
        <div className="at-state-highlights__grid">
          {boardGroups.map(({ boardId, boardName, schools: boardSchools }) => (
            <section className="at-state-highlights__board" key={boardId || boardName}>
              <h3>
                {boardId
                  ? <Link href={`${allSchoolsPath}?board=${encodeURIComponent(boardId)}`}>{boardName} schools</Link>
                  : `${boardName} schools`}
              </h3>
              <ul>
                {boardSchools.slice(0, 4).map((school) => (
                  <li key={`${boardId || boardName}-${school.school_id}`}>
                    <Link href={schoolListPath(school)}>
                      <strong>{school.school_name}</strong>
                      <span>{[school.city_name, school.state_name].filter(Boolean).join(", ")}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      {!loading && !error && rows.length > 0 && boardGroups.length === 0 && (
        <div className="at-state-highlights__grid">
          <section className="at-state-highlights__board">
            <h3>Popular schools</h3>
            <ul>
              {rows.slice(0, 6).map((school) => (
                <li key={school.school_id}>
                  <Link href={schoolListPath(school)}>
                    <strong>{school.school_name}</strong>
                    <span>{[school.city_name, school.state_name].filter(Boolean).join(", ")}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}

      <Link className="at-state-highlights__all" href={allSchoolsPath}>
        Browse all boarding schools in {stateName}
      </Link>
    </section>
  );
}
