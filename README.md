# BusinessHub

**BusinessHub** is a complete company operations, member portal, and public website platform. Instead of using separate disconnected tools for your public website, member accounts, staff directory, and reporting, BusinessHub brings them together in one secure, easy-to-use web application.

---

## What BusinessHub Is

BusinessHub is built on **Django** (a popular Python web framework) and **Wagtail** (a user-friendly content editor for website pages). Everything loads directly from the server—there is no separate frontend app to run—making pages fast, reliable, and accessible on desktop and mobile screens.

### Who It Is Built For

BusinessHub gives each type of user their own tailored space:

- **Public Visitors:** Read about the organization, browse services and FAQs, send an inquiry through the contact form, or sign up for a new membership.
- **Members:** Sign in to a private Member Portal to check their membership status, view their personal record and account history, and request profile, address, or contact updates.
- **Staff Team:** Sign in to an internal Staff Workspace to view live company numbers and charts, search staff and member directories, review and approve member change requests, and explore office and service-area maps.
- **Site Admins (Superusers):** Have full Staff Workspace access plus access to the Django Admin (`/admin/`) and Wagtail CMS editor (`/cms/`) to edit public website pages, navigation menus, and site settings.

---

## How to Start & Try the Demo

You can run the entire platform locally using **Docker** (a tool that starts the database and website together in one step).

### 4-Step Quickstart

1. **Create your local settings file** from the example template ([`.env.example`](.env.example)):

   ```bash
   cp .env.example .env
   ```

2. **Build and start the app** (starts PostgreSQL, the web server, and automatic styling builds):

   ```bash
   docker compose up -d --build
   ```

3. **Set up the database and load sample data** (the container does not run these automatically on startup, so run both once after starting):

   ```bash
   docker compose exec web python manage.py migrate
   docker compose exec web python manage.py seed_data
   ```

4. **Check that everything is ready** (using the internal container/Docker health probe only) and open <http://localhost:8000/> in your browser:

   ```bash
   curl -sf http://localhost:8000/health/
   ```

   You should see `{"status": "ok", "database": "ok"}`.

To stop the app when you are finished:

```bash
docker compose down
```

### Demo Login Accounts (Local Evaluation Only)

> **Important:** These demo passwords are for local testing on your computer only. Never use them on a live or shared server.

After running `seed_data`, you can sign in at <http://localhost:8000/accounts/login/> using either a **username** or **email address** (case-insensitive):

| Role | Username | Email | Password | Where It Takes You |
| --- | --- | --- | --- | --- |
| **Site Admin (Superuser)** | `admin_demo` | `admin.demo@businesshub.local` | `DemoAdmin123!` | `/staff/dashboard/` |
| **Staff Member** | `staff_demo` | `staff.demo@businesshub.local` | `DemoStaff123!` | `/staff/dashboard/` |
| **Member** | `member_demo` | `member.demo@businesshub.local` | `DemoMember123!` | `/portal/` |

**What the sample data includes:** `8` departments (7 active, 1 inactive), `34` staff records, `108` members (across Active, Pending, Inactive, and Suspended statuses and Standard, Premium, and Enterprise tiers), `28` change requests (`10` approved, `8` rejected, `10` pending) with review history, `16` map locations (`6` offices and `10` privacy-safe member service areas), and `5` published Wagtail website pages with generated images and navigation menus.

---

## Guided Feature Tour (What You Can See & Do)

### 1. Public Website

Anyone can visit these pages without signing in:

- **`/` (Home):** Hero banner, feature highlights, organization snapshot, testimonial, and call-to-action sections managed in Wagtail.
- **`/about/` (About Us):** Organization mission and regional footprint stats.
- **`/services/` (Services):** Service catalog cards for onboarding, approvals, and analytics.
- **`/faq/` (FAQ):** Answers to common questions about member status, change requests, and address privacy.
- **`/contact/` (Contact Us):** Working inquiry form (writes notification emails to the local console log during development).
- **`/cms/` & `/documents/` (Website Editor):** Available to **admin/superuser** accounts (`admin_demo`). After signing in (which lands on `/staff/dashboard/`), open <http://localhost:8000/cms/> in your browser to edit pages, banners, navigation menus, and uploaded documents.

![Public Home Page](docs/screenshots/public-home.png)

![Public FAQ Page](docs/screenshots/public-faq.jpg)

#### Managing Dynamic Content in Wagtail CMS (`/cms/`)

Non-technical admins can manage all public pages, FAQ items, images, and menus directly from the Wagtail dashboard:

![Wagtail CMS Dashboard](docs/screenshots/wagtail-cms-home.jpg)

