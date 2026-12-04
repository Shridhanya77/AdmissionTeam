# 15. Deployment and configuration

## Runtime components

| Component | Repository location | Deployment |
| --- | --- | --- |
| Next.js frontend | `frontend/` | Vercel |
| Django API | `backend/` | Render (`render.yaml`) or Railway (`backend/railway.toml`) |
| PostgreSQL | Managed database | Render or Railway |
| Redis | Railway service | Optional cache/broker |
| Celery worker/beat | `config/celery.py` | Not declared by current Railway configuration |
| Cloudflare R2 | Environment variables | Optional media/public delivery |
| Meilisearch | Environment variables | Optional search accelerator |
| Sentry | Environment variables | Optional error reporting |

## Backend build

The repository includes both `render.yaml` and `backend/railway.toml`. Use the deployment provider and public hostname for the backend service that is actually running. Verify `/healthz` and `/api/` on that hostname before using it as the frontend API.

The Render blueprint declares `https://admissionteam-backend.onrender.com` as its public host; that declaration alone does not confirm that the service is currently deployed. The deploy scripts migrate the database and collect static files. `release.sh`, `build.sh`, and `start.sh` should be reviewed before changing deploy behaviour.

## Database

`DATABASE_URL` is preferred. The settings also support legacy `DB_*` variables. Configure it with the managed PostgreSQL connection URL from the active provider.

The local SQLite files and database dumps are development/backups. PostgreSQL is the intended deployed database.

## Frontend

`NEXT_PUBLIC_API_BASE` selects the Django API base, including `/api` (for example, `https://<live-backend-host>/api`). Set it in Vercel only after the backend health and API-root checks pass; do not use a retired Railway or Render hostname.

Browser API calls go to `/backend-api/...`; `frontend/app/backend-api/[[...path]]/route.ts` forwards each request to the configured backend's `/api/...` route. This is an application route, not a Vercel rewrite. Keep `/api` in `NEXT_PUBLIC_API_BASE`; the proxy removes it from the origin before adding the endpoint path once.

Vercel routes and deployment settings are in `frontend/vercel.json` and the root `vercel.json`.

## Cloudflare Turnstile

For local development, set `DEBUG=True`; the backend skips Turnstile verification. For production, set `TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET_KEY` in the backend provider and `NEXT_PUBLIC_TURNSTILE_SITE_KEY` in Vercel. Keep the secret key only on the backend.

## Redis

Redis, when `REDIS_URL` is usable, supplies:

- Django cache
- sessions
- DRF throttling state
- Celery broker/result backend

Without Redis, Django uses local/process memory caches and Celery eager mode.

The settings reject clearly unusable Railway `.internal` Redis hosts unless `RAILWAY_ENVIRONMENT` is set.

## Celery

Celery modules:

- `backend/config/celery.py`
- `backend/apps/schools/tasks.py`
- `backend/apps/notifications/tasks.py`

When Redis is configured, the intended commands are:

```text
celery -A config worker --loglevel=info
celery -A config beat --loglevel=info
```

No worker or beat service is in `render.yaml`. Deployment must add both services or move tasks to a provider scheduler before scheduled features are production-verified.

## Media

Cloudflare R2 variables support both short names and `CLOUDFLARE_R2_*` names:

- account ID
- access key ID
- secret access key
- bucket
- public domain/base

School URL fields remain URL strings. Public media routes proxy or stream configured R2 objects. Blog and private application uploads use Django storage configuration.

## Email

`EMAIL_PROVIDER` supports Brevo, Resend, or Cloudflare email. `OTP_EMAIL_PROVIDER=auto` is also supported. Configure provider credentials as Railway service variables.

Provider-related settings include:

- sender address/name
- provider API credentials
- Resend webhook secret
- unsubscribe and notification behavior

The repository does not contain credentials or secret values.

## Search

Meilisearch variables:

- `MEILI_URL`
- `MEILI_MASTER_KEY`
- `MEILI_INDEX_UID`

Search signals update the index for school changes. SQL search remains a fallback or alternative.

## Security and host settings

Environment settings control:

- `SECRET_KEY`
- `DEBUG`
- allowed hosts
- CORS origins
- CSRF trusted origins
- frontend/public site URLs
- HTTPS and proxy behavior
- optional Sentry DSN

Production should use HTTPS and a restricted CORS/CSRF origin set. Include `https://admission-team.vercel.app` in both `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`; `render.yaml` also retains the old `admissionteam.vercel.app` alias. The preview regex must remain scoped to those Vercel project names.

## Operational URLs

- API health: `/healthz`
- API readiness: `/readyz`
- Django API root: `/api/`
- Django Admin: `/admin/`
- API schema: `/api/schema/swagger-ui/`

## Environment example

Backend variables are documented in `backend/.env.example`. It is safe to use as a variable inventory, but users should replace names and values only in their local environment or secret manager.
