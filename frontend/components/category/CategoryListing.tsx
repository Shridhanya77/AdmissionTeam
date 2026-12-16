"use client";

import Link from "next/link";
import Image from "next/image";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { LayoutGrid, List, MapPin } from "lucide-react";
import DirectoryMapPreview from "@/components/category/DirectoryMapPreview";
import SchoolShortlistButton from "@/components/SchoolShortlistButton";
import { useToast } from "@/components/ui/Toast";
import DirectoryLoadMore from "@/components/category/DirectoryLoadMore";
import {
  apiErrorMessage,
  fetchAllPages,
  fees as feeApi,
  colleges,
  geography,
  schools,
} from "@/lib/api";
import type {
  AcademicYearListItem,
  BoardListItem,
  CityListItem,
  GradeListItem,
  CollegeListItem,
  SchoolListItem,
  SchoolFAQListItem,
  SchoolTypeListItem,
  StateListItem,
} from "@/lib/api";
import SchoolFaqList from "@/components/SchoolFaqList";
import ListingGuide from "@/components/ListingGuide";
import type { SeoGuideFaq } from "@/components/SeoGuide";
import { boardListingPath, schoolDirectoryFilteredPath, schoolEnquiryPath, schoolListPath } from "@/lib/school-urls";
import { collegeProfilePath } from "@/lib/college-urls";
import { MAX_COMPARED_SCHOOLS, useSearchExperience } from "@/lib/search-experience";
import { publicSchoolImageUrl } from "@/lib/school-media";
import { toSeoSlug } from "@/lib/seo-slugs";
import { usePageCategory } from "@/components/contact/CategoryContact";
import { useCmsConfig } from "@/components/CmsConfigProvider";

export type InstitutionCategory = "BOARDING_SCHOOL" | "MANAGEMENT_COLLEGE" | "ENGINEERING_COLLEGE";

type DegreeOption = { value: string; label: string };

type ListingFilters = {
  gender?: boolean;
  board?: boolean;
  classes?: boolean;
  boarding?: boolean;
  degrees?: DegreeOption[];
  specializationLabel?: string;
  exam?: boolean;
  accreditation?: boolean;
  fees?: boolean;
};

export type CategoryListingProps = {
  category: InstitutionCategory;
  title: string;
  intro: string;
  emptyLabel: string;
  image: string;
  filters: ListingFilters;
  presetStateId?: string;
  presetCityId?: string;
  presetBoardId?: string;
  presetGradeId?: string;
  presetSchoolTypeId?: string;
  presetQuery?: string;
  presetFilters?: Partial<AppliedFilters>;
  lockPlace?: boolean;
  preservePath?: boolean;
  contactCategory?: "BOARDING_SCHOOL" | "ENGINEERING_COLLEGE" | "MANAGEMENT_COLLEGE";
  seoGuide?: {
    heading?: string;
    intro?: string;
    body?: string;
    faqs?: SeoGuideFaq[];
  };
};

type AppliedFilters = {
  countryId: string;
  stateId: string;
  cityId: string;
  locationId: string;
  gender: "" | "COED" | "BOYS" | "GIRLS";
  boardId: string;
  gradeId: string;
  schoolTypeId: string;
  degreeType: string;
  specialization: string;
  entranceExam: string;
  accreditation: string;
  minFee: string;
  maxFee: string;
  academicYearCode: string;
  query: string;
  ordering: "school_name" | "-school_name" | "annual_fee" | "-annual_fee" | "average_rating" | "-average_rating" | "-review_count" | "-is_featured" | "established_year" | "-established_year" | "-created_at";
  page: number;
};

const ACCREDITATION = [
  { value: "AICTE", label: "AICTE" },
  { value: "UGC", label: "UGC" },
  { value: "NAAC", label: "NAAC" },
  { value: "NBA", label: "NBA" },
  { value: "NIRF", label: "NIRF" },
  { value: "UNIVERSITY", label: "University" },
];

function readApplied(params: { get(name: string): string | null }): AppliedFilters {
  const gender = params.get("gender");
  const ordering = params.get("sort");
  return {
    countryId: params.get("country") || "",
    stateId: params.get("state") || "",
    cityId: params.get("city") || "",
    locationId: params.get("location") || "",
    gender: gender === "COED" || gender === "BOYS" || gender === "GIRLS" ? gender : "",
    boardId: params.get("board") || "",
    gradeId: params.get("grade") || "",
    schoolTypeId: params.get("boarding") || "",
    degreeType: params.get("degree") || "",
    specialization: params.get("specialization") || "",
    entranceExam: params.get("exam") || "",
    accreditation: params.get("accreditation") || "",
    minFee: params.get("min_fee") || "",
    maxFee: params.get("max_fee") || "",
    academicYearCode: params.get("academic_year") || "",
    query: (params.get("q") || "").trim(),
    ordering: ordering === "-school_name" || ordering === "annual_fee" || ordering === "-annual_fee" || ordering === "average_rating" || ordering === "-average_rating" || ordering === "-review_count" || ordering === "-is_featured" || ordering === "established_year" || ordering === "-established_year" || ordering === "-created_at"
      ? ordering
      : "school_name",
    page: 1,
  };
}

function feeAmount(value: string | null | undefined) {
  if (!value) return null;
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount <= 0) return null;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amount);
}

function stateInstitutionCount(state: StateListItem, category: InstitutionCategory) {
  if (category === "BOARDING_SCHOOL") return state.boarding_schools_count ?? 0;
  if (category === "ENGINEERING_COLLEGE") return state.engineering_colleges_count ?? 0;
  return state.management_colleges_count ?? 0;
}

function cityInstitutionCount(city: CityListItem, category: InstitutionCategory) {
  if (category === "BOARDING_SCHOOL") return city.boarding_schools_count ?? 0;
  if (category === "ENGINEERING_COLLEGE") return city.engineering_colleges_count ?? 0;
  return city.management_colleges_count ?? 0;
}

