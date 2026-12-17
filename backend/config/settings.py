import os
import re
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

import dj_database_url
from celery.schedules import crontab
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing.")

DEBUG = os.getenv("DEBUG", "False").lower() == "true"
TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "").strip()
TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "").strip()


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def _csv_env(name, default=""):
    return [
        value.strip().rstrip("/")
        for value in os.getenv(name, default).split(",")
        if value.strip()
    ]


def _first_env(*names, default=""):
    """Return the first non-empty environment variable among `names`."""
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return default


# ----------------------------------------------------------------------------
# Hosts
# ----------------------------------------------------------------------------
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "ALLOWED_HOSTS",
        "localhost,127.0.0.1,"
        "admissionteam-backend.onrender.com,"
        "admission-team.vercel.app,"
        "admissionteam.vercel.app,"
        "admissionteam.com,"
        "www.admissionteam.com,"
        "soothing-prosperity-production-40eb6a35.up.railway.app,"
        "soothing-prosperity-production-608334f2.up.railway.app,"
        "soothing-prosperity-production-34f294a3.up.railway.app",
    ).split(",")
    if host.strip()
]

for _extra in (
    os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip(),
    os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip(),
):
    if _extra and _extra not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_extra)

_railway_static = os.getenv("RAILWAY_STATIC_URL", "").strip()
if _railway_static:
    try:
        _railway_host = urlparse(_railway_static).hostname
        if _railway_host and _railway_host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_railway_host)
    except ValueError:
        pass


# ----------------------------------------------------------------------------
# Apps / middleware
# ----------------------------------------------------------------------------
INSTALLED_APPS = [
    'unfold',
    'unfold.contrib.filters',
    'unfold.contrib.forms',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # 3rd party
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'drf_spectacular',
    # Local apps
    'apps.geography.apps.GeographyConfig',
    'apps.schools.apps.SchoolsConfig',
    'apps.colleges.apps.CollegesConfig',
    'apps.fees.apps.FeesConfig',
    'apps.admissions.apps.AdmissionsConfig',
    'apps.subscriptions.apps.SubscriptionsConfig',
    'apps.users.apps.UsersConfig',
    'apps.notifications.apps.NotificationsConfig',
    'apps.search.apps.SearchConfig',
    'apps.reviews.apps.ReviewsConfig',
    'apps.dashboards.apps.DashboardsConfig',
    'apps.guides.apps.GuidesConfig',
    'apps.blogs.apps.BlogsConfig',
    'apps.cms.apps.CmsConfig',
]

