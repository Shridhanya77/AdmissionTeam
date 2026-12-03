from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.users.school_admin_scope import CatalogVisibleToSchoolAdminMixin

from .models import Country, State, City, District, Location

@admin.register(Country)
class CountryAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = ('country_name', 'country_code', 'status', 'created_at')
    search_fields = ('country_name', 'country_code', 'slug')
    list_filter = ('status',)
    prepopulated_fields = {'slug': ('country_name',)}

@admin.register(State)
class StateAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = ('state_name', 'state_code', 'country', 'status')
    search_fields = ('state_name', 'state_code', 'slug')
    list_filter = ('status', 'country')
    prepopulated_fields = {'slug': ('state_name',)}
    autocomplete_fields = ('country',)

@admin.register(District)
class DistrictAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = ("district_name", "district_code", "state", "census_2011_code", "status")
    search_fields = ("district_name", "district_code", "slug", "official_code", "census_2011_code")
    list_filter = ("status", "state")
    prepopulated_fields = {"slug": ("district_name",)}
    autocomplete_fields = ("state",)

@admin.register(City)
class CityAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = ('city_name', 'city_code', 'state', 'district', 'status')
    search_fields = ('city_name', 'city_code', 'slug')
    list_filter = ('status', 'state__country', 'state')
    prepopulated_fields = {'slug': ('city_name',)}
    autocomplete_fields = ('state', 'district')

@admin.register(Location)
class LocationAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = ('location_name', 'location_code', 'city', 'status')
    search_fields = ('location_name', 'location_code', 'slug')
    list_filter = ('status', 'city__state__country', 'city__state', 'city')
    prepopulated_fields = {'slug': ('location_name',)}
    autocomplete_fields = ('city',)