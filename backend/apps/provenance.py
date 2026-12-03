from django.db import models


class SourceEvidence(models.Model):
    """Source fields shared by geography and institution facts.

    Blank means the source was not recorded. It does not mean the fact is false.
    """

    source_name = models.CharField(max_length=160, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    collected_on = models.DateField(null=True, blank=True)
    verification_notes = models.TextField(blank=True)

    class Meta:
        abstract = True