UNFOLD = {
    "SITE_HEADER": "AdmissionTeam",
    "SITE_TITLE": "AdmissionTeam Administration",
    "SITE_URL": "/",
    "SITE_SYMBOL": "school",
    "SITE_LOGO": "/static/admin/img/admissionteam-logo.png",
    "SITE_ICON": "/static/admin/img/admissionteam-icon.svg",
    "SHOW_LANGUAGES": False,
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "DASHBOARD_CALLBACK": None,
    "THEME": "enterprise",
    "BORDER_RADIUS": "12px",
    "COLORS": {
        "primary": {
            "50": "238 248 243",
            "100": "214 235 222",
            "200": "169 211 185",
            "300": "118 178 145",
            "400": "70 137 99",
            "500": "31 107 69",
            "600": "24 86 55",
            "700": "21 67 45",
            "800": "18 51 36",
            "900": "14 38 28",
            "950": "7 24 17",
        },
        "secondary": {
            "50": "253 251 242",
            "100": "248 242 214",
            "200": "238 224 166",
            "300": "219 194 112",
            "400": "190 154 65",
            "500": "166 124 38",
            "600": "135 97 31",
            "700": "105 76 28",
            "800": "78 58 27",
            "900": "54 43 24",
            "950": "31 26 16",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": "DASHBOARD",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Overview", "icon": "dashboard", "link": "/admin/"},
                    {"title": "Analytics", "icon": "analytics", "link": "/admin/?section=analytics"},
                ],
            },
            {
                "title": "INSTITUTION MANAGEMENT",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "All Institutions", "icon": "school", "link": "/admin/institutions/"},
                    {
                        "title": "Schools",
                        "icon": "school",
                        "link": "/admin/schools/school/",
                        "items": [
                            {"title": "All schools", "link": "/admin/schools/school/"},
                            {"title": "Approved schools", "link": "/admin/schools/school/?verification_status__exact=VERIFIED"},
                            {"title": "Pending schools", "link": "/admin/schools/school/?verification_status__exact=PENDING"},
                            {"title": "Featured schools", "link": "/admin/schools/school/?is_featured__exact=1"},
                            {"title": "Claimed schools", "link": "/admin/schools/school/?ownership__is_active__exact=1"},
                        ],
                    },
                    {
                        "title": "Colleges",
                        "icon": "account_balance",
                        "link": "/admin/colleges/college/",
                        "items": [
                            {"title": "All colleges", "link": "/admin/colleges/college/"},
                            {"title": "Approved colleges", "link": "/admin/colleges/college/?verification_status__exact=VERIFIED"},
                            {"title": "Pending colleges", "link": "/admin/colleges/college/?verification_status__exact=PENDING"},
                            {"title": "Featured colleges", "link": "/admin/colleges/college/?is_featured__exact=1"},
                            {"title": "Claimed colleges", "link": "/admin/colleges/college/?claim_ownership__is_active__exact=1"},
                        ],
                    },
                    {"title": "College Programs", "icon": "menu_book", "link": "/admin/colleges/collegeprogram/"},
                ],
            },
            {
                "title": "VERIFICATION",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Pending Verification", "icon": "pending_actions", "link": "/admin/schools/school/?verification_status__exact=PENDING"},
                    {"title": "College Review Queue", "icon": "pending_actions", "link": "/admin/colleges/college/verification-queue/"},
                    {"title": "Verified Institutions", "icon": "verified", "link": "/admin/schools/school/?verification_status__exact=VERIFIED"},
                ],
            },
            {
                "title": "MODERATION",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Reviews",
                        "icon": "rate_review",
                        "link": "/admin/reviews/review/",
                        "items": [
                            {"title": "All reviews", "link": "/admin/reviews/review/"},
                            {"title": "Pending reviews", "link": "/admin/reviews/review/?status__exact=PENDING"},
                        ],
                    },
                    {
                        "title": "Claims",
                        "icon": "verified_user",
                        "link": "/admin/schools/schoolclaimrequest/",
                        "items": [
                            {"title": "All claim requests", "link": "/admin/schools/schoolclaimrequest/"},
                            {"title": "Pending claim requests", "link": "/admin/schools/schoolclaimrequest/?status__exact=PENDING"},
                        ],
                    },
                ],
            },
            {
                "title": "USER MANAGEMENT",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Users", "icon": "group", "link": "/admin/users/user/"},
                    {"title": "School Admins", "icon": "badge", "link": "/admin/users/schooladminprofile/"},
                    {"title": "Staff Admins", "icon": "admin_panel_settings", "link": "/admin/users/staffadminprofile/"},
                    {"title": "Groups", "icon": "groups", "link": "/admin/auth/group/"},
                ],
            },
            {
                "title": "CONTENT",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Institution FAQs", "icon": "help", "link": "/admin/schools/schoolfaq/"},
                    {"title": "Blog posts", "icon": "article", "link": "/admin/blogs/blogpost/"},
                    {"title": "Blog categories", "icon": "category", "link": "/admin/blogs/blogcategory/"},
                    {"title": "Guide articles", "icon": "menu_book", "link": "/admin/guides/guidearticle/"},
                    {"title": "Guide categories", "icon": "category", "link": "/admin/guides/guidecategory/"},
                ],
            },
            {
                "title": "WEBSITE CONTROL CENTER",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Platform Settings", "icon": "settings", "link": "/admin/cms/sitesettings/"},
                    {"title": "Branding & Logos", "icon": "palette", "link": "/admin/cms/brandingsettings/"},
                    {"title": "Website Pages", "icon": "article", "link": "/admin/cms/websitepage/"},
                    {"title": "Header & Navigation", "icon": "menu", "link": "/admin/cms/navigationmenu/"},
                    {"title": "Footer Management", "icon": "view_column", "link": "/admin/cms/footersettings/"},
                    {"title": "Legal & Policies", "icon": "gavel", "link": "/admin/cms/legaldocument/"},
                    {"title": "SEO Management", "icon": "search", "link": "/admin/cms/seosettings/"},
                    {"title": "Category Settings", "icon": "category", "link": "/admin/cms/categoryconfiguration/"},
                    {"title": "Media Library", "icon": "perm_media", "link": "/admin/cms/mediaasset/"},
                    {"title": "Form Content", "icon": "edit_note", "link": "/admin/cms/formconfiguration/"},
                    {"title": "Homepage Banners", "icon": "image", "link": "/admin/cms/homepagebanner/"},
                    {"title": "Frontend Text", "icon": "text_fields", "link": "/admin/cms/contentfield/"},
                    {"title": "Social Media", "icon": "share", "link": "/admin/cms/sociallink/"},
                    {"title": "URL Rules", "icon": "link", "link": "/admin/cms/urltemplate/"},
                    {"title": "Redirects", "icon": "alt_route", "link": "/admin/cms/urlredirect/"},
                    {"title": "Email Templates", "icon": "mail", "link": "/admin/cms/emailtemplate/"},
                    {"title": "Announcements", "icon": "campaign", "link": "/admin/cms/announcement/"},
                    {"title": "Content Versions", "icon": "history", "link": "/admin/cms/contentversion/"},
                    {"title": "CMS Audit Logs", "icon": "fact_check", "link": "/admin/cms/auditlog/"},
                ],
            },
            {
                "title": "BILLING",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Subscription plans", "icon": "sell", "link": "/admin/subscriptions/subscriptionplan/"},
                    {"title": "Subscriptions", "icon": "subscriptions", "link": "/admin/subscriptions/schoolsubscription/"},
                    {"title": "Payments and refunds", "icon": "payments", "link": "/admin/subscriptions/subscriptionpayment/"},
                ],
            },
            {
                "title": "SYSTEM",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Activity Logs", "icon": "history", "link": "/admin/admin/logentry/"},
                    {"title": "Django Administration", "icon": "settings", "link": "/admin/"},
                    {"title": "Reports and Exports", "icon": "download", "link": "/admin/reports/"},
                ],
            },
        ],
    },
    "STYLES": [
        "/static/admin/css/admissionteam-unfold.css",
    ],
}

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # MUST BE FIRST
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.middleware.gzip.GZipMiddleware',  # compresses large JSON responses
    'django.middleware.common.CommonMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Flips due draft blog posts to Published on incoming requests (throttled
    # to once per minute). Works even when Celery beat is not running.
    'config.middleware.PublishScheduledPostsMiddleware',
]