![Wagtail Pages Tree](docs/screenshots/wagtail-cms-pages.jpg)

![Wagtail FAQ Editor](docs/screenshots/wagtail-cms-faq-editor.jpg)

### 2. Member Portal (Private to Each Member)

Members can register themselves or sign in to view **only their own** account data:

- **`/portal/register/` (Self-Registration):** New visitors can create an account, which starts in `Pending` status. (`Pending`, `Inactive`, and `Suspended` members can still sign in to view their status.)
- **`/portal/` (Member Dashboard):** Shows a personal welcome summary, current membership status, recent activity, and recent change requests.
- **`/portal/records/` (My Records):** Shows full personal, contact, address, and membership details plus a paginated account history (`/portal/activity/<id>/`).
- **`/portal/requests/` (My Change Requests):** Members can submit requests (`/portal/requests/new/`) to update their **profile**, **address**, or **contact info** (one pending request per category at a time) and check staff feedback on `/portal/requests/<id>/`.

![Member Portal Dashboard](docs/screenshots/member-dashboard.png)

### 3. Staff Workspace (Internal Staff & Admins)

Staff and Admin accounts share the internal workspace:

- **`/staff/dashboard/` (Operations Overview):** Shows **6 live summary cards** (Total Staff Members, Active & Inactive Members, Pending Approvals, New Registrations this month, Monthly Activity, and Request Status Summary), a recent activity feed, and **4 database-driven charts** powered by Chart.js (Staff by Department, Monthly Member Registrations over 6 months, Requests by Status, and Approval Activity over time).
- **`/staff/` & `/staff/departments/` (Staff & Department Directories):** Live search (by name, email, or employee ID), filters, column sorting, pagination, create/edit forms, and instant activate/deactivate toggles with confirmation dialogs. Departments are deactivate-only so historical staff records are never broken.
- **`/staff/members/` (Member Directory):** Staff-side list, search, create, edit, and status management for all member records.
- **`/staff/requests/` (Approval Queue):** Filterable queue where staff review before-and-after field changes. Approving a request updates the member record and syncs name/email changes to the linked login account in one safe database step (blocking approval if the email belongs to another user). Rejecting a request requires a written reason.
- **`/staff/locations/` (Locations Map):** Interactive OpenStreetMap view (via Leaflet.js) displaying **6** office sites and **10** anonymized member service areas, with type/status filters, search, map marker popups, and a detail panel (`/staff/locations/<id>/`).

![Staff Operations Dashboard](docs/screenshots/staff-dashboard.jpg)

![Locations Map](docs/screenshots/staff-locations-map.png)

### 4. Account & Operations Links

- **`/accounts/login/`**, **`/accounts/logout/`** (POST-only), **`/accounts/profile/`**, **`/accounts/password-change/`**, **`/accounts/password-reset/`**
- **`/admin/`:** Django Admin interface (superuser / staff admin access).

---

## How the Project Is Organized

BusinessHub is split into **8 focused Django apps** under `apps/`, **3 visual layouts** under `templates/layouts/` (`public.html`, `member.html`, `staff.html`), and shared UI components under `templates/components/`:

| Folder | Plain-English Role |
| --- | --- |
| `apps/core` | Shared building blocks, page/table helpers, internal container/Docker `/health/` probe, and the `seed_data` command |
| `apps/accounts` | Login (username or email), password changes/resets, user roles (`admin`, `staff`, `member`), and access checks |
| `apps/staff` | Departments and internal staff directory with live HTMX (instant partial-page) updates |
| `apps/members` | Member records, self-registration, account activity log, and the private Member Portal |
| `apps/requests` | Member change-request forms and the staff approve/reject audit workflow |
| `apps/dashboard` | Staff summary numbers, activity feed, and real-time database chart endpoints |
| `apps/locations` | Staff-only interactive map and privacy rules for office and service-area locations |
| `apps/website` | Wagtail public website pages, reusable page blocks, navigation menus, and site branding |

For deeper technical architecture and design decisions, see [`.ai/specs/businesshub-platform.md`](.ai/specs/businesshub-platform.md).

---

## Privacy, Security & Accessibility

BusinessHub is built so everyday users are protected and everyone—including keyboard and screen-reader users—can navigate comfortably:

