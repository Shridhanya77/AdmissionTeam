from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.db.models import Count, Q, OuterRef, Subquery, Value, IntegerField


from django.db.models import Count, Q, OuterRef, Subquery, Value, IntegerField
from django.db.models.functions import Coalesce

from apps.schools.models import School
from apps.colleges.models import College


from apps.schools.querysets import featured_visibility_q, publicly_listed_school_q
from config.pagination import (
    CityDirectoryPagination,
    CountryDirectoryPagination,
    LocationDirectoryPagination,
    StateDirectoryPagination,
)
from .models import Country, State, City, Location
from .serializers import (
    CountryListSerializer,
    CountryDetailSerializer,
    StateListSerializer,
    StateDetailSerializer,
    CityListSerializer,
    CityDetailSerializer,
    LocationListSerializer,
    LocationDetailSerializer,
)


def city_queryset_with_directory_counts(queryset):
    verified_colleges = Q(
        colleges__status=True,
        colleges__verification_status="VERIFIED",
    )
    return queryset.annotate(
        schools_count=Count('schools', filter=publicly_listed_school_q("schools"), distinct=True),
        boarding_schools_count=Count(
            'schools',
            filter=publicly_listed_school_q("schools")
            & Q(schools__institution_category="BOARDING_SCHOOL"),
            distinct=True,
        ),
        featured_schools_count=Count(
            'schools',
            filter=publicly_listed_school_q("schools") & featured_visibility_q("schools"),
            distinct=True,
        ),
        colleges_count=Count('colleges', filter=verified_colleges, distinct=True),
        engineering_colleges_count=Count(
            'colleges',
            filter=verified_colleges & Q(colleges__categories__category="ENGINEERING"),
            distinct=True,
        ),
        management_colleges_count=Count(
            'colleges',
            filter=verified_colleges & Q(colleges__categories__category="MANAGEMENT"),
            distinct=True,
        ),
    )


def state_queryset_with_directory_counts(queryset):
    def school_count_query(boarding_only=False):
        schools = School.objects.filter(
            state_id=OuterRef("pk")
        ).filter(
            publicly_listed_school_q()
        )

        if boarding_only:
            schools = schools.filter(
                institution_category="BOARDING_SCHOOL"
            )

        return (
            schools.order_by()
            .values("state_id")
            .annotate(total=Count("pk", distinct=True))
            .values("total")[:1]
        )

    def college_count_query(category=None):
        colleges = College.objects.filter(
            state_id=OuterRef("pk"),
            status=True,
            verification_status="VERIFIED",
        )

        if category:
            colleges = colleges.filter(
                categories__category=category
            )

        return (
            colleges.order_by()
            .values("state_id")
            .annotate(total=Count("pk", distinct=True))
            .values("total")[:1]
        )

    def safe_count(subquery):
        return Coalesce(
            Subquery(subquery, output_field=IntegerField()),
            Value(0),
            output_field=IntegerField(),
        )

    return queryset.annotate(
        schools_count=safe_count(school_count_query()),
        boarding_schools_count=safe_count(
            school_count_query(boarding_only=True)
        ),
        colleges_count=safe_count(college_count_query()),
        engineering_colleges_count=safe_count(
            college_count_query("ENGINEERING")
        ),
        management_colleges_count=safe_count(
            college_count_query("MANAGEMENT")
        ),
    )


class ReadWriteModelViewSet(viewsets.ModelViewSet):
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]

    def get_serializer_class(self):
        if self.action in ('list',) and hasattr(self, 'list_serializer_class'):
            return self.list_serializer_class
        return self.serializer_class

    def paginated_response(self, queryset, serializer_class, pagination_class):
        paginator = pagination_class()
        page = paginator.paginate_queryset(queryset, self.request, view=self)
        if page is not None:
            return paginator.get_paginated_response(serializer_class(page, many=True).data)
        return Response(serializer_class(queryset, many=True).data)


class CountryViewSet(ReadWriteModelViewSet):
    pagination_class = CountryDirectoryPagination
    queryset = Country.objects.all()
    serializer_class = CountryDetailSerializer
    list_serializer_class = CountryListSerializer
    filterset_fields = ['country_code', 'status']
    search_fields = ['country_name', 'country_code']
    ordering_fields = ['country_name', 'country_code', 'created_at']
    ordering = ['country_name']

    @action(
        detail=True,
        methods=['get'],
        filter_backends=[DjangoFilterBackend, SearchFilter],
    )
    def states(self, request, pk=None):
        country = self.get_object()
        queryset = country.states.select_related('country').all()
        return self.paginated_response(queryset, StateListSerializer, StateDirectoryPagination)


class StateViewSet(ReadWriteModelViewSet):
    pagination_class = StateDirectoryPagination
    queryset = state_queryset_with_directory_counts(
        State.objects.select_related('country').all()
    )
    serializer_class = StateDetailSerializer
    list_serializer_class = StateListSerializer
    filterset_fields = ['country', 'state_code', 'status']
    search_fields = ['state_name', 'state_code']
    ordering_fields = ['state_name', 'state_code', 'created_at']
    ordering = ['state_name']

    @action(
        detail=True,
        methods=['get'],
        filter_backends=[DjangoFilterBackend, SearchFilter],
    )
    def cities(self, request, pk=None):
        state = self.get_object()
        queryset = city_queryset_with_directory_counts(
            state.cities.select_related('state', 'state__country').all()
        )
        return self.paginated_response(queryset, CityListSerializer, CityDirectoryPagination)


class CityViewSet(ReadWriteModelViewSet):
    pagination_class = CityDirectoryPagination
    queryset = city_queryset_with_directory_counts(
        City.objects.select_related('state', 'state__country')
    )
    serializer_class = CityDetailSerializer
    list_serializer_class = CityListSerializer
    filterset_fields = ['state', 'state__country', 'city_code', 'status']
    search_fields = ['city_name', 'city_code']
    ordering_fields = ['city_name', 'city_code', 'created_at']
    ordering = ['city_name']

    @action(
        detail=True,
        methods=['get'],
        filter_backends=[DjangoFilterBackend, SearchFilter],
    )
    def locations(self, request, pk=None):
        city = self.get_object()
        queryset = city.locations.select_related('city', 'city__state', 'city__state__country').all()
        return self.paginated_response(queryset, LocationListSerializer, LocationDirectoryPagination)


class LocationViewSet(ReadWriteModelViewSet):
    queryset = Location.objects.select_related('city', 'city__state', 'city__state__country').all()
    serializer_class = LocationDetailSerializer
    list_serializer_class = LocationListSerializer
    filterset_fields = ['city', 'city__state', 'city__state__country', 'location_code', 'status']
    search_fields = ['location_name', 'location_code']
    ordering_fields = ['location_name', 'location_code', 'created_at']
    ordering = ['location_name']
