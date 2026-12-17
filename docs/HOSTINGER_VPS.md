# Hostinger VPS deployment (Next.js + Django)

The homepage can load while listing pages and logins fail when the **Django API is not running** or **not reachable** from Next.js. Symptoms:

- `http://your-domain/healthz` shows the Next.js “School discovery” page instead of `{"status":"ok"}`
- `http://your-domain/api/` returns HTML, not JSON
- State/city listing URLs show a minimal error layout
- Browser network tab: `/backend-api/...` fails or times out

## Architecture on one VPS

| Path | Service |
| --- | --- |
| `/` | Next.js (`next start`, port 3000) |
| `/api/` | Django/Gunicorn (port 8000) — via nginx **or** Next.js rewrite when `SELF_HOSTED=1` / `.nip.io` site URL |
| `/healthz`, `/admin/`, `/static/` | Django |
| `/backend-api/*` | Next.js proxy → **127.0.0.1:8000** (browser same-origin API) |

Ready-made configs: `deploy/hostinger/` (nginx single-proxy and split layouts, systemd units, frontend env template).

**Important:** Set `NEXT_PUBLIC_SITE_URL` to your nip.io (or real) host **before** `npm run build`. The build uses that host to enable loopback API routing. If it is missing, the app may still call Render and listings will fail offline.

## 1. Backend `.env` (example)

```env
DEBUG=False
SECRET_KEY=<generate-a-long-random-key>
DATABASE_URL=postgres://user:pass@127.0.0.1:5432/admissionteam
ALLOWED_HOSTS=admissionteam.191-215-52-117.nip.io,127.0.0.1,localhost
FRONTEND_URL=http://admissionteam.191-215-52-117.nip.io
PUBLIC_FRONTEND_URL=http://admissionteam.191-215-52-117.nip.io
PUBLIC_SITE_URL=http://admissionteam.191-215-52-117.nip.io
SECURE_SSL_REDIRECT=False
```

Run migrations and start Gunicorn from `backend/`:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 127.0.0.1:8000
```

Verify locally on the VPS:

```bash
curl -s http://127.0.0.1:8000/healthz
curl -s http://127.0.0.1:8000/api/cms/config/ | head
```

## 2. Frontend build env

Build with your **public** API URL (what nginx exposes):

```env
NEXT_PUBLIC_SITE_URL=http://admissionteam.191-215-52-117.nip.io
NEXT_PUBLIC_API_BASE=http://admissionteam.191-215-52-117.nip.io/api
# Server-side only (SSR): talk to Gunicorn on loopback (faster, no SSL)
API_BASE_URL=http://127.0.0.1:8000/api
```

```bash
cd frontend
npm ci
npm run build
npm run start   # port 3000
```

Rebuild after changing any `NEXT_PUBLIC_*` variable.

## 3. Nginx example

```nginx
server {
    listen 80;
    server_name admissionteam.191-215-52-117.nip.io;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /healthz {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /admin/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        proxy_pass http://127.0.0.1:8000;
    }

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Reload nginx, then check:

- `http://admissionteam.191-215-52-117.nip.io/healthz` → JSON ok
- `http://admissionteam.191-215-52-117.nip.io/backend-api/cms/config/` → JSON
- `http://admissionteam.191-215-52-117.nip.io/india/tamil-nadu/schools/` → full listing

## 4. Default Render API

If `NEXT_PUBLIC_API_BASE` is unset, the app uses `https://admissionteam-backend.onrender.com/api`. That can work for demos but is slow (cold start) and will break listings when Render is down. On a VPS, always point API env vars at **your** Django process.

## 5. HTTPS later

When you add a real domain and TLS, set `SECURE_SSL_REDIRECT=True`, update URLs to `https://`, and add the domain to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` (or use `FRONTEND_URL` / `PUBLIC_FRONTEND_URL` as above).