export default function CategoryListing({
  category,
  title,
  intro,
  emptyLabel,
  image,
  filters,
  presetStateId = "",
  presetCityId = "",
  presetBoardId = "",
  presetGradeId = "",
  presetSchoolTypeId = "",
  presetQuery = "",
  presetFilters,
  lockPlace = false,
  preservePath = false,
  contactCategory,
  seoGuide,
}: CategoryListingProps) {
  usePageCategory(contactCategory ?? category);
  const cms = useCmsConfig();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const initial = useMemo(() => {
    const applied = readApplied(searchParams);
    if (preservePath) {
      const queryFilters = readApplied(searchParams);
      Object.assign(applied, presetFilters);
      const filterKeys: Array<[string, keyof AppliedFilters]> = [
        ["country", "countryId"],
        ["state", "stateId"],
        ["city", "cityId"],
        ["location", "locationId"],
        ["gender", "gender"],
        ["board", "boardId"],
        ["grade", "gradeId"],
        ["boarding", "schoolTypeId"],
        ["degree", "degreeType"],
        ["specialization", "specialization"],
        ["exam", "entranceExam"],
        ["accreditation", "accreditation"],
        ["min_fee", "minFee"],
        ["max_fee", "maxFee"],
        ["academic_year", "academicYearCode"],
        ["q", "query"],
        ["sort", "ordering"],
      ];
      filterKeys.forEach(([param, key]) => {
        if (searchParams.has(param)) Object.assign(applied, { [key]: queryFilters[key] });
      });
    } else {
      Object.assign(applied, presetFilters);
    }
    if (presetStateId && !applied.stateId) applied.stateId = presetStateId;
    if (presetCityId && !applied.cityId) applied.cityId = presetCityId;
    if (presetBoardId && !applied.boardId) applied.boardId = presetBoardId;
    if (presetGradeId && !applied.gradeId) applied.gradeId = presetGradeId;
    if (presetSchoolTypeId && !applied.schoolTypeId) applied.schoolTypeId = presetSchoolTypeId;
    if (presetQuery && !applied.query) applied.query = presetQuery;
    return applied;
  }, [searchParams, presetStateId, presetCityId, presetBoardId, presetGradeId, presetSchoolTypeId, presetQuery, presetFilters, preservePath]);
  const [applied, setApplied] = useState(initial);
  const [query, setQuery] = useState(initial.query);
  const [specialization, setSpecialization] = useState(initial.specialization);
  const [entranceExam, setEntranceExam] = useState(initial.entranceExam);
  const [minFee, setMinFee] = useState(initial.minFee);
  const [maxFee, setMaxFee] = useState(initial.maxFee);
  const [view, setView] = useState<"grid" | "list">("list");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [sidebarScrolled, setSidebarScrolled] = useState(false);
  const [states, setStates] = useState<StateListItem[]>([]);
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [boards, setBoards] = useState<BoardListItem[]>([]);
  const [grades, setGrades] = useState<GradeListItem[]>([]);
  const [schoolTypes, setSchoolTypes] = useState<SchoolTypeListItem[]>([]);
  const [academicYears, setAcademicYears] = useState<AcademicYearListItem[]>([]);
  const [rows, setRows] = useState<SchoolListItem[]>([]);
  const [featuredSchools, setFeaturedSchools] = useState<SchoolListItem[]>([]);
  const [featuredColleges, setFeaturedColleges] = useState<CollegeListItem[]>([]);
  const [featuredError, setFeaturedError] = useState("");
  const [nextPage, setNextPage] = useState(2);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState("");
  const [directoryFaqs, setDirectoryFaqs] = useState<SchoolFAQListItem[]>([]);
  const [directoryFaqError, setDirectoryFaqError] = useState("");
  const [total, setTotal] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const wroteUrl = useRef(false);
  const [loadedListKey, setLoadedListKey] = useState("");
  const listQueryKey = JSON.stringify({ category, applied });
  const listQueryKeyRef = useRef(listQueryKey);
  listQueryKeyRef.current = listQueryKey;

  useEffect(() => {
    setApplied(initial);
    setQuery(initial.query);
    setSpecialization(initial.specialization);
    setEntranceExam(initial.entranceExam);
    setMinFee(initial.minFee);
    setMaxFee(initial.maxFee);
  }, [initial]);

  useEffect(() => {
    let active = true;
    setFeaturedError("");
    const place = {
      country: applied.countryId || undefined,
      state: applied.stateId || undefined,
      city: applied.cityId || undefined,
    };
    if (category === "BOARDING_SCHOOL") {
      schools.list({
        institution_category: "BOARDING_SCHOOL",
        is_featured: true,
        status: true,
        ...place,
        board: applied.boardId || undefined,
        gender: applied.gender || undefined,
        ordering: "-average_rating",
        page_size: 8,
      })
        .then((response) => {
          if (!active) return;
          setFeaturedColleges([]);
          setFeaturedSchools(response.results.filter((school) => school.is_featured && (!school.institution_category || school.institution_category === "BOARDING_SCHOOL")));
        })
        .catch((reason: unknown) => {
          if (!active) return;
          setFeaturedSchools([]);
          setFeaturedError(reason instanceof Error ? reason.message : "Could not load featured schools.");
        });
    } else {
      const collegeCategory = category === "ENGINEERING_COLLEGE" ? "ENGINEERING" : "MANAGEMENT";
      colleges.list({
        category: collegeCategory,
        is_featured: true,
        ...place,
        ordering: "-average_rating",
        page_size: 8,
      })
        .then((response) => {
          if (!active) return;
          setFeaturedSchools([]);
          setFeaturedColleges(response.results.filter((college) => college.is_featured && college.categories.includes(collegeCategory)));
        })
        .catch((reason: unknown) => {
          if (!active) return;
          setFeaturedColleges([]);
          setFeaturedError(reason instanceof Error ? reason.message : "Could not load featured colleges.");
        });
    }
    return () => {
      active = false;
    };
  }, [applied.boardId, applied.cityId, applied.countryId, applied.gender, applied.stateId, category]);

  useEffect(() => {
    const updateScrollState = () => setSidebarScrolled(window.scrollY > 180);
    updateScrollState();
    window.addEventListener("scroll", updateScrollState, { passive: true });
    return () => window.removeEventListener("scroll", updateScrollState);
  }, []);

  useEffect(() => {
    if (!wroteUrl.current) {
      wroteUrl.current = true;
      if (searchParams.has("page")) {
        const params = new URLSearchParams(searchParams.toString());
        params.delete("page");
        const query = params.toString();
        router.replace(`${pathname}${query ? `?${query}` : ""}`, { scroll: false });
      }
      return;
    }
    if (lockPlace || preservePath) {
      const params = new URLSearchParams();
      if (preservePath && applied.stateId) params.set("state", applied.stateId);
      if (preservePath && applied.cityId) params.set("city", applied.cityId);
      if (preservePath && applied.countryId) params.set("country", applied.countryId);
      if (preservePath && applied.locationId) params.set("location", applied.locationId);
      if (applied.gender) params.set("gender", applied.gender);
      if (applied.boardId) params.set("board", applied.boardId);
      if (applied.gradeId) params.set("grade", applied.gradeId);
      if (applied.schoolTypeId) params.set("boarding", applied.schoolTypeId);
      if (applied.degreeType) params.set("degree", applied.degreeType);
      if (applied.specialization) params.set("specialization", applied.specialization);
      if (applied.entranceExam) params.set("exam", applied.entranceExam);
      if (applied.accreditation) params.set("accreditation", applied.accreditation);
      if (applied.minFee) params.set("min_fee", applied.minFee);
      if (applied.maxFee) params.set("max_fee", applied.maxFee);
      if (applied.academicYearCode) params.set("academic_year", applied.academicYearCode);
      if (applied.query) params.set("q", applied.query);
      if (applied.ordering !== "school_name") params.set("sort", applied.ordering);
      if (preservePath && presetFilters) {
        const presetQueryKeys: Array<[keyof AppliedFilters, string]> = [
          ["stateId", "state"],
          ["cityId", "city"],
          ["countryId", "country"],
          ["locationId", "location"],
          ["gender", "gender"],
          ["boardId", "board"],
          ["gradeId", "grade"],
          ["schoolTypeId", "boarding"],
          ["degreeType", "degree"],
          ["specialization", "specialization"],
          ["entranceExam", "exam"],
          ["accreditation", "accreditation"],
          ["minFee", "min_fee"],
          ["maxFee", "max_fee"],
          ["academicYearCode", "academic_year"],
          ["query", "q"],
          ["ordering", "sort"],
        ];
        presetQueryKeys.forEach(([key, param]) => {
          if (key in presetFilters && !applied[key]) params.set(param, "");
        });
      }
      const query = params.toString();
      if (query !== searchParams.toString()) {
        router.replace(`${pathname}${query ? `?${query}` : ""}`, { scroll: false });
      }
      return;
    }
    const pathFilters: Record<string, string> = {};
    const state = states.find((item) => item.state_id === applied.stateId);
    const city = cities.find((item) => item.city_id === applied.cityId);
    const board = boards.find((item) => item.board_id === applied.boardId);
    const grade = grades.find((item) => item.grade_id === applied.gradeId);
    const schoolType = schoolTypes.find((item) => item.school_type_id === applied.schoolTypeId);
    if (
      (!lockPlace && applied.stateId && !state)
      || (!lockPlace && applied.cityId && !city)
      || (applied.boardId && !board)
      || (applied.gradeId && !grade)
      || (applied.schoolTypeId && !schoolType)
    ) return;
    if (!lockPlace && applied.stateId) {
      if (state) pathFilters.state = toSeoSlug(state.slug || state.state_name);
    }
    if (!lockPlace && applied.cityId) {
      if (city) pathFilters.city = toSeoSlug(city.slug || city.city_name);
    }
    if (applied.gender) pathFilters.gender = applied.gender;
    if (applied.boardId) {
      if (board) pathFilters.board = toSeoSlug(board.slug || board.board_name);
    }
    if (applied.gradeId) {
      if (grade) pathFilters.grade = toSeoSlug(grade.grade_code || grade.grade_name);
    }
    if (applied.schoolTypeId) {
      if (schoolType) pathFilters.school_type = toSeoSlug(schoolType.slug || schoolType.type_name);
    }
    if (applied.degreeType) pathFilters.degree = applied.degreeType;
    if (applied.specialization) pathFilters.specialization = applied.specialization;
    if (applied.entranceExam) pathFilters.exam = applied.entranceExam;
    if (applied.accreditation) pathFilters.accreditation = applied.accreditation;
    if (applied.minFee) pathFilters.min_fee = applied.minFee;
    if (applied.maxFee) pathFilters.max_fee = applied.maxFee;
    if (applied.academicYearCode) pathFilters.academic_year = applied.academicYearCode;
    if (applied.query) pathFilters.q = applied.query;
    if (applied.ordering !== "school_name") pathFilters.sort = applied.ordering;
    router.replace(schoolDirectoryFilteredPath(pathFilters), { scroll: false });
  }, [applied, router, pathname, searchParams, lockPlace, preservePath, presetFilters, states, cities, boards, grades, schoolTypes]);

  useEffect(() => {
    let active = true;
    if (!filters.fees) return;
    feeApi.academicYears()
      .then((page) => fetchAllPages(page, 100))
      .then((items) => {
        if (active) setAcademicYears(items.filter((year) => year.status));
      })
      .catch((reason: unknown) => {
        if (active) {
          setAcademicYears([]);
          setError(apiErrorMessage(reason));
        }
      });
    return () => {
      active = false;
    };
  }, [filters.fees]);

  useEffect(() => {
    let cancelled = false;
    geography.states()
      .then((page) => fetchAllPages(page, 500))
      .then((items) => {
        if (!cancelled) {
          setStates(items
            .filter((state) => state.status && stateInstitutionCount(state, category) > 0)
            .sort((a, b) => a.state_name.localeCompare(b.state_name)));
        }
      })
      .catch(() => {
        if (!cancelled) setStates([]);
      });
    if (filters.board) {
      schools.boards()
        .then((page) => fetchAllPages(page, 20))
        .then((items) => {
          if (!cancelled) setBoards(items.filter((board) => board.status));
        })
        .catch(() => {
          if (!cancelled) setBoards([]);
        });
    }
    if (filters.classes) {
      schools.grades()
        .then((page) => fetchAllPages(page, 20))
        .then((items) => {
          if (!cancelled) setGrades(items.filter((grade) => grade.status).sort((a, b) => a.sort_order - b.sort_order));
        })
        .catch(() => {
          if (!cancelled) setGrades([]);
        });
    }
    if (filters.boarding) {
      schools.types()
        .then((page) => fetchAllPages(page, 20))
        .then((items) => {
          if (!cancelled) setSchoolTypes(items.filter((item) => item.status));
        })
        .catch(() => {
          if (!cancelled) setSchoolTypes([]);
        });
    }
    return () => {
      cancelled = true;
    };
  }, [category, filters.board, filters.boarding, filters.classes]);

  useEffect(() => {
    let cancelled = false;
    if (!applied.stateId) {
      setCities([]);
      return;
    }
    geography.citiesOf(applied.stateId)
      .then((page) => fetchAllPages(page, 500))
      .then((items) => {
        if (!cancelled) {
          setCities(items
            .filter((city) => city.status && cityInstitutionCount(city, category) > 0)
            .sort((a, b) => a.city_name.localeCompare(b.city_name)));
        }
      })
      .catch(() => {
        if (!cancelled) setCities([]);
      });
    return () => {
      cancelled = true;
    };
  }, [applied.stateId, category]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setRows([]);
    setHasMore(false);
    setNextPage(2);
    setLoadingMore(false);
    setLoadMoreError("");
    setError(null);
    const min = Number(applied.minFee);
    const max = Number(applied.maxFee);
    schools.list({
      institution_category: category,
      status: true,
      country: applied.countryId || undefined,
      state: applied.stateId || undefined,
      city: applied.cityId || undefined,
      location: applied.locationId || undefined,
      gender: applied.gender || undefined,
      board: applied.boardId || undefined,
      grade: applied.gradeId || undefined,
      school_type: applied.schoolTypeId || undefined,
      degree_type: applied.degreeType || undefined,
      specialization: applied.specialization || undefined,
      entrance_exam: applied.entranceExam || undefined,
      accreditation_body: applied.accreditation || undefined,
      min_fee: Number.isFinite(min) && applied.minFee ? min : undefined,
      max_fee: Number.isFinite(max) && applied.maxFee ? max : undefined,
      academic_year: applied.academicYearCode || undefined,
      search: applied.query || undefined,
      ordering: applied.ordering,
      page: 1,
      page_size: 12,
    })
      .then((page) => {
        if (cancelled) return;
        setRows(page.results);
        setTotal(typeof page.count === "number" ? page.count : page.results.length);
        setHasMore(Boolean(page.next));
        setLoadedListKey(listQueryKey);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setRows([]);
          setTotal(null);
          setError(apiErrorMessage(reason));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [applied, category, listQueryKey]);

  useEffect(() => {
    let active = true;
    schools.faqs({
      page_scope: "LISTING",
      institution_type: "SCHOOL",
      ...(applied.stateId ? { state: applied.stateId } : {}),
      ...(applied.cityId ? { city: applied.cityId } : {}),
      ...(applied.boardId ? { board: applied.boardId } : {}),
      ...(applied.schoolTypeId ? { school_type: applied.schoolTypeId } : {}),
    })
      .then((items) => {
        if (active) {
          setDirectoryFaqs(items);
          setDirectoryFaqError("");
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setDirectoryFaqs([]);
          setDirectoryFaqError(reason instanceof Error ? reason.message : "Could not load directory FAQs.");
        }
      });
    return () => {
      active = false;
    };
  }, [applied.stateId, applied.cityId, applied.boardId, applied.schoolTypeId]);

  function change(partial: Partial<AppliedFilters>) {
    setApplied((current) => ({
      ...current,
      ...partial,
      page: partial.page ?? 1,
    }));
  }

  function onSearch(event: FormEvent) {
    event.preventDefault();
    change({
      query: query.trim(),
      specialization: specialization.trim(),
      entranceExam: entranceExam.trim(),
      minFee: minFee.trim(),
      maxFee: maxFee.trim(),
    });
    setFiltersOpen(false);
  }

  function clearFilters() {
    setQuery(presetQuery);
    setSpecialization("");
    setEntranceExam("");
    setMinFee("");
    setMaxFee("");
    setApplied({
      countryId: "",
      stateId: lockPlace ? presetStateId || applied.stateId : "",
      cityId: lockPlace ? presetCityId || applied.cityId : "",
      locationId: "",
      gender: "",
      boardId: presetBoardId || "",
      gradeId: "",
      schoolTypeId: "",
      degreeType: "",
      specialization: "",
      entranceExam: "",
      accreditation: "",
      minFee: "",
      maxFee: "",
      academicYearCode: "",
      query: "",
      ordering: "school_name",
      page: 1,
    });
  }

  const boardingTypes = schoolTypes.filter((item) => /board/i.test(`${item.type_name} ${item.type_code}`));
  const facilityOptions = boardingTypes.length > 0 ? boardingTypes : schoolTypes;
  const loadMore = useCallback(async () => {
    if (loading || loadingMore || !hasMore || loadedListKey !== listQueryKey) return;
    const requestKey = listQueryKey;
    setLoadingMore(true);
    setLoadMoreError("");
    const min = Number(applied.minFee);
    const max = Number(applied.maxFee);
    try {
      const page = await schools.list({
        institution_category: category,
        status: true,
        country: applied.countryId || undefined,
        state: applied.stateId || undefined,
        city: applied.cityId || undefined,
        location: applied.locationId || undefined,
        gender: applied.gender || undefined,
        board: applied.boardId || undefined,
        grade: applied.gradeId || undefined,
        school_type: applied.schoolTypeId || undefined,
        degree_type: applied.degreeType || undefined,
        specialization: applied.specialization || undefined,
        entrance_exam: applied.entranceExam || undefined,
        accreditation_body: applied.accreditation || undefined,
        min_fee: Number.isFinite(min) && applied.minFee ? min : undefined,
        max_fee: Number.isFinite(max) && applied.maxFee ? max : undefined,
        academic_year: applied.academicYearCode || undefined,
        search: applied.query || undefined,
        ordering: applied.ordering,
        page: nextPage,
        page_size: 12,
      });
      if (listQueryKeyRef.current !== requestKey) return;
      setRows((current) => {
        const existingIds = new Set(current.map((row) => row.school_id));
        return [...current, ...page.results.filter((row) => !existingIds.has(row.school_id))];
      });
      setTotal(typeof page.count === "number" ? page.count : total);
      setHasMore(Boolean(page.next));
      setNextPage((current) => current + 1);
    } catch (reason: unknown) {
      if (listQueryKeyRef.current === requestKey) setLoadMoreError(apiErrorMessage(reason));
    } finally {
      if (listQueryKeyRef.current === requestKey) setLoadingMore(false);
    }
  }, [applied, category, hasMore, listQueryKey, loadedListKey, loading, loadingMore, nextPage, total]);
  const stateName = states.find((state) => state.state_id === applied.stateId)?.state_name;
  const cityName = cities.find((city) => city.city_id === applied.cityId)?.city_name;
  const boardName = boards.find((board) => board.board_id === applied.boardId)?.board_name;
  const locationSummary = [cityName, stateName].filter(Boolean).join(", ");
  const institutionLabel = category === "BOARDING_SCHOOL"
    ? "boarding schools"
    : category === "ENGINEERING_COLLEGE"
      ? "engineering colleges"
      : "management colleges";
  const configCategory = contactCategory ?? category;
  const categoryConfig = cms?.categories?.find((item) => item.category === configCategory && item.is_active);
  const headingKey = configCategory === "BOARDING_SCHOOL"
    ? "boarding-schools-heading"
    : configCategory === "ENGINEERING_COLLEGE"
        ? "engineering-heading"
        : "management-heading";
  const managedHeading = cms?.content?.find((field) => field.key === headingKey)?.value;
  const pageTitle = preservePath || locationSummary
    ? title
    : managedHeading || categoryConfig?.heading || categoryConfig?.title || title;
  const pageIntro = preservePath ? intro : categoryConfig?.description || categoryConfig?.subtitle || intro;
  const pageImage = categoryConfig?.banner || image;
  const firstSchoolByLetter = useMemo(() => {
    const anchors = new Map<string, string>();
    rows.forEach((school) => {
      const letter = school.school_name.trim().charAt(0).toUpperCase();
      if (/^[A-Z]$/.test(letter) && !anchors.has(letter)) {
        anchors.set(letter, school.school_id);
      }
    });
    return anchors;
  }, [rows]);
  const alphabet = Array.from({ length: 26 }, (_, index) => String.fromCharCode(65 + index));

  return (
    <main className="at-listing at-college-directory at-school-directory">
      <header className="at-listing__hero">
        <div className="at-listing__shade">
          <nav className="at-crumbs" aria-label="Breadcrumb">
            <Link href="/">Home</Link>
            <span aria-hidden="true">/</span>
            <span>{pageTitle}</span>
          </nav>
          <div className="at-college-directory__hero-content">
            <div className="at-college-directory__hero-copy">
              <p className="at-kicker">{category === "BOARDING_SCHOOL" ? "School discovery, made clearer" : "College discovery, made clearer"}</p>
              <h1>{pageTitle}</h1>
              <p>{pageIntro}</p>
              <ListingGuide
                placement="hero"
                tone="light"
                title={pageTitle}
                subject={institutionLabel}
                place={locationSummary || "India"}
                board={boardName}
                article={seoGuide?.body}
                faqs={seoGuide?.faqs}
                listingType={category}
              />
            </div>
            <div className="at-college-directory__hero-image">
              <Image src={pageImage} alt={categoryConfig?.display_name || ""} width={900} height={600} priority unoptimized />
              <span>Explore your next step</span>
            </div>
          </div>
        </div>
      </header>
      {(featuredError || featuredSchools.length > 0 || featuredColleges.length > 0) && (
        <section className="at-listing__featured at-featured-strip" aria-labelledby="listing-featured-heading">
          <p className="at-kicker">
            {category === "BOARDING_SCHOOL" ? "Featured boarding schools" : category === "ENGINEERING_COLLEGE" ? "Featured engineering colleges" : "Featured management colleges"}
          </p>
          <h2 id="listing-featured-heading">
            {category === "BOARDING_SCHOOL" ? "Featured schools" : "Featured colleges"}
            {locationSummary ? ` in ${locationSummary}` : ""}
          </h2>
          {featuredError ? <p role="alert">{featuredError}</p> : (
            <div className="at-featured-strip__row">
              {featuredSchools.map((school) => (
                <Link key={school.school_id} href={schoolListPath(school)}>
                  <strong>{school.school_name}</strong>
                  <span>{[school.city_name, school.state_name].filter(Boolean).join(", ")}</span>
                </Link>
              ))}
              {featuredColleges.map((college) => (
                <Link key={college.college_id} href={collegeProfilePath(college)}>
                  <strong>{college.college_name}</strong>
                  <span>{[college.city_name, college.state_name].filter(Boolean).join(", ")}</span>
                </Link>
              ))}
            </div>
          )}
        </section>
      )}

      <div className="at-listing__layout">
        {filtersOpen && (
          <button
            className="at-listing__filter-backdrop"
            type="button"
            aria-label="Close filters"
            onClick={() => setFiltersOpen(false)}
          />
        )}
        <form className={`at-listing__filters${filtersOpen ? " is-open" : ""}${sidebarScrolled ? " is-scrolled" : ""}`} onSubmit={onSearch}>
          <div className="at-listing__filter-head">
            <h2>Filters</h2>
            <button type="button" onClick={clearFilters}>Clear</button>
            {filtersOpen && <button type="button" onClick={() => setFiltersOpen(false)}>Close</button>}
          </div>
          <p className="at-listing__filter-count" aria-live="polite">
            {loading ? "Updating results…" : `${(total ?? 0).toLocaleString("en-IN")} schools match`}
          </p>
          <label>
            State
            <select
              value={applied.stateId}
              onChange={(event) => change({ stateId: event.target.value, cityId: "" })}
              disabled={lockPlace}
            >
              <option value="">All published states</option>
              {states.map((state) => (
                <option key={state.state_id} value={state.state_id}>
                  {state.state_name} ({stateInstitutionCount(state, category).toLocaleString("en-IN")})
                </option>
              ))}
            </select>
          </label>
          <label>
            City
            <select
              value={applied.cityId}
              onChange={(event) => change({ cityId: event.target.value })}
              disabled={lockPlace || !applied.stateId}
            >
              <option value="">{applied.stateId ? "All cities in this state" : "Choose a state first"}</option>
              {cities.map((city) => (
                <option key={city.city_id} value={city.city_id}>
                  {city.city_name} ({cityInstitutionCount(city, category).toLocaleString("en-IN")})
                </option>
              ))}
            </select>
          </label>
          {filters.gender && (
            <label>
              Students
              <select
                value={applied.gender}
                onChange={(event) => change({ gender: event.target.value as AppliedFilters["gender"] })}
              >
                <option value="">Any</option>
                <option value="COED">Co-ed</option>
                <option value="BOYS">Boys</option>
                <option value="GIRLS">Girls</option>
              </select>
            </label>
          )}
          {filters.board && (
            <label>
              Education board
              <select
                value={applied.boardId}
                onChange={(event) => change({ boardId: event.target.value })}
                disabled={boards.length === 0}
              >
                <option value="">{boards.length ? "Any published board" : "No boards are published yet"}</option>
                {boards.map((board) => (
                  <option key={board.board_id} value={board.board_id}>{board.board_name}</option>
                ))}
              </select>
            </label>
          )}
          {filters.classes && (
            <label>
              Classes
              <select
                value={applied.gradeId}
                onChange={(event) => change({ gradeId: event.target.value })}
                disabled={grades.length === 0}
              >
                <option value="">{grades.length ? "Any published class" : "No classes are published yet"}</option>
                {grades.map((grade) => (
                  <option key={grade.grade_id} value={grade.grade_id}>{grade.grade_name}</option>
                ))}
              </select>
            </label>
          )}
          {filters.boarding && (
            <label>
              Boarding facilities
              <select
                value={applied.schoolTypeId}
                onChange={(event) => change({ schoolTypeId: event.target.value })}
                disabled={facilityOptions.length === 0}
              >
                <option value="">{facilityOptions.length ? "Any published facility" : "No boarding facilities are published yet"}</option>
                {facilityOptions.map((item) => (
                  <option key={item.school_type_id} value={item.school_type_id}>{item.type_name}</option>
                ))}
              </select>
            </label>
          )}
          {filters.degrees && filters.degrees.length > 0 && (
            <fieldset>
              <legend>Degree</legend>
              <div className="at-listing__chips">
                {filters.degrees.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    className={applied.degreeType === option.value ? "is-selected" : ""}
                    aria-pressed={applied.degreeType === option.value}
                    onClick={() => change({ degreeType: applied.degreeType === option.value ? "" : option.value })}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </fieldset>
          )}
          {filters.specializationLabel && (
            <label>
              {filters.specializationLabel}
              <input
                value={specialization}
                onChange={(event) => setSpecialization(event.target.value)}
                placeholder="Search a published name"
                type="search"
              />
            </label>
          )}
          {filters.exam && (
            <label>
              Entrance examination
              <input
                value={entranceExam}
                onChange={(event) => setEntranceExam(event.target.value)}
                placeholder="Search a published exam"
                type="search"
              />
            </label>
          )}
          {filters.accreditation && (
            <label>
              Accreditation
              <select
                value={applied.accreditation}
                onChange={(event) => change({ accreditation: event.target.value })}
              >
                <option value="">Any published accreditation</option>
                {ACCREDITATION.map((item) => (
                  <option key={item.value} value={item.value}>{item.label}</option>
                ))}
              </select>
            </label>
          )}
          {filters.fees && (
            <>
              <label>
                Academic year
                <select
                  value={applied.academicYearCode}
                  onChange={(event) => change({ academicYearCode: event.target.value })}
                  disabled={academicYears.length === 0}
                >
                  <option value="">{academicYears.length ? "Any academic year" : "No active academic years"}</option>
                  {academicYears.map((year) => (
                    <option key={year.id} value={year.code}>{year.name || year.code}</option>
                  ))}
                </select>
              </label>
              <fieldset>
                <legend>Annual fee</legend>
                <div className="at-listing__fees">
                  <input
                    value={minFee}
                    onChange={(event) => setMinFee(event.target.value.replace(/[^\d]/g, ""))}
                    inputMode="numeric"
                    placeholder="Minimum"
                    aria-label="Minimum annual fee"
                  />
                  <input
                    value={maxFee}
                    onChange={(event) => setMaxFee(event.target.value.replace(/[^\d]/g, ""))}
                    inputMode="numeric"
                    placeholder="Maximum"
                    aria-label="Maximum annual fee"
                  />
                </div>
              </fieldset>
            </>
          )}
          <label>
            Name
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search by institution name"
              type="search"
            />
          </label>
          <button type="submit">Apply search</button>
        </form>

        <section id="institution-results" className="at-listing__results" aria-live="polite">
          <div className="at-listing__toolbar">
            <button
              className="at-listing__drawer"
              type="button"
              aria-expanded={filtersOpen}
              onClick={() => setFiltersOpen((open) => !open)}
            >
              {filtersOpen ? "Hide filters" : "Show filters"}
            </button>
            <p>
              {loading && "Loading published institutions…"}
              {!loading && error && "Results could not be loaded."}
              {!loading && !error && total === 0 && "No published institutions match these filters."}
              {!loading && !error && total !== null && total > 0 && (
                <>{total} published {total === 1 ? "institution" : "institutions"}{stateName ? ` in ${stateName}` : ""}</>
              )}
            </p>
            <label>
              Sort
              <select
                value={applied.ordering}
                onChange={(event) => change({ ordering: event.target.value as AppliedFilters["ordering"] })}
              >
                <option value="school_name">Name, A to Z</option>
                <option value="-school_name">Name, Z to A</option>
                <option value="-created_at">Recently added</option>
                <option value="-established_year">Established, newest</option>
                <option value="established_year">Established, oldest</option>
                <option value="annual_fee">Fee, low to high</option>
                <option value="-annual_fee">Fee, high to low</option>
                <option value="-average_rating">Rating, high to low</option>
                <option value="-review_count">Most reviewed</option>
                <option value="-is_featured">Featured first</option>
              </select>
            </label>
            <div className="at-listing__view" role="group" aria-label="Result layout">
              <button type="button" className={view === "grid" ? "is-selected" : ""} onClick={() => setView("grid")} aria-label="Card view" title="Card view" aria-pressed={view === "grid"}><LayoutGrid size={17} aria-hidden="true" /></button>
              <button type="button" className={view === "list" ? "is-selected" : ""} onClick={() => setView("list")} aria-label="Compact view" title="Compact view" aria-pressed={view === "list"}><List size={17} aria-hidden="true" /></button>
            </div>
          </div>
          <ActiveFilters
            applied={applied}
            states={states}
            cities={cities}
            boards={boards}
            academicYears={academicYears}
            onClear={clearFilters}
            onRemove={(partial) => {
              if ("query" in partial) setQuery(partial.query ?? "");
              if ("specialization" in partial) setSpecialization(partial.specialization ?? "");
              change(partial);
            }}
          />
          {error && <p className="at-empty" role="alert">{error}</p>}
          {!loading && !error && rows.length === 0 && <p className="at-empty">{emptyLabel}</p>}
          <div className={view === "list" ? "at-listing__grid is-list" : "at-listing__grid"}>
            {rows.map((school) => (
              <InstitutionCard
                key={school.school_id}
                school={school}
                anchorId={firstSchoolByLetter.get(school.school_name.trim().charAt(0).toUpperCase()) === school.school_id
                  ? `school-letter-${school.school_name.trim().charAt(0).toUpperCase()}`
                  : undefined}
              />
            ))}
          </div>
          {!loading && !error && (
            <DirectoryLoadMore
              hasMore={hasMore && loadedListKey === listQueryKey}
              loading={loading}
              loadingMore={loadingMore}
              error={loadMoreError}
              onLoadMore={loadMore}
            />
          )}
        </section>
      </div>
      {category === "BOARDING_SCHOOL" && (
        <nav className="at-school-directory__alphabet" aria-label="Jump to a school by name">
          {alphabet.map((letter) => (
            <button
              key={letter}
              type="button"
              disabled={!firstSchoolByLetter.has(letter)}
              aria-label={`Jump to schools beginning with ${letter}`}
              onClick={() => document.getElementById(`school-letter-${letter}`)?.scrollIntoView({ behavior: "smooth", block: "center" })}
            >
              {letter}
            </button>
          ))}
        </nav>
      )}
      <div className="at-directory-blocks">
        {states.some((state) => state.status) && (
          <section aria-labelledby="school-states-heading">
            <p className="at-kicker">Explore by location</p>
            <h2 id="school-states-heading">
              Browse {category === "BOARDING_SCHOOL" ? "boarding schools" : "schools"} by state
            </h2>
            <div className="at-directory-blocks__links">
              {[...states]
                .filter((state) => state.status && stateInstitutionCount(state, category) > 0)
                .sort((left, right) => left.state_name.localeCompare(right.state_name))
                .map((state) => (
                  <Link
                    key={state.state_id}
                    href={schoolDirectoryFilteredPath({ state: toSeoSlug(state.slug || state.state_name) })}
                  >
                    <span>{state.state_name}</span>
                    <small className="at-directory-blocks__count">
                      {stateInstitutionCount(state, category).toLocaleString("en-IN")} schools
                    </small>
                  </Link>
                ))}
            </div>
          </section>
        )}
        {category === "BOARDING_SCHOOL" && boards.length > 0 && (
          <section aria-labelledby="school-boards-heading">
            <p className="at-kicker">Explore by education board</p>
            <h2 id="school-boards-heading">Find schools by board</h2>
            <div className="at-directory-blocks__links">
              {boards.map((board) => (
                <Link key={board.board_id} href={boardListingPath(board.slug)}>
                  {board.board_name}
                </Link>
              ))}
            </div>
          </section>
        )}
      </div>
      <SchoolFaqList
        schoolName={title}
        city={locationSummary || "India"}
        description={`Common questions about ${title.toLowerCase()}${locationSummary ? ` in ${locationSummary}` : ""}.`}
        items={directoryFaqs}
      />
      {directoryFaqError && <p className="at-empty" role="alert">{directoryFaqError}</p>}
    </main>
  );
}

function ActiveFilters({
  applied,
  states,
  cities,
  boards,
  academicYears,
  onClear,
  onRemove,
}: {
  applied: AppliedFilters;
  states: StateListItem[];
  cities: CityListItem[];
  boards: BoardListItem[];
  academicYears: AcademicYearListItem[];
  onClear: () => void;
  onRemove: (partial: Partial<AppliedFilters>) => void;
}) {
  const chips: { key: string; label: string; clear: Partial<AppliedFilters> }[] = [];
  const stateName = states.find((state) => state.state_id === applied.stateId)?.state_name;
  const cityName = cities.find((city) => city.city_id === applied.cityId)?.city_name;
  const boardName = boards.find((board) => board.board_id === applied.boardId)?.board_name;
  const academicYearName = academicYears.find((year) => year.code === applied.academicYearCode)?.code;
  if (stateName) chips.push({ key: "state", label: stateName, clear: { stateId: "", cityId: "" } });
  if (cityName) chips.push({ key: "city", label: cityName, clear: { cityId: "" } });
  if (applied.gender) chips.push({ key: "gender", label: applied.gender, clear: { gender: "" } });
  if (boardName) chips.push({ key: "board", label: boardName, clear: { boardId: "" } });
  if (academicYearName) chips.push({ key: "academic-year", label: academicYearName, clear: { academicYearCode: "" } });
  if (applied.degreeType) chips.push({ key: "degree", label: applied.degreeType, clear: { degreeType: "" } });
  if (applied.specialization) chips.push({ key: "specialization", label: applied.specialization, clear: { specialization: "" } });
  if (applied.accreditation) chips.push({ key: "accreditation", label: applied.accreditation, clear: { accreditation: "" } });
  if (applied.query) chips.push({ key: "query", label: applied.query, clear: { query: "" } });
  if (chips.length === 0) return null;
  return (
    <div className="at-listing__chips" aria-label="Active filters">
      {chips.map((chip) => (
        <button key={chip.key} type="button" onClick={() => onRemove(chip.clear)}>
          {chip.label} ×
        </button>
      ))}
      <button type="button" onClick={onClear}>Clear all</button>
    </div>
  );
}

function InstitutionCard({
  school,
  anchorId,
}: {
  school: SchoolListItem;
  anchorId?: string;
}) {
  const { toast } = useToast();
  const { comparedSchools, comparedColleges, toggleSchool } = useSearchExperience();
  const compared = comparedSchools.some((item) => item.school_id === school.school_id);
  const place = [school.location_name, school.city_name, school.state_name].filter(Boolean).join(", ");
  const hasCoordinates = school.lat !== null
    && school.lng !== null
    && String(school.lat).trim() !== ""
    && String(school.lng).trim() !== ""
    && Number.isFinite(Number(school.lat))
    && Number.isFinite(Number(school.lng));
  const mapQuery = hasCoordinates
    ? `${school.lat},${school.lng}`
    : [school.address, place].filter(Boolean).join(", ");
  const mapUrl = mapQuery
    ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(mapQuery)}`
    : null;
  const fee = feeAmount(school.annual_fee);
  const initial = (school.short_name || school.school_name || "A").trim().charAt(0).toUpperCase();
  const logo = publicSchoolImageUrl(school.school_logo_url);
  const rating = school.average_rating != null && school.review_count > 0
    ? `${Number(school.average_rating).toFixed(1)} from ${school.review_count} review${school.review_count === 1 ? "" : "s"}`
    : null;

  return (
    <article className={`at-listing__card${mapUrl ? " has-map" : ""}`} id={anchorId}>
      <div className="at-listing__media">
        {logo ? (
          <Image
            className="at-listing__institution-logo"
            src={logo}
            alt=""
            width={160}
            height={160}
            unoptimized
          />
        ) : (
          <span className="at-listing__monogram">{initial}</span>
        )}
        {school.verification_status === "Verified" && <span className="at-badge">Verified</span>}
        {school.is_featured && <span className="at-badge at-badge--gold">Featured</span>}
      </div>
      <div className="at-listing__body">
        <div className="at-listing__title">
          <div>
            <p className="at-kicker">{school.institution_category_display || "Institution"}</p>
            <h2><Link href={schoolListPath(school)}>{school.school_name}</Link></h2>
          </div>
        </div>
        {(place || school.address) && (
          <p className="at-listing__place at-school-directory__location">
            <MapPin size={14} aria-hidden="true" />
            <span>{place || school.address}</span>
            {mapUrl && <a href={mapUrl} target="_blank" rel="noreferrer" aria-label={`View ${school.school_name} on Google Maps`}>Map</a>}
          </p>
        )}
        {school.tagline && <p className="at-listing__tagline">{school.tagline}</p>}
        <ul>
          {school.board_name && <li>{school.board_name}</li>}
          {school.gender && <li>{school.gender}</li>}
          {school.established_year ? <li>Established {school.established_year}</li> : null}
          {school.ownership_type_display && <li>{school.ownership_type_display}</li>}
          {fee && <li>Annual fee {fee}</li>}
          {rating && <li>{rating}</li>}
        </ul>
        <div className="at-card__actions">
          <button
            type="button"
            onClick={() => {
              if (!compared && comparedSchools.length + comparedColleges.length >= MAX_COMPARED_SCHOOLS) {
                toast(`You can compare up to ${MAX_COMPARED_SCHOOLS} institutions.`, "warn");
                return;
              }
              toggleSchool(school);
            }}
          >
            {compared ? "In compare" : "Compare"}
          </button>
          <SchoolShortlistButton school={school} className="" label="Shortlist" />
          <Link href={schoolEnquiryPath(school)}>Enquire now</Link>
          <Link href={schoolListPath(school)}>View details</Link>
        </div>
      </div>
      {mapUrl && (
        <DirectoryMapPreview
          institutionName={school.school_name}
          query={mapQuery}
        />
      )}
    </article>
  );
}
