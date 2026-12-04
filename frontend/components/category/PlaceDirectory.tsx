"use client";

import CategoryListing from "@/components/category/CategoryListing";

export default function PlaceDirectory({
  title,
  intro,
  stateId = "",
  cityId = "",
  boardId = "",
  query = "",
}: {
  title: string;
  intro: string;
  stateId?: string;
  cityId?: string;
  boardId?: string;
  query?: string;
}) {
  return (
    <CategoryListing
      category="BOARDING_SCHOOL"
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