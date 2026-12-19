# Resolve — Customer Support Management Platform

Resolve is a production-minded, multi-tenant customer support ticketing platform.
Support teams manage tickets, conversations (public replies **and** internal notes),
teams, customers, notifications and audit history — while customers get a branded
self-service portal where they can open and follow up on their own tickets.

Everything shown in the UI is real data served by the API and computed from the
database. There are no mock stats and no dead buttons; every permission is
enforced **server-side**.

---

## Table of contents

1. [Features](#features)
2. [Tech stack](#tech-stack)
3. [Repository structure](#repository-structure)
4. [Prerequisites](#prerequisites)
5. [Quick start](#quick-start)
6. [Demo data & credentials](#demo-data--credentials)
7. [Background tasks](#background-tasks)
8. [Testing](#testing)
9. [Architecture](#architecture)
   - [Data model & relationships](#data-model--relationships)
   - [Roles & permission model](#roles--permission-model)
   - [Organization data isolation](#organization-data-isolation)
   - [Internal notes are never exposed to customers](#internal-notes-are-never-exposed-to-customers)
10. [API documentation](#api-documentation)
11. [Deployment](#deployment)
    - [Frontend on Vercel](#frontend-on-vercel)
    - [Backend on a Django host](#backend-on-a-django-host)
    - [Environment variables](#environment-variables)
12. [Known limitations](#known-limitations)

---

## Features

**Staff application** (`/`)

- **Auth & RBAC** — email/password registration and login (token auth), profile,
  change password, password reset. Role-based permissions per organization.
- **Dashboard** — ticket totals, open/pending/resolved/closed/unassigned counts,
  average resolution time, ticket volume over the last 30 days, tickets by
  priority, team workload — all computed from the database by
  `GET /api/tickets/dashboard/stats/`.
- **Tickets** — paginated list with search + status/priority/team/agent filters,
  ticket detail with conversation thread, status & priority transitions, bulk
  actions, categories, assignment, SLA-style timestamps.
- **Conversations** — public replies to the customer **and** internal notes
  (visible to staff only, badged `INTERNAL NOTE` in the UI and filtered out by
  the API for customers).
- **Customers** — org-scoped customer directory with ticket counts; customers
  created by staff can be linked to portal accounts.
- **Teams** — create teams, manage membership, see per-team open-ticket workload.
- **Organizations** — multi-tenant orgs; users can belong to several; owners can
  manage memberships and roles.
- **Notifications** — in-app notification list, unread count, mark-read /
  mark-all-read, generated on real events (assignment, replies, mentions of
  state changes).
- **Audit log** — every ticket mutation is recorded with actor, action and
  changes; visible in settings and per-ticket (`/api/audit/…`).
- **Settings / profile** — organization settings, member management, profile.

**Customer portal** (`/portal`)

- Separate sign-in / sign-up, "my tickets" list (only the caller's own tickets),
  ticket detail with public conversation, reply box, and new-ticket form.
- Internal notes and other customers' tickets are invisible here — enforced by
  the API, plus a defense-in-depth client-side filter.

## Tech stack

| Layer     | Technology |
|-----------|------------|
| Frontend  | React 19 + TypeScript, Vite, Tailwind CSS 3, React Router, TanStack Query, React Hook Form + Zod, Recharts, Radix-based UI primitives |
| Backend   | Python 3.12+, Django 6.1, Django REST Framework, django-filter, drf-spectacular (OpenAPI), django-cors-headers, python-decouple |
| Database  | PostgreSQL (primary). Tests also run against PostgreSQL; SQLite is not required. |
| Auth      | DRF `TokenAuthentication` (frontend stores the token; `Authorization: Token …`) |
| Background| Database-backed task queue (`tasks` app) + `manage.py process_tasks` worker |
| Tests     | Backend: Django test runner. Frontend: Vitest + React Testing Library + jsdom. |

## Repository structure

```
Resolve/
├── backend/                     # Django project
│   ├── config/                  # settings, root urls
│   ├── accounts/                # custom User, auth endpoints, password reset
│   ├── organizations/           # orgs + memberships (roles)
│   ├── teams/                   # teams + team membership
│   ├── customers/               # org-scoped customers
│   ├── tickets/                 # tickets, categories, bulk, dashboard stats
│   ├── conversations/           # messages (public/internal) + attachments
│   ├── notifications/           # in-app notifications
│   ├── audit/                   # audit log
│   ├── tasks/                   # background task queue + worker command
│   ├── common/                  # shared permission classes & helpers
│   ├── requirements.txt
│   └── .env.example
└── frontend/                    # React + Vite SPA
    ├── src/
    │   ├── pages/               # staff pages (+ auth/, portal/)
    │   ├── components/          # layout, ui primitives, auth guard
    │   ├── context/             # AuthContext
    │   ├── lib/                 # axios client, utils, navigator
    │   ├── test/                # vitest setup, render helpers
    │   └── routes.tsx
    ├── vercel.json              # SPA rewrite rule
    └── .env.example
```

## Prerequisites

- **Python 3.12+** (Render pins `PYTHON_VERSION=3.12.10` in `render.yaml`) and `pip` (virtualenv recommended)
- **Node.js 22.x** and npm (pinned in `frontend/.nvmrc` and `engines.node`)
- **PostgreSQL 14+** (any instance you can create a database on)

## Quick start

### 1. PostgreSQL

Create a database and role (adjust host/port to your instance):

```sql
CREATE ROLE resolve_app LOGIN PASSWORD 'resolve_app_dev';
CREATE DATABASE resolve_db OWNER resolve_app;
```

> **This workspace's dev instance** runs on port **5433** with trust auth
> (`POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5433`). For a normal local install on
> port 5432 you can omit those two variables.

### 2. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # then edit values (see table below)
python manage.py migrate
python manage.py seed_demo    # demo org, users, tickets, messages, notifications
python manage.py runserver 0.0.0.0:8000
```

API root: `http://127.0.0.1:8000/api/`
Swagger UI: `http://127.0.0.1:8000/api/docs/` · ReDoc: `/api/redoc/` ·
OpenAPI schema: `/api/schema/` · Liveness probe: `/health`

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env          # VITE_API_URL=http://127.0.0.1:8000
npm run dev                   # http://127.0.0.1:5173
```

### 4. Background worker (separate terminal)

```bash
cd backend && source .venv/bin/activate
python manage.py process_tasks --loop --interval 5
```

Without a worker, queued jobs (e.g. password-reset emails) stay pending in the
database until a worker picks them up.

## Demo data & credentials

`python manage.py seed_demo` creates a demo organization ("Demo Corporation"),
staff users, portal customers, teams, categories, ~10 tickets with conversation
history (including internal notes), notifications and audit entries.

It is **idempotent**: it deletes and re-creates its own `*@demo.resolve.local`
users and demo tickets each run.

| Role               | Email                             | Password      |
|--------------------|-----------------------------------|---------------|
| Organization Owner | `owner@demo.resolve.local`        | `DemoPass123!`|
| Support Manager    | `manager@demo.resolve.local`      | `DemoPass123!`|
| Support Agent      | `agent@demo.resolve.local`        | `DemoPass123!`|
| Customer (portal)  | `customer@demo.resolve.local`     | `DemoPass123!`|

Extra seeded logins: `agent2@…`, `customer2@…`, `support@…` (same password).

- Staff app: `http://127.0.0.1:5173/login`
- Customer portal: `http://127.0.0.1:5173/portal/login`

## Background tasks

The backend includes a durable, database-backed task queue (`tasks` app):

- `tasks.services.enqueue(name, **payload)` writes a `QueuedTask` row
  (`pending`, attempts, `run_at`, JSON payload).
- `python manage.py process_tasks` claims due rows with
  `SELECT … FOR UPDATE SKIP LOCKED` (safe for multiple workers), executes the
  registered handler, marks rows `done`, and retries failures with exponential
  backoff until `max_attempts`, after which the row is `failed` with the error
  stored. Failures are visible in Django admin (filter by `failed`) and can be
  requeued with `python manage.py retry_failed_tasks` (or the admin action).
- Handlers are plain functions registered with `@register("name")`
  (see `accounts/tasks.py`); handler modules come from the comma-separated
  `TASK_HANDLER_MODULES` environment variable (default `accounts.tasks`).
- First real use: **password-reset emails** are enqueued by
  `POST /api/auth/password-reset/request/` and delivered by the worker.
  `send_mail` is called with `fail_silently=False`, so SMTP errors fail and
  retry the task instead of being reported as success.
- Tasks are inspectable/editable in Django admin (`/admin/`), and the worker
  also runs as a one-shot command for cron:

  ```bash
  */1 * * * * cd /path/to/backend && .venv/bin/python manage.py process_tasks
  ```

  On Render, run the dedicated **worker** service defined in `render.yaml` so
  delivery does not depend on web request lifecycles.

## Testing

### Backend (Django test runner)

```bash
cd backend
python manage.py test
# or, to reuse the test database:
python manage.py test --keepdb
```

Coverage includes: auth (register/login/logout/me/change-password), role-based
permission enforcement, org data isolation (a member of org A cannot read or
write org B's tickets/customers/teams), customer portal isolation (customers see
only their own tickets), internal-note filtering, ticket CRUD + transitions +
bulk actions, dashboard stats, notifications, audit log, and the background task
queue (enqueue → process → retry → permanent failure, plus the password-reset
email flow).

**Last run: `Ran 60 tests … OK`.** (Run `python manage.py test` to reproduce;
the suite covers auth, security, tenant isolation, attachments and background
tasks.)

### Frontend (Vitest + React Testing Library) — **25 tests, all passing**

```bash
cd frontend
npm test          # = vitest run
```

Covers: staff and portal login render/submit success/error paths and role-aware
post-login routing (staff → dashboard, customers → portal, accounts with no
organization → organization setup), `RequireAuth` redirect behaviour (including
the portal redirect target), `AuthContext` session persist/clear plus wiping
cached query data on login/logout, `Layout` access guards (no-org onboarding,
customer → portal, staff → dashboard), tickets list rendering + empty state +
status filter wired to the API query params, teams page permission-dependent
controls (owner vs agent) and team creation, and portal ticket detail rendering
public replies while **never** rendering internal notes.

**Last run: `Test Files 8 passed (8) · Tests 25 passed (25)`.**

Production build (runs `tsc -b && vite build`, strict flags):

```bash
cd frontend && npm run build    # passes; only a >500 kB chunk-size warning
```

### Manual browser verification (performed against the running stack)

- Staff login → dashboard shows real stats (5 total / 3 open tickets, 8 h avg
  resolution, team workload) with **zero console errors**.
- Tickets list → detail → status change persists (`PATCH 200`, UI updates);
  conversation shows public replies + `INTERNAL NOTE` badges for staff.
- Customers, teams, organizations, settings, profile pages render real data.
- Portal login as `customer@demo.resolve.local` → sees **only** their own
  tickets; ticket detail shows public replies but **no internal note**.
- New customer registration → org created → empty-state dashboards.

## Architecture

### Data model & relationships

```
User (custom, email as username)
 └─ OrganizationMember (user ↔ organization, role: owner|manager|agent)  ← RBAC anchor
      ├─ Organization
      │    ├─ Team ── TeamMember (team ↔ OrganizationMember)
      │    ├─ Customer (org-scoped; optional link to portal User)
      │    └─ Ticket (org, customer, optional team/agent, status, priority, category)
      │         ├─ TicketMessage (public reply | internal note, author)
      │         ├─ Attachment (message ↔ file)
      │         └─ AuditLogEntry (actor, action, changes JSON)
      └─ Notification (recipient, type, link)

QueuedTask (background queue — global, no org data)
```

- **Organization** is the tenant boundary: tickets, customers, teams,
  notifications and audit rows all carry `organization`.
- A user can belong to several organizations; the active organization is chosen
  in the UI and sent/derived per request.
- **Ticket** belongs to one customer and one organization; assignment is via
  `Team` and/or staff `OrganizationMember`.
- **TicketMessage** is either a public reply (visible to the ticket's customer)
  or an internal note (staff only).
- **Notification** is addressed to a user inside an organization and links to
  the relevant ticket.

### Roles & permission model

Roles live on `OrganizationMember` (per org, not global):

| Role    | Capabilities |
|---------|--------------|
| `owner` | Everything a manager can do **plus** org settings, member/role management, deleting the org |
| `manager` | Everything an agent can do plus team management, assignment, bulk actions, audit log, viewing all org tickets/customers |
| `agent` | Work assigned to/visible in their org: read tickets & customers, reply, add internal notes, transition status/priority |
| customer (portal user) | No staff role at all — sees only tickets where **they** are the customer |

Enforcement is server-side via `common/permissions.py`:

- `IsAuthenticatedOrgMember` — caller must belong to the org in the URL/data.
- `IsOrgStaff` — owner/manager/agent only (portal customers rejected).
- `IsOrgManager` — owner/manager only (team & membership management).
- `OrganizationScoped` — object-level check: the row's org must be one of the
  caller's organizations.
- `CanManageTicket` — write transitions/assignment require staff role.
- `CanViewCustomerData` — object-level org check for customer PII.
- `IsPlatformAdmin` — global admin flag for cross-org administration.

The frontend mirrors these roles to hide controls, but hiding is cosmetic —
every rule is re-checked by the API.

### Organization data isolation

- Every org-scoped queryset is filtered to the caller's organizations
  (`common.permissions.user_organization_ids`), and object permission checks
  re-verify org membership per object — a member of org A requesting
  `/api/tickets/{id_of_org_B}` receives **404/403**, never data.
- Customers' portal sessions additionally filter to tickets where
  `ticket.customer.user == request.user`.
- Tests in `tickets/tests.py`, `customers`/`teams` suites assert cross-org
  reads and writes are rejected.

### Internal notes are never exposed to customers

Three independent layers:

1. **Serializer/API** — the portal-facing message endpoints omit
   `message_type=internal` rows for non-staff callers.
2. **Permission classes** — customers lack `IsOrgStaff`, so staff-only actions
   (e.g. posting an internal note) are rejected server-side.
3. **Client-side defense-in-depth** — `portal/ticket-detail.tsx` filters out
   any message with `is_internal`/`message_type === "internal"` before render,
   and a dedicated test asserts a leaked note would still never appear.

## API documentation

Interactive documentation (generated with drf-spectacular):

`/api/docs/` etc. are only exposed in development (`DEBUG=True`) or when
`ENABLE_API_DOCS=True` in production, in which case they require an
authenticated Django **staff** user (`IsAdminUser`). In production the browsable
API renderer is disabled and responses are JSON only.

| URL                        | Format |
|----------------------------|--------|
| `http://127.0.0.1:8000/api/docs/`   | Swagger UI |
| `http://127.0.0.1:8000/api/redoc/`   | ReDoc |
| `http://127.0.0.1:8000/api/schema/`  | OpenAPI YAML |

### Endpoint reference

All endpoints are prefixed with the API host (`http://127.0.0.1:8000`).
Authentication: `Authorization: Token <token>` (obtained from
`POST /api/auth/login/`). List endpoints are paginated (`?page=N`,
`{count, next, previous, results}`) and support `?search=` / `?ordering=` /
filters where noted.

**Auth** (`/api/auth/`)

| Method | Path | Notes |
|--------|------|-------|
| POST | `/register/` | Create account (staff signup) |
| POST | `/login/` | Returns `{token, user}` |
| POST | `/logout/` | Deletes all API tokens for the user (server-side revocation) |
| GET  | `/me/` | Current user |
| POST | `/change-password/` | |
| POST | `/password-reset/request/` | Enqueues reset email (no enumeration) |
| POST | `/password-reset/confirm/` | |

**Organizations** (`/api/organizations/`)

| Method | Path | Notes |
|--------|------|-------|
| GET/POST | `/` | Orgs the caller belongs to |
| GET/PATCH/DELETE | `/{id}/` | Owner may delete |
| GET/POST | `/{id}/memberships/` | Owner/manager manage members |
| PATCH/DELETE | `/{id}/memberships/{id}/` | Change/remove role |
| GET | `/memberships/` | Caller's orgs + `user_membership_role` |

**Teams** (`/api/organizations/{org_id}/teams/`)

| Method | Path |
|--------|------|
| GET/POST | `/` |
| GET/PATCH/DELETE | `/{id}/` |
| GET/POST | `/{id}/members/` |
| DELETE | `/{id}/members/{id}/` |

**Customers** (`/api/organizations/{org_id}/customers/`)

| Method | Path |
|--------|------|
| GET/POST | `/` |
| GET/PATCH/DELETE | `/{id}/` |
| GET | `/{id}/tickets/` |

**Tickets** (`/api/tickets/`)

| Method | Path | Notes |
|--------|------|-------|
| GET/POST | `/` | Filters: `status`, `priority`, `team`, `assigned_agent`, `search` |
| GET/PATCH/DELETE | `/{id}/` | |
| GET/POST | `/categories/` | |
| GET/POST | `/{id}/messages/` | Staff can post `internal` notes; customers post public replies |
| POST | `/bulk/` | Bulk status/assignment actions |
| GET | `/dashboard/stats/` | Aggregated dashboard numbers |

**Conversations** (`/api/conversations/`)

| Method | Path |
|--------|------|
| POST | `/messages/{id}/attachments/` | Multipart upload (`file`); validated size/extension, private storage |
| GET | `/attachments/{id}/download/` | Authenticated stream of the private file |
| DELETE | `/attachments/{id}/` | Uploader or platform admin only |

**Notifications** (`/api/notifications/`)

| Method | Path |
|--------|------|
| GET | `/` |
| GET | `/unread-count/` |
| POST | `/{id}/read/` |
| POST | `/read-all/` |

**Audit** (`/api/audit/`)

| Method | Path |
|--------|------|
| GET | `/` |
| GET | `/tickets/{id}/` |

**Meta**: `GET /health` → `{"status": "ok"}`; `GET /admin/` (Django admin).

## Deployment

The repository is laid out for **Vercel (frontend)** + **Render (Django API web
service and background worker)** + **Supabase PostgreSQL** + **private
S3-compatible storage** (Supabase Storage or AWS S3) + configurable **SMTP**.
Committed deployment files: `frontend/vercel.json`, `frontend/.nvmrc`,
`frontend/package.json` (`engines.node`), root `render.yaml`, root
`.gitignore`.

### 1. Supabase PostgreSQL

1. Create a Supabase project and note the database password.
2. In **Connect**, copy the connection string for the mode you want:
   - **Transaction pooler** (port `6543`): best for serverless/short-lived
     connections. Set `DISABLE_SERVER_SIDE_CURSORS=True` and
     `DB_CONN_MAX_AGE=0` (the values in `render.yaml`).
   - **Session pooler** (port `5432`) or direct connection: set
     `DISABLE_SERVER_SIDE_CURSORS=False`; a non-zero `DB_CONN_MAX_AGE` is fine.
3. Set `DATABASE_URL` on Render, including `?sslmode=require` (or set
   `POSTGRES_SSLMODE=require`). The app reads `DATABASE_URL` first and falls
   back to `POSTGRES_HOST`/`POSTGRES_PORT`/`POSTGRES_DB`/`POSTGRES_USER`/
   `POSTGRES_PASSWORD` for local development.
4. **Migrations are a release step, not a web request.** `render.yaml` sets the
   web service's `preDeployCommand` to `python manage.py migrate --noinput`.
   Never run migrations from the worker or from application startup. If the
   transaction pooler rejects a migration, run
   `python manage.py migrate --noinput` once locally/CI against the
   session/direct connection string before deploying.

`DB_CONN_MAX_AGE` defaults to `60` seconds in the app; `DB_CONN_HEALTH_CHECKS`
defaults to `True`. Local development defaults to `POSTGRES_PORT=5433` (override
to `5432` for a standard local install), `POSTGRES_SSLMODE=prefer`, and
`DISABLE_SERVER_SIDE_CURSORS=False`.

### 2. Frontend on Vercel

1. Import the repository in Vercel and set **Root Directory** to `frontend/`.
2. Vercel uses `frontend/vercel.json` (framework `vite`, `npm ci`,
   `npm run build`, output `dist`, SPA rewrite `/(.*) -> /index.html`). Node is
   pinned to **22.x** via `frontend/.nvmrc` and `engines.node` in
   `frontend/package.json`.
3. In **Settings → Environment Variables**, add **`VITE_API_URL`** for
   Production (and Preview if desired), e.g. `https://resolve-api.onrender.com`
   — the backend origin with **no trailing `/api`** and no trailing slash.
4. Redeploy after changing env vars: Vite inlines `VITE_API_URL` at build time.

### 3. Backend + worker on Render (Blueprint)

`render.yaml` at the repository root defines two Python services using
`rootDir: backend` (Python pinned to `3.12.10` via `PYTHON_VERSION`, since
Django 6.1 requires Python 3.12+):

- **`resolve-api`** (web): build
  `pip install -r requirements.txt && python manage.py collectstatic --noinput`,
  pre-deploy `python manage.py migrate --noinput`, start
  `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT ...`, health check
  `/health`.
- **`resolve-worker`** (worker): start
  `python manage.py process_tasks --loop --interval 5` — a persistent process
  that keeps retrying failed emails/tasks with backoff. It does not run
  migrations.

Dashboard steps:

1. Push the repo to GitHub/GitLab (not done in this workspace).
2. In Render: **New → Blueprint**, select the repo, and apply `render.yaml`.
   Render creates both services.
3. For every `sync: false` variable in `render.yaml`, enter the values in the
   Render dashboard (environment variables are shared by both services via the
   YAML anchor; set them on each service or via a Render Environment Group).
   Required values:
   - `DJANGO_SECRET_KEY` — random 50+ characters
   - `DJANGO_ALLOWED_HOSTS` — e.g. `resolve-api.onrender.com`
   - `DJANGO_CSRF_TRUSTED_ORIGINS` — e.g.
     `https://resolve-api.onrender.com,https://your-app.vercel.app`
   - `CORS_ALLOWED_ORIGINS` — your Vercel frontend origin(s), e.g.
     `https://your-app.vercel.app`
   - `FRONTEND_BASE_URL` — your Vercel frontend origin (used in reset links)
   - `DATABASE_URL` — Supabase connection string (with `sslmode=require`)
   - `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
     `DJANGO_DEFAULT_FROM_EMAIL` — SMTP credentials (see below)
   - `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`,
     `AWS_S3_REGION_NAME`, `AWS_S3_ENDPOINT_URL` — private bucket storage (see
     below)
4. **Production fail-fast:** when `DJANGO_DEBUG=False`, the app refuses to boot
   (`ImproperlyConfigured`) if `DJANGO_SECRET_KEY` is the default or shorter than
   50 characters, `DJANGO_ALLOWED_HOSTS` is empty or contains `*`,
   `CORS_ALLOWED_ORIGINS` or `DJANGO_CSRF_TRUSTED_ORIGINS` is empty, the email
   backend is a console/locmem/file/dummy backend (or SMTP without
   `EMAIL_HOST`), `EMAIL_USE_TLS` and `EMAIL_USE_SSL` are both true, or
   `USE_S3_STORAGE=True` without access key/secret/bucket. Fix the environment
   rather than bypassing it.
5. Create the first platform admin after the first successful deploy using a
   one-off Render shell/job:
   `python manage.py createsuperuser` (or `python manage.py seed_demo` only for
   non-production demos). `/admin/` is where failed `QueuedTask` rows can be
   inspected and requeued, or run `python manage.py retry_failed_tasks`.

HTTPS/security behind Render's proxy: `SECURE_PROXY_SSL_HEADER`
(`X-Forwarded-Proto: https`) is enabled in production, `SECURE_SSL_REDIRECT`
defaults to `True` (`/health` is exempt), HSTS defaults to 31,536,000 seconds
with subdomains, session/CSRF cookies are `Secure`/`HttpOnly`, and
`SECURE_CONTENT_TYPE_NOSNIFF`/`X_FRAME_OPTIONS=DENY` are set. The browsable DRF
renderer is disabled and API docs are disabled unless `ENABLE_API_DOCS=True`
(and even then require a staff user).

### 4. Private attachment storage (Supabase Storage S3 or AWS S3)

Attachments are **never** publicly served from `/media/` and Django has no media
route. Files are validated (non-empty, max `ATTACHMENT_MAX_SIZE_BYTES`, default
10 MB, allow-listed extensions), stored through Django's default storage, and
streamed only through the authenticated
`GET /api/conversations/attachments/{id}/download/` endpoint, which enforces
ticket/message visibility (customers can never access internal-note
attachments). The frontend downloads via an authenticated blob request.

For production set `USE_S3_STORAGE=True` and a **private** bucket:

- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
- `AWS_STORAGE_BUCKET_NAME`
- `AWS_S3_ENDPOINT_URL` — e.g. for Supabase Storage:
  `https://<project-ref>.supabase.co/storage/v1/s3`
- `AWS_S3_REGION_NAME` — your bucket/project region
- `AWS_S3_SIGNATURE_VERSION=s3v4`, `AWS_S3_ADDRESSING_STYLE=path` (defaults)
- `AWS_QUERYSTRING_EXPIRE=300` (defensive expiration for signed URLs; the API
  does not redirect to them)

Supabase Storage dashboard steps: create a **private** bucket (e.g.
`resolve-attachments`), create S3 access keys under **Project Settings →
Storage → S3 access keys**, and grant access to that bucket. Do not enable
public bucket access or a public policy. The app uses `default_acl=None` and
`file_overwrite=False`. Local development without S3 uses
`FileSystemStorage` under `backend/media/` (ignored by git).

### 5. Email / SMTP

Development defaults to `DJANGO_EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend`
(the worker prints reset emails). For production:

| Variable | Example / notes |
|----------|-----------------|
| `DJANGO_EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` |
| `EMAIL_HOST` | e.g. `smtp.resend.com` / `smtp.sendgrid.net` / Mailgun host |
| `EMAIL_PORT` | `587` (STARTTLS) or `465` (SSL) |
| `EMAIL_HOST_USER` | SMTP username |
| `EMAIL_HOST_PASSWORD` | SMTP password/API key (secret) |
| `EMAIL_USE_TLS` | `True` for port 587 STARTTLS, `False` for port 465 SSL |
| `EMAIL_USE_SSL` | `False` for port 587, `True` for port 465 (never both TLS+SSL) |
| `EMAIL_TIMEOUT` | `10` seconds |
| `DJANGO_DEFAULT_FROM_EMAIL` | verified sender, e.g. `Resolve <support@yourdomain.com>` |
| `FRONTEND_BASE_URL` | frontend origin used to build password-reset links |

Failed deliveries propagate (`fail_silently=False`): the task stays pending and
retries with exponential backoff up to `max_attempts`, then becomes `failed`
with the error stored. Requeue failures with
`python manage.py retry_failed_tasks` or from Django admin.

### Alternative Django hosts

Any host that runs Python WSGI + PostgreSQL + a persistent worker works:

```bash
pip install -r requirements.txt
python manage.py collectstatic --noinput   # required: manifest static storage
python manage.py migrate --noinput         # release step
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
# separate persistent worker:
python manage.py process_tasks --loop --interval 5
```

Static files are served by WhiteNoise using Django 6 `STORAGES` with
`whitenoise.storage.CompressedManifestStaticFilesStorage`; `collectstatic`
must run before the web process starts (otherwise manifest lookups fail), and
`backend/staticfiles/` is generated/ignored.

### Environment variables (exact names)

**Backend** (`.env` for local dev; see `backend/.env.example`):

| Variable | Default | Purpose |
|----------|---------|---------|
| `DJANGO_SECRET_KEY` | dev value | **Required in prod**, random 50+ chars |
| `DJANGO_DEBUG` | `True` | Set `False` in production (enables fail-fast + security) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hosts; no `*` in prod |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | localhost:5173 origins | Comma-separated HTTPS origins; required in prod |
| `CORS_ALLOWED_ORIGINS` | empty | Comma-separated frontend origins; required in prod |
| `DATABASE_URL` | — | `postgresql://user:pass@host:port/db?sslmode=require` (takes precedence) |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `resolve_db` / `resolve_app` / `resolve_app_dev` | Fallback DB config |
| `POSTGRES_HOST` / `POSTGRES_PORT` | `127.0.0.1` / `5433` | Fallback DB host/port |
| `POSTGRES_SSLMODE` | `prefer` | Use `require` for Supabase (unless in URL) |
| `DB_CONN_MAX_AGE` | `60` | Seconds; use `0` with Supabase transaction pooling |
| `DB_CONN_HEALTH_CHECKS` | `True` | Validate reused connections |
| `DISABLE_SERVER_SIDE_CURSORS` | `False` | `True` for Supabase transaction pooling (port 6543) |
| `FRONTEND_BASE_URL` | `http://localhost:5173` | Password-reset link base |
| `ENABLE_API_DOCS` | `True` in DEBUG, else `False` | Exposes `/api/schema|docs|redoc/` staff-only |
| `DJANGO_EMAIL_BACKEND` | console backend | Set `django.core.mail.backends.smtp.EmailBackend` in prod |
| `EMAIL_HOST` / `EMAIL_PORT` | empty / `587` | SMTP server |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | empty | SMTP credentials |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | `True` / `False` | STARTTLS on 587 or SSL on 465 |
| `EMAIL_TIMEOUT` | `10` | SMTP timeout (seconds) |
| `DJANGO_DEFAULT_FROM_EMAIL` | `Resolve <noreply@resolve.local>` | From address |
| `ATTACHMENT_MAX_SIZE_BYTES` | `10485760` (10 MB) | Upload size cap |
| `MEDIA_ROOT` | `backend/media` | Local disk upload directory (only used when `USE_S3_STORAGE=False`) |
| `USE_S3_STORAGE` | `False` | `True` to use private S3-compatible storage |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | — | S3 credentials (required when `USE_S3_STORAGE=True`) |
| `AWS_STORAGE_BUCKET_NAME` | — | Private bucket name |
| `AWS_S3_REGION_NAME` | — | Bucket/project region |
| `AWS_S3_ENDPOINT_URL` | — | S3 endpoint (e.g. Supabase Storage `/storage/v1/s3`) |
| `AWS_S3_SIGNATURE_VERSION` / `AWS_S3_ADDRESSING_STYLE` | `s3v4` / `path` | S3 compatibility |
| `AWS_QUERYSTRING_EXPIRE` | `300` | Signed URL lifetime (seconds) |
| `TASK_HANDLER_MODULES` | `accounts.tasks` | Comma-separated handler modules loaded by the worker |
| `THROTTLE_AUTH_LOGIN` / `THROTTLE_AUTH_REGISTER` / `THROTTLE_AUTH_PASSWORD_RESET` | `10/min` / `10/hour` / `10/hour` | DRF scoped throttle rates |
| `DJANGO_SECURE_SSL_REDIRECT` / `DJANGO_SECURE_HSTS_SECONDS` / `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` / `DJANGO_SECURE_HSTS_PRELOAD` / `DJANGO_SECURE_REFERRER_POLICY` | `True` / `31536000` / `True` / `False` / `same-origin` | Production security overrides |

Note: throttle counters use Django's cache. The default per-process
`LocMemCache` enforces limits per Gunicorn worker; for a single global limit
across multiple workers/instances, configure a shared cache backend in
`settings.py` (e.g. Redis) before relying on it as an abuse control.

**Frontend** (`frontend/.env`, see `frontend/.env.example`; Vercel dashboard in
production):

| Variable | Purpose |
|----------|---------|
| `VITE_API_URL` | Backend origin, e.g. `https://resolve-api.onrender.com` (no trailing `/api` or slash) |

## Known limitations

- **External integrations are not verified in this workspace**: Supabase,
  Supabase Storage/S3, SMTP delivery, Render and Vercel configurations are
  implemented/configured but require real credentials and a deployed environment
  to test end-to-end.
- **Email delivery in development** uses the console backend — password-reset
  links are printed by the worker terminal, not delivered, unless you configure
  SMTP.
- **Auth throttling** is per-process unless a shared Django cache backend is
  configured.
- **Background worker is pull-based** (`process_tasks`); there is no WebSocket
  push — the UI refreshes via TanStack Query polling/refetch.
- **Attachments on local disk** (`FileSystemStorage`) are suitable only for
  local dev/single host; production must set `USE_S3_STORAGE=True` and a private
  bucket because Render's local filesystem is ephemeral. Downloads always go
  through the authenticated Django endpoint rather than direct bucket URLs.
- **E2E browser tests** were performed manually rather than with a
  Playwright/Cypress suite; automated coverage is split between the Django
  backend suite and the Vitest frontend suite.
- The frontend bundle is a single chunk (~1.1 MB / 330 kB gzip) — route-level
  `lazy()` code-splitting would reduce first-load size.
- No git repository has been initialized; nothing has been committed or pushed.