ROOT_URLCONF = 'config.urls'
# APP_DIRS is off because loaders are set explicitly for manifest-safe static
# templates and custom AdmissionTeam admin overrides.
_template_loaders = [
    "django.template.loaders.filesystem.Loader",
    "django.template.loaders.app_directories.Loader",
]
if not DEBUG:
    _template_loaders = [
        ("django.template.loaders.cached.Loader", _template_loaders)
    ]
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': False,
    'OPTIONS': {
        'context_processors': [
            'django.template.context_processors.debug',
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
        ],
        'loaders': _template_loaders,
    },
}]
WSGI_APPLICATION = 'config.wsgi.application'


# ----------------------------------------------------------------------------
# Database (PostgreSQL)
# ----------------------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Configure it in your environment.")


def _database_requires_ssl(url):
    """External Render hosts require TLS. An explicit DATABASE_SSL_REQUIRE wins."""
    explicit = os.getenv("DATABASE_SSL_REQUIRE", "").strip().lower()
    if explicit in {"1", "true", "yes"}:
        return True
    if explicit in {"0", "false", "no"}:
        return False
    host = (urlparse(url).hostname or "").lower()
    # Render and Railway public proxies reject non-TLS Postgres handshakes.
    # DEBUG used to skip SSL for every non-Render host, which made a local
    # process fail while connecting to those proxies.
    if host.endswith(".render.com") or host.endswith(".rlwy.net") or host.endswith(".railway.app"):
        return True
    return not DEBUG


DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True,
        ssl_require=_database_requires_ssl(DATABASE_URL),
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
LANGUAGE_CODE = 'en-us'
# Indian Standard Time. All datetimes are still stored as UTC in the database
# (USE_TZ=True); this only controls display/interpretation in forms, templates,
# Celery beat schedules and Django admin so operators work in IST.
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True


# ----------------------------------------------------------------------------
# Static files + Cloudflare R2 media storage
# ----------------------------------------------------------------------------
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATIC_ROOT.mkdir(parents=True, exist_ok=True)
_static_dir = BASE_DIR / 'static'
STATICFILES_DIRS = [_static_dir] if _static_dir.is_dir() else []
STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

# Accepts either the short R2_* names or the CLOUDFLARE_R2_* names.
# Bucket that holds the school objects (keys under `schools/`).
R2_BUCKET_NAME = _first_env("R2_BUCKET_NAME", "CLOUDFLARE_R2_BUCKET")
# Optional bucket for college objects (keys under `colleges/`).
R2_COLLEGE_BUCKET_NAME = _first_env(
    "R2_COLLEGE_BUCKET_NAME", "CLOUDFLARE_R2_COLLEGE_BUCKET"
)
R2_ACCESS_KEY_ID = _first_env("R2_ACCESS_KEY_ID", "CLOUDFLARE_R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = _first_env("R2_SECRET_ACCESS_KEY", "CLOUDFLARE_R2_SECRET_ACCESS_KEY")

# Account ID must be ONLY the 32-character id. Strip a pasted URL if present.
R2_ACCOUNT_ID = re.sub(
    r"^https?:/*|\.r2\.cloudflarestorage\.com.*$",
    "",
    _first_env("R2_ACCOUNT_ID", "CLOUDFLARE_R2_ACCOUNT_ID"),
)

# Public delivery host for R2 objects (no scheme, no path). Accepts either
# R2_PUBLIC_DOMAIN or CLOUDFLARE_R2_PUBLIC_BASE; any /schools prefix is stripped
# because this feeds the storage `custom_domain` and objects keep their key path.
R2_PUBLIC_DOMAIN = re.sub(
    r"^https?://", "", _first_env("R2_PUBLIC_DOMAIN", "CLOUDFLARE_R2_PUBLIC_BASE")
).split("/")[0]

# Full public base for school media objects, e.g. https://pub-xxx.r2.dev/schools
R2_SCHOOL_MEDIA_BASE = _first_env(
    "R2_SCHOOL_MEDIA_BASE", "CLOUDFLARE_R2_PUBLIC_BASE"
).rstrip("/")

_r2_values = {
    "R2_BUCKET_NAME": R2_BUCKET_NAME,
    "R2_ACCOUNT_ID": R2_ACCOUNT_ID,
    "R2_ACCESS_KEY_ID": R2_ACCESS_KEY_ID,
    "R2_SECRET_ACCESS_KEY": R2_SECRET_ACCESS_KEY,
    "R2_PUBLIC_DOMAIN": R2_PUBLIC_DOMAIN,
}
_r2_missing = [name for name, value in _r2_values.items() if not value]

if not _r2_missing:
    from config.r2_tls import r2_ca_bundle

    _default_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": R2_BUCKET_NAME,
            "endpoint_url": f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
            "access_key": R2_ACCESS_KEY_ID,
            "secret_key": R2_SECRET_ACCESS_KEY,
            "region_name": "auto",
            "signature_version": "s3v4",
            "default_acl": None,        # R2 does not support ACLs
            "querystring_auth": False,  # plain public URLs, no signing
            "verify": r2_ca_bundle(),
            "custom_domain": R2_PUBLIC_DOMAIN,
            "object_parameters": {
                "CacheControl": "public, max-age=31536000, immutable",
            },
        },
    }