- **Strict Member Privacy:** Every Member Portal page checks who is signed in on the server (`apps/members/portal_views.py`, `apps/requests/portal_views.py`), so one member can never view or change another member's records or requests.
- **No Private Addresses on Maps:** The Locations Map (`apps/locations/models.py`) rejects any street address, phone, or email on `member_location` rows, keeping member service areas strictly city/region-level and staff-only.
- **Role Protection Everywhere:** Staff pages require `staff` or `admin` roles (`StaffRequiredMixin`), Member Portal pages require `member` (`MemberRequiredMixin`), and Wagtail CMS editing requires admin/superuser permissions.
- **Safe Web Defaults:** Uses `HttpOnly` and `SameSite=Lax` session cookies, automatic CSRF (anti-forgery) protection on forms and HTMX actions, POST-only sign-out, and `strict-origin-when-cross-origin` referrer policy when loading OpenStreetMap tiles (`config/settings/base.py`, `static/js/locations_map.js`).
- **Accessible Design (WCAG 2.1 AA):** Includes a "Skip to main content" link (`templates/base.html`), clear page landmarks, visible keyboard focus outlines (`:focus-visible`), reduced-motion support (`prefers-reduced-motion` in `static/css/input.css`), accessible form labels and error alerts (`templates/components/form_field.html`), keyboard-friendly modal focus return (`static/js/app.js`), and icons alongside text labels on every status badge (`templates/components/status_badge.html`) so status never relies on color alone.

---

## For Developers

### Running Tests & Linters Locally Without Docker (`uv`)

`pyproject.toml` manages dependencies with `uv`. Because `Dockerfile` installs packages with `--no-dev`, `pytest` and `ruff` run in your local `uv` environment rather than inside the `web` container.

1. Install all runtime and developer dependencies:

   ```bash
   uv sync --group dev
   ```

2. Run tests and code checks (when `POSTGRES_HOST` is unset, `config/settings/test.py` uses an in-memory SQLite database automatically):

   ```bash
   uv run pytest
   uv run ruff check .
   uv run ruff format --check .
   ```

3. Check Django configuration, migrations, and Docker Compose validity:

   ```bash
   uv run python manage.py check --settings=config.settings.test
   uv run python manage.py makemigrations --check --dry-run --settings=config.settings.test
   docker compose config --quiet
   ```

4. **Optional — run `manage.py runserver` on your host against PostgreSQL:** Start only the database container, then pass `POSTGRES_HOST=localhost` (`tailwindcss` `v3.4.17` is bundled inside the Docker image, so run the Docker `web` or `tailwind` service whenever you need to recompile `static/css/output.css`):

   ```bash
   docker compose up -d db
   POSTGRES_HOST=localhost POSTGRES_DB=businesshub POSTGRES_USER=businesshub POSTGRES_PASSWORD=businesshub_local_pw uv run python manage.py migrate
   POSTGRES_HOST=localhost POSTGRES_DB=businesshub POSTGRES_USER=businesshub POSTGRES_PASSWORD=businesshub_local_pw uv run python manage.py seed_data
   POSTGRES_HOST=localhost POSTGRES_DB=businesshub POSTGRES_USER=businesshub POSTGRES_PASSWORD=businesshub_local_pw uv run python manage.py runserver
   ```

### Environment Variables

All defaults in [`.env.example`](.env.example) and `config/settings/base.py`:

| Variable | Local / Compose Default | Purpose |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` | Active Django settings module (`local` or `test`) |
| `DJANGO_SECRET_KEY` | `local-dev-secret-key-change-me` (Compose) | Cryptographic signing key (replace outside local dev) |
| `DJANGO_DEBUG` | `True` in `local.py` | Enables debug output and local static/media serving |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` in `local.py` | Comma-separated allowed hostnames |
| `DJANGO_LOG_LEVEL` | `INFO` | Console logging level |
| `POSTGRES_DB` | `businesshub` | PostgreSQL database name |
| `POSTGRES_USER` | `businesshub` | PostgreSQL username |
| `POSTGRES_PASSWORD` | `businesshub_local_pw` | PostgreSQL password (local development only) |
| `POSTGRES_HOST` | `db` | Database host (`db` in Compose, `localhost` on host) |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |

`config/settings/base.py` also accepts optional `WAGTAIL_SITE_NAME`, `WAGTAILADMIN_BASE_URL`, `DJANGO_SESSION_COOKIE_SECURE`, and `DJANGO_CSRF_COOKIE_SECURE`.

### How `seed_data` Behaves When Run More Than Once

`apps/core/management/commands/seed_data.py` runs inside a single database transaction and is safe to re-run:

- **Demo user accounts (`admin_demo`, `staff_demo`, `member_demo`):** If they already exist, `seed_data` leaves them untouched so any password or profile edits you made for testing are preserved.
- **Sample business data:** Non-demo seeded departments, staff, members, locations, Wagtail pages/menus, and seeded change-request definitions are restored cleanly to their baseline values (`update_or_create` and page revision publishing) without creating duplicates.
