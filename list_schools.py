import os, django, json
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()
from apps.schools.models import School
qs = list(School.objects.values('school_code','school_name','institution_category')[:50])
print(json.dumps(qs, indent=2))
