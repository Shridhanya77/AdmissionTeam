"use client";

import CategoryListing from "@/components/category/CategoryListing";

export default function PlaceDirectory({
  title,
  intro,
  stateId = "",
  cityId = "",
  boardId = "",
  query = "",
  contactCategory = "BOARDING_SCHOOL",
}: {
  title: string;
  intro: string;
  stateId?: string;
  cityId?: string;
  boardId?: string;
  query?: string;
  contactCategory?: "BOARDING_SCHOOL" | "DAY_SCHOOL";
}) {
  return (
    <CategoryListing
      category="BOARDING_SCHOOL"
      contactCategory={contactCategory}
      title={title}
      intro={intro}
      emptyLabel="No verified boarding schools are published for this search yet."
      image="/branding/category-boarding.jpg"
      filters={{ gender: true, board: true, classes: true, boarding: true, fees: true }}
      presetStateId={stateId}
      presetCityId={cityId}
      presetBoardId={boardId}
      presetQuery={query}
      lockPlace={Boolean(stateId || cityId)}
    />
  );
}