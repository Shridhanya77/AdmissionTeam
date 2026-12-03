import uuid
from django.db import models
from django.utils.text import slugify

from apps.provenance import SourceEvidence


class Country(SourceEvidence):
    country_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    country_code = models.CharField(max_length=5, unique=True, null=False)  # IN, US, etc.
    country_name = models.CharField(max_length=100, null=False)
    slug = models.SlugField(max_length=100, unique=True, null=False)
    official_code = models.CharField(
        max_length=32,
        blank=True,
        help_text="Code from the named source. Blank when that source has no country code.",
    )
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'countries'
        ordering = ['country_name']
        verbose_name = "Country"
        verbose_name_plural = "Countries"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.country_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.country_name} ({self.country_code})"


class State(SourceEvidence):
    KIND_STATE = "STATE"
    KIND_UNION_TERRITORY = "UNION_TERRITORY"
    KIND_CHOICES = [
        (KIND_STATE, "State"),
        (KIND_UNION_TERRITORY, "Union territory"),
    ]

    state_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    country = models.ForeignKey(Country, on_delete=models.RESTRICT, related_name='states', db_column='country_id', null=False)
    state_code = models.CharField(max_length=10, null=False)  # LGD or other official code
    state_name = models.CharField(max_length=100, null=False)
    slug = models.SlugField(max_length=100, null=False)
    kind = models.CharField(
        max_length=20,
        choices=KIND_CHOICES,
        blank=True,
        help_text="Set only when the source distinguishes a state from a union territory.",
    )
    census_2011_code = models.CharField(max_length=16, blank=True)
    official_code = models.CharField(max_length=32, blank=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'states'
        ordering = ['state_name']
        verbose_name = "State"
        verbose_name_plural = "States"
        constraints = [
            models.UniqueConstraint(fields=['country', 'slug'], name='uq_state_country_slug'),
            models.UniqueConstraint(fields=['country', 'state_code'], name='uq_state_country_code'),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.state_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.state_name}, {self.country.country_code}"


class District(SourceEvidence):
    district_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    state = models.ForeignKey(
        State,
        on_delete=models.RESTRICT,
        related_name="districts",
        db_column="state_id",
    )
    district_code = models.CharField(max_length=32, null=False)
    district_name = models.CharField(max_length=120, null=False)
    slug = models.SlugField(max_length=140, null=False)
    census_2011_code = models.CharField(max_length=16, blank=True)
    official_code = models.CharField(max_length=32, blank=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "districts"
        ordering = ["district_name"]
        verbose_name = "District"
        verbose_name_plural = "Districts"
        constraints = [
            models.UniqueConstraint(fields=["state", "slug"], name="uq_district_state_slug"),
            models.UniqueConstraint(fields=["state", "district_code"], name="uq_district_state_code"),
        ]
        indexes = [
            models.Index(fields=["official_code"], name="district_official_code_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.district_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.district_name}, {self.state.state_code}"


class City(SourceEvidence):
    city_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    state = models.ForeignKey(State, on_delete=models.RESTRICT, related_name='cities', db_column='state_id', null=False)
    district = models.ForeignKey(
        District,
        on_delete=models.RESTRICT,
        related_name="cities",
        db_column="district_id",
        null=True,
        blank=True,
        help_text="Set only when the source names the district. Never inferred from the city name.",
    )
    city_code = models.CharField(max_length=32, null=False)
    city_name = models.CharField(max_length=150, null=False)
    slug = models.SlugField(max_length=160, null=False)
    kind = models.CharField(
        max_length=40,
        blank=True,
        help_text="Source place type, such as a local-body type code. Blank when the source does not classify it.",
    )
    census_2011_code = models.CharField(max_length=32, blank=True)
    official_code = models.CharField(max_length=32, blank=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'cities'
        ordering = ['city_name']
        verbose_name = "City"
        verbose_name_plural = "Cities"
        constraints = [
            models.UniqueConstraint(fields=['state', 'slug'], name='uq_city_state_slug'),
            models.UniqueConstraint(fields=['state', 'city_code'], name='uq_city_state_code'),
        ]
        indexes = [
            models.Index(fields=["district", "slug"], name="city_district_slug_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.city_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.city_name}, {self.state.state_code}"


class Location(SourceEvidence):
    location_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    city = models.ForeignKey(City, on_delete=models.RESTRICT, related_name='locations', db_column='city_id', null=False)
    location_code = models.CharField(max_length=32, null=False)
    location_name = models.CharField(max_length=150, null=False)
    slug = models.SlugField(max_length=160, null=False)
    official_code = models.CharField(max_length=32, blank=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'locations'
        ordering = ['location_name']
        verbose_name = "Location"
        verbose_name_plural = "Locations"
        constraints = [
            models.UniqueConstraint(fields=['city', 'slug'], name='uq_location_city_slug'),
            models.UniqueConstraint(fields=['city', 'location_code'], name='uq_location_city_code'),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.location_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.location_name}, {self.city.city_name}"