elif DEBUG:
    # Local development without R2: store uploads on disk
    _default_storage = {"BACKEND": "django.core.files.storage.FileSystemStorage"}
    MEDIA_URL = "/media/"
    MEDIA_ROOT = BASE_DIR / "media"
else:
    raise RuntimeError(
        "Cloudflare R2 is not configured. Missing: " + ", ".join(_r2_missing)
    )

STORAGES = {
    "default": _default_storage,
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTH_USER_MODEL = 'users.User'


# ----------------------------------------------------------------------------
# CORS / CSRF
# ----------------------------------------------------------------------------
# Exact frontend origins (add your production domain via the env variable).
CORS_ALLOWED_ORIGINS = _csv_env(
    "CORS_ALLOWED_ORIGINS",
    "https://admission-team.vercel.app,"
    "https://admissionteam.vercel.app,"
    "https://www.admissionteam.com",
)

# Only YOUR Vercel project (production alias + its preview deployments),
# not every *.vercel.app site.
CORS_ALLOWED_ORIGIN_REGEXES = [
    os.getenv(
        "CORS_ORIGIN_REGEX",
        r"^https://(admission-team|admissionteam)(-[a-z0-9-]+)?\.vercel\.app$",
    )
]
if DEBUG:
    CORS_ALLOWED_ORIGIN_REGEXES.append(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")
    for _host in ("localhost", "127.0.0.1"):
        if _host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_host)

CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = _csv_env(
    "CSRF_TRUSTED_ORIGINS",
    ",".join(CORS_ALLOWED_ORIGINS),
)


def _trust_https_origin(host):
    host = (host or "").strip().lstrip(".")
    if not host or host in {"localhost", "127.0.0.1"} or "*" in host:
        return
    origin = host if host.startswith("http://") or host.startswith("https://") else f"https://{host}"
    if origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(origin)


# Canonical website host and deployed frontend host for school profile links.
PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "https://www.admissionteam.com").rstrip("/")
# The deployed Next.js site that serves school profiles.
PUBLIC_FRONTEND_URL = os.getenv(
    "PUBLIC_FRONTEND_URL",
    "https://admission-team.vercel.app",
).rstrip("/")
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
SMS_API_URL = os.getenv("SMS_API_URL", "")
SMS_API_KEY = os.getenv("SMS_API_KEY", "")

# Django admin login is a browser POST. Railway's public domain has to be
# trusted or a correct password is rejected before the session starts.
_trust_https_origin(os.getenv("RAILWAY_PUBLIC_DOMAIN", ""))
_trust_https_origin(os.getenv("RENDER_EXTERNAL_HOSTNAME", ""))
for _public_host in (
    "boardingedu-production-ac84.up.railway.app",
    "boardingedu-production-4144.up.railway.app",
    "boardingedu-6ng7.onrender.com",
    "boardingedu-backend.onrender.com",
):
    _trust_https_origin(_public_host)


# ----------------------------------------------------------------------------
# Security / proxy (Railway)
# ----------------------------------------------------------------------------
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Vercel’s proxy sends the browser host in X-Forwarded-Host. Trusting that
# header makes Django reject boardingedu-bay.vercel.app with HTTP 400.
USE_X_FORWARDED_HOST = False

if not DEBUG:
    SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "True").lower() == "true"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = (
        os.getenv("SECURE_HSTS_INCLUDE_SUBDOMAINS", "True").lower() == "true"
    )
    # Preload is hard to undo, so it is opt-in
    SECURE_HSTS_PRELOAD = os.getenv("SECURE_HSTS_PRELOAD", "False").lower() == "true"

# Related-object dialogs load admin forms in same-origin iframes.
X_FRAME_OPTIONS = "SAMEORIGIN"
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"


# ----------------------------------------------------------------------------
# DRF + JWT
# ----------------------------------------------------------------------------
_renderers = ['rest_framework.renderers.JSONRenderer']
if DEBUG:
    # The browsable API builds HTML forms and extra queries; dev only.
    _renderers.append('rest_framework.renderers.BrowsableAPIRenderer')

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'apps.users.otp_access.VerifiedEmailJWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': ('rest_framework.permissions.DjangoModelPermissionsOrAnonReadOnly',),
    'DEFAULT_RENDERER_CLASSES': _renderers,
    'DEFAULT_PAGINATION_CLASS': 'config.pagination.BoardingEduCursorPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.ScopedRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {
        'counselling': '5/hour',
        'review': '10/hour',
        'enquiry': '10/hour',
        'registration_email': '10/hour',
        'blog_subscribe': '5/hour',
        'school_engagement_visitor': '120/hour',
        'school_engagement_ip': '600/hour',
    },
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'AdmissionTeam API',
    'DESCRIPTION': (
        'Education discovery platform API covering Boarding Schools, '
        'Management Colleges, and Engineering Colleges.'
    ),
    'VERSION': os.getenv('APP_VERSION', '1.0.0'),
    'SERVE_INCLUDE_SCHEMA': False,
    'SERVE_PERMISSIONS': ['rest_framework.permissions.AllowAny'],
    'SERVE_AUTHENTICATION': [],
    'COMPONENT_SPLIT_REQUEST': True,
    'SORT_OPERATIONS': False,
    'SCHEMA_PATH_PREFIX': '/api',
    'SWAGGER_UI_SETTINGS': {'persistAuthorization': True},
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
}


# ----------------------------------------------------------------------------
# Cache / sessions / Celery
# ----------------------------------------------------------------------------
# Redis is used only when REDIS_URL is explicitly set. No probing at startup,
# so a brief Redis hiccup during boot can no longer silently switch the app to
# per-process memory caches and run Celery tasks inside web requests.
def _usable_redis_url(url):
    """Ignore Railway's private Redis hostname outside Railway.

    That hostname does not resolve on Render or a local machine, and the DNS
    lookup hangs longer than the Redis socket timeout.
    """
    url = (url or "").strip()
    if not url:
        return ""
    host = urlparse(url).hostname or ""
    if host.endswith(".internal") and not os.getenv("RAILWAY_ENVIRONMENT"):
        return ""
    return url


REDIS_URL = _usable_redis_url(os.getenv("REDIS_URL", ""))
REDIS_IS_AVAILABLE = bool(REDIS_URL)

if REDIS_IS_AVAILABLE:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                "SOCKET_CONNECT_TIMEOUT": 2,
                "SOCKET_TIMEOUT": 2,
                "IGNORE_EXCEPTIONS": True,  # cache outage must not take the API down
            },
            "KEY_PREFIX": "admissionteam",
        }
    }
    SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
    SESSION_CACHE_ALIAS = "default"
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "admissionteam-fallback-cache",
            "KEY_PREFIX": "admissionteam",
        }
    }
    SESSION_ENGINE = "django.contrib.sessions.backends.db"

SESSION_COOKIE_AGE = 60 * 60 * 24 * 14

CELERY_BROKER_URL = REDIS_URL or "redis://localhost:6379/0"
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ALWAYS_EAGER = not REDIS_IS_AVAILABLE
CELERY_TASK_EAGER_PROPAGATES = True
# Periodic saved-search alert dispatch. Requires a Celery beat process
# (`celery -A config beat`) alongside the worker; the same work can also be
# triggered by cron via `manage.py send_saved_search_alerts`.
CELERY_BEAT_SCHEDULE = {
    "refresh-school-popularity": {
        "task": "apps.schools.tasks.refresh_school_popularity",
        "schedule": crontab(minute=0),
    },
    "saved-search-alerts": {
        "task": "apps.notifications.tasks.deliver_saved_search_alerts",
        "schedule": crontab(hour="*/6"),
    },
    "publish-scheduled-posts": {
        "task": "apps.blogs.tasks.publish_scheduled_posts",
        "schedule": crontab(minute="*"),
    },
}

RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
RESEND_WEBHOOK_SECRET = os.getenv("RESEND_WEBHOOK_SECRET", "").strip()
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "").strip()
EMAIL_HOST = os.getenv("EMAIL_HOST", "").strip()
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").strip().lower() in {"1", "true", "yes"}
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "false").strip().lower() in {"1", "true", "yes"}
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "").strip().replace(" ", "")
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))
EMAIL_REPLY_TO = os.getenv("EMAIL_REPLY_TO", "").strip()
FRONTEND_NAME = os.getenv("FRONTEND_NAME", "AdmissionTeam").strip() or "AdmissionTeam"
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
CLOUDFLARE_EMAIL_API_TOKEN = os.getenv("CLOUDFLARE_EMAIL_API_TOKEN", "").strip()
CLOUDFLARE_EMAIL_ACCOUNT_ID = os.getenv("CLOUDFLARE_EMAIL_ACCOUNT_ID", "").strip()
CLOUDFLARE_EMAIL_FROM = os.getenv("CLOUDFLARE_EMAIL_FROM", "no-reply@admissionteam.com").strip()
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
BREVO_SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL", "").strip()
BREVO_SENDER_NAME = os.getenv("BREVO_SENDER_NAME", "AdmissionTeam").strip()
BREVO_SMTP_LOGIN = os.getenv("BREVO_SMTP_LOGIN", "").strip()
# Optional Brevo contact list for the public blog newsletter. Blank keeps
# subscribers in BoardingEdu only.
BREVO_BLOG_LIST_ID = os.getenv("BREVO_BLOG_LIST_ID", "").strip()
OTP_EXPIRY_SECONDS = int(os.getenv("OTP_EXPIRY_SECONDS", "300"))
OTP_RESEND_COOLDOWN = int(os.getenv("OTP_RESEND_COOLDOWN", "60"))
OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
OTP_BACKEND = os.getenv("OTP_BACKEND", "database").strip().lower()
OTP_DEV_DELIVERY = os.getenv("OTP_DEV_DELIVERY", "").strip().lower() in {"1", "true", "yes"}
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
for _frontend_origin in (FRONTEND_URL, PUBLIC_FRONTEND_URL):
    if _frontend_origin and _frontend_origin not in CORS_ALLOWED_ORIGINS:
        CORS_ALLOWED_ORIGINS.append(_frontend_origin)
    if _frontend_origin and _frontend_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_frontend_origin)
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "resend").strip().lower()
OTP_EMAIL_PROVIDER = os.getenv("OTP_EMAIL_PROVIDER", "auto").strip().lower()
MEILI_URL = os.getenv("MEILI_URL", "").strip().rstrip("/")
MEILI_MASTER_KEY = os.getenv("MEILI_MASTER_KEY", "").strip()
MEILI_INDEX_UID = os.getenv("MEILI_INDEX_UID", "schools").strip() or "schools"
MEILI_TIMEOUT = 2


# ----------------------------------------------------------------------------
# Logging / Sentry
# ----------------------------------------------------------------------------
LOG_LEVEL = os.getenv("DJANGO_LOG_LEVEL", "INFO").upper()

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
        "json": {
            "format": (
                '{{"time": "{asctime}", "level": "{levelname}", '
                '"logger": "{name}", "message": "{message}"}}'
            ),
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose" if DEBUG else "json",
        },
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

SENTRY_DSN = os.getenv("SENTRY_DSN", "").strip()
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration()],
        environment=os.getenv("SENTRY_ENVIRONMENT", "development" if DEBUG else "production"),
        release=os.getenv("APP_VERSION", "1.0.0"),
        traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.0")),
        send_default_pii=False,
    )