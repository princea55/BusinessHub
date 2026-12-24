# BH-1 | BusinessHub – Django Business Management & Member Portal

## Why

Build a complete, production-style showcase application demonstrating business management systems, internal staff interfaces, secure member portals, interactive geospatial and analytics views, and a Wagtail-managed public website using Django's server-rendered architecture.

## What

A modular Django monolith (`businesshub`) running on Python 3.12+, Django, Wagtail CMS, PostgreSQL, Tailwind CSS, HTMX, minimal Alpine.js, Leaflet.js, and Chart.js inside Docker Compose, split into 8 focused Django apps (`core`, `accounts`, `staff`, `members`, `requests`, `dashboard`, `locations`, `website`) with three distinct responsive, WCAG 2.1 AA compliant layouts (Staff App, Member Portal, Public Website), realistic seeded data, and automated tests.

## Context

### Relevant files
- `pyproject.toml` (new): Python dependencies and tool configuration (Django, Wagtail, psycopg, pytest/django test settings, ruff).
- `Dockerfile` & `docker-compose.yml` (new): Containerized Django web app, PostgreSQL service, and Tailwind CSS asset compilation.
- `.env.example` (new): Environment variable template without real secrets.
- `config/` (new): Django project settings (`base.py`, `local.py`, `test.py`), `urls.py`, `wsgi.py`, `asgi.py`.
- `apps/core/` (new): Shared abstract models, mixins, permission helpers, custom template tags, shared UI partials.
- `apps/accounts/` (new): `UserProfile` extending Django's built-in `User`, roles (`admin`, `staff`, `member`), authentication (username or email), password reset, RBAC helpers.
- `apps/staff/` (new): Departments, staff records, HTMX CRUD, search/filter/sort/pagination, status toggles.
- `apps/members/` (new): Member profiles, membership records, account history, secure Member Portal with strict ownership checks.
- `apps/requests/` (new): Member change requests (profile, address, contact) and staff approval/rejection workflow with audit trail.
- `apps/dashboard/` (new): Staff dashboard KPIs, activity feed, and DB-aggregated Chart.js endpoints.
- `apps/locations/` (new): Office and sample member locations with staff-only Leaflet.js OpenStreetMap interface.
- `apps/website/` (new): Wagtail CMS pages (Home, About Us, Services, Contact Us + form, FAQ), navigation, images/banners, SEO metadata.
- `templates/` (new): Base layouts (`layouts/staff.html`, `layouts/member.html`, `layouts/public.html`) and reusable component partials.
- `static/` (new): Tailwind CSS source/output, minimal Alpine/HTMX helpers, chart/map initialization scripts.

### Patterns to follow
- Server-rendered Django Templates with class-based views where suitable and clean service/selector separation for business logic.
- HTMX for partial updates, live search, filtering, sorting, pagination, and inline status changes (`HX-Request` detection returning partial templates + `HX-Trigger` toast notifications).
- Alpine.js used strictly for small client-side UI states (accessible dropdowns, mobile sidebar drawer, confirmation modals) where server round-trips do not fit.
- Backend object-level ownership checks on every member view and action (`request.user` scoped querysets and explicit permission/ownership checks).
- WCAG 2.1 AA accessibility: semantic landmarks, heading hierarchy, explicit `<label>` elements, keyboard navigation, visible focus rings, ARIA attributes, screen-reader error announcements, accessible tables, `prefers-reduced-motion`, status icons/text alongside color badges.
- Configuration read exclusively in `config/settings/`; no secrets or PII in logs or code defaults.

### Key decisions already made
- No React, Next.js, Vue, Angular, or separate frontend application.
- PostgreSQL is the primary database (with Docker Compose for local development).
- OpenStreetMap tiles with Leaflet.js for maps; Chart.js with real Django DB aggregations for dashboard charts.
- Three distinct layouts sharing one consistent enterprise visual design system.
- Local demo credentials only (Admin, Staff, Member), documented in `README.md`.
- Tailwind CSS compiled via standalone Tailwind CSS CLI inside Docker (zero Node.js dependency).
- Python dependencies managed via `pyproject.toml` with `uv` + `uv.lock`.
- HTMX and Alpine.js vendored locally in `static/js/vendor/`.
- Authentication uses Django's built-in `django.contrib.auth.models.User` extended with a `UserProfile` role model (`admin`, `staff`, `member`), login via username or case-insensitive email, and strict mixin separation (`AdminRequiredMixin` = admin, `StaffRequiredMixin` = admin + staff, `MemberRequiredMixin` = member).
- Staff Management allows both `admin` and `staff` roles (`StaffRequiredMixin`) to create, edit, and activate/deactivate `StaffMember` and `Department` records (deactivate-only with `PROTECT` FK), with optional linking to unlinked internal `User` accounts (`admin`/`staff`) and `is_active` sync inside `transaction.atomic()`.
- Member onboarding supports both staff/admin member creation (`/staff/members/create/`) and public member self-registration (creating a `User` + `Pending` `Member` record); `Pending`, `Inactive`, and `Suspended` members keep `User.is_active = True` so they can sign in to `/portal/` (`members:dashboard`) and see their status.
- Change requests allow all linked members regardless of status to submit one `Pending` request per request type at a time; approving a request atomically updates `Member` fields and syncs `first_name`, `last_name`, and `email` to the linked `User` (blocking approval on `User.email` collision).
- Staff Dashboard (`/staff/dashboard/`, `dashboard:index`) serves as the post-login landing page for both `staff` and `admin` roles; "New registrations" and "Monthly activity" KPIs count the current calendar month, and time-series charts cover the last 6 months using vendored Chart.js (`static/js/vendor/chart.umd.min.js`).
- Locations Map (`/staff/locations/`, `locations:index`) uses standalone anonymized `Location` rows (`office` and area-only `member_location` with no `Member` FK or street address), managed via Map Explorer + Django Admin and vendored Leaflet assets in `static/vendor/leaflet/`.
- Public Website (`apps/website`) mounts Wagtail Admin at `/cms/`, documents at `/documents/`, and `wagtail_urls` last at `""`; uses `NavigationMenu` / `WebsiteSettings` for header/footer navigation (keeping `Status` in footer/fallback), `AbstractEmailForm` landing template for Contact Us submissions, and a styled `wagtailcore/page.html` fallback extending `layouts/public.html`.
- `seed_data` creates local demo accounts (`admin_demo`, `staff_demo`, `member_demo`) non-destructively (`get_or_create` on re-run) while restoring non-demo seeded records (departments, staff, members, locations, Wagtail pages/menus, and seeded change request definitions) to seed defaults idempotently on re-run.

## Constraints

### Must
- Use Python 3.12+, Django (latest stable compatible), Wagtail CMS, Tailwind CSS, HTMX, minimal Alpine.js, Leaflet.js, Chart.js, PostgreSQL, Docker & Docker Compose.
- Enforce backend ownership and role-based access control on every endpoint (members only see/edit their own records and requests; staff-only map access; private member addresses never exposed publicly or to other members).
- Implement full end-to-end flows with no placeholder pages, fake buttons, or TODO-only views.
- Provide `30+` staff, `100+` members, multiple departments, varied statuses, `20+` change requests (approved, rejected, pending), multiple office locations, and historical dashboard activity via a Django management command.
- Include meaningful automated tests covering auth, RBAC, member ownership isolation, staff CRUD, search/filtering, approval workflows, form validation, HTMX responses, and Wagtail page rendering.

### Must Not
- Must Not use React, Next.js, Vue, Angular, or any decoupled SPA frontend.
- Must Not hardcode Chart.js datasets in JavaScript or hardcode public Wagtail page content in templates.
- Must Not expose private member addresses publicly or to other members.
- Must Not commit real credentials, secrets, or real personal data.
- Must Not rely on color alone to communicate status.

### Out of Scope
- Separate SPA frontend or REST/GraphQL API intended for an external client app.
- Third-party OAuth/SSO providers or external email delivery providers beyond Django's configurable email backend (console backend in local dev).

## Open Questions

None.

## Tasks

### T1 | BH-1.1 | Project Foundation, Docker Setup & Shared Design System

Status: Done
Type: code
Depends on: none

Do: Initialize the Django project (`config/`), modular `apps/` layout (`core` app first with abstract base models, shared mixins, custom template tags, and healthcheck), `pyproject.toml`, `Dockerfile`, `docker-compose.yml` (Django + PostgreSQL), `.env.example`, `.gitignore`, Tailwind CSS build pipeline, HTMX & minimal Alpine.js integration, and the 3 accessible responsive base layouts (`staff`, `member`, `public`) plus reusable UI component partials (cards, form fields with labels/inline errors, buttons, status badges with icons, empty states, loading indicators, toast container, accessible confirmation modal).

Files:
- `pyproject.toml` (new)
- `Dockerfile` (new)
- `docker-compose.yml` (new)
- `.env.example` (new)
- `.gitignore` (new)
- `manage.py` (new)
- `config/__init__.py` (new)
- `config/settings/base.py`, `config/settings/local.py`, `config/settings/test.py` (new)
- `config/urls.py`, `config/wsgi.py`, `config/asgi.py` (new)
- `apps/core/` (new)
- `templates/base.html`, `templates/layouts/staff.html`, `templates/layouts/member.html`, `templates/layouts/public.html` (new)
- `templates/components/` (new)
- `static/css/`, `static/js/` (new)

Verify:
- `docker compose config` validates cleanly.
- `python manage.py check` passes.
- Base layout smoke test renders without errors.

### T2 | BH-1.2 | Accounts, Authentication, Roles & Permissions

Status: Done
Type: code
Depends on: T1

Do: Implement `apps/accounts` with `UserProfile` extending Django's built-in `User` (`admin`, `staff`, `member` roles), secure login, logout, password reset views & accessible templates, role-based decorators/mixins (`AdminRequiredMixin`, `StaffRequiredMixin`, `MemberRequiredMixin`), session security settings, and role-aware post-login redirects.

Files:
- `apps/accounts/` (new)
- `templates/accounts/` (new)
- `config/settings/base.py` (change: login/logout URLs, session security)
- `config/urls.py` (change: accounts URLs)

Verify:
- Auth & RBAC unit/integration tests pass (`pytest` / `manage.py test apps.accounts`).

### T3 | BH-1.3 | Staff Management & Departments

Status: Done
Type: code
Depends on: T1, T2

Do: Implement `apps/staff` with `Department` and `StaffMember` models, staff listing with HTMX live search (name, email, employee ID), multi-criteria filters (department, status, role), column sorting, pagination, staff detail page, create/edit forms with validation and accessible inline errors, and HTMX activate/deactivate toggle with confirmation modal and toast feedback.

Files:
- `apps/staff/` (new)
- `templates/staff/` (new)
- `config/urls.py` (change: staff URLs)

Verify:
- Staff CRUD, HTMX search/filter/sort/pagination, and permission tests pass.

### T4 | BH-1.4 | Member Records & Secure Member Portal

Status: Done
Type: code
Depends on: T1, T2

Do: Implement `apps/members` with `Member` (personal, contact, address, membership details) and `MemberActivity` (account history) models, Staff-side member directory/detail/create/edit view, public member self-registration creating a `Pending` member, and the dedicated Member Portal: Member Dashboard (welcome, personal info, account status, recent activity) and My Records views. Enforce strict backend ownership checks on every member portal endpoint so a member can never view or modify another member's data.

Files:
- `apps/members/` (new)
- `templates/members/` (new)
- `config/urls.py` (change: member portal & staff member URLs)

Verify:
- Member portal and cross-member ownership isolation security tests pass.

### T5 | BH-1.5 | Member Change Requests & Staff Approval Workflows

Status: Done
Type: code
Depends on: T2, T3, T4

Do: Implement `apps/requests` with `ChangeRequest` (profile update, address change, contact info change, proposed payload, reason, status) and `ApprovalAction` (approver, timestamp, decision, comment/rejection reason) models. Build Member Portal request submission, request list, and detail view (showing status and staff comments, ownership-enforced), plus Staff Approval Management queue with HTMX filtering, detail view, approve/reject actions (requiring rejection reason), atomic update of approved member fields, and approval history.

Files:
- `apps/requests/` (new)
- `templates/requests/` (new)
- `templates/members/` (change: dashboard recent requests link/widget)
- `config/urls.py` (change: requests URLs)

Verify:
- Request creation, ownership isolation, staff approve/reject workflow, and HTMX tests pass.

### T6 | BH-1.6 | Dashboard Analytics & Chart.js Visualizations

Status: Done
Type: code
Depends on: T2, T3, T4, T5

Do: Implement `apps/dashboard` for the internal Staff Dashboard: KPI cards (total staff, active/inactive members, pending approvals, new registrations, monthly activity, request status summary), recent activities feed, and real database-aggregated JSON endpoints consumed by 4 responsive Chart.js visualizations (staff distribution by department, monthly member registrations, requests by status, approval activity over time).

Files:
- `apps/dashboard/` (new)
- `templates/dashboard/` (new)
- `static/js/dashboard_charts.js` (new)
- `config/urls.py` (change: dashboard URLs)

Verify:
- Dashboard KPI aggregation, chart JSON endpoint accuracy, and staff-only permission tests pass.

### T7 | BH-1.7 | Interactive Locations & Leaflet.js Map

Status: Done
Type: code
Depends on: T2, T3, T4

Do: Implement `apps/locations` with `Location` model (office locations and anonymized/sample member service locations) and staff-only Leaflet.js interactive map using OpenStreetMap tiles. Include search, filter by location type, marker popups, responsive detail panel, and strict backend RBAC ensuring public users and members cannot access private member location data.

Files:
- `apps/locations/` (new)
- `templates/locations/` (new)
- `static/js/locations_map.js` (new)
- `config/urls.py` (change: locations URLs)

Verify:
- Map view, JSON marker filtering, and RBAC privacy restriction tests pass.

### T8 | BH-1.8 | Wagtail Public Website

Status: Done
Type: code
Depends on: T1, T2

Do: Configure Wagtail CMS and implement `apps/website` page models (`HomePage`, `AboutPage`, `ServicesPage`, `ContactPage` using Wagtail FormBuilder/custom form handling, `FAQPage`), reusable StreamField blocks, navigation snippet/settings, banner/image management, SEO metadata fields, and responsive accessible public templates.

Files:
- `apps/website/` (new)
- `templates/website/` (new)
- `config/settings/base.py` (change: Wagtail installed apps, middleware, `WAGTAIL_SITE_NAME`)
- `config/urls.py` (change: Wagtail admin, documents, and page serving URLs)

Verify:
- Wagtail page rendering, SEO tags, navigation, and Contact Us form submission tests pass.

### T9 | BH-1.9 | Seed Data Management Command & Demo Accounts

Status: Done
Type: code
Depends on: T2, T3, T4, T5, T6, T7, T8

Do: Create an idempotent Django management command (`seed_data`) generating realistic sample data: 30+ staff across multiple departments, 100+ members with varied account statuses, 20+ change requests (approved, rejected, pending with history), multiple office locations and sample member locations, historical dashboard activity timestamps, Wagtail initial public pages/navigation, and demo Admin, Staff, and Member accounts (local demo only).

Files:
- `apps/core/management/commands/seed_data.py` (new)
- `apps/core/tests/test_seed_data.py` (new)

Verify:
- Running `python manage.py seed_data` twice succeeds idempotently and meets all minimum record counts.

### T10 | BH-1.10 | Documentation, Accessibility & End-to-End Verification

Status: Done
Type: docs
Depends on: T9

Do: Write `README.md` covering architecture, Docker Compose quickstart, environment setup, seed command, demo credentials, testing commands, and feature walkthrough. Verify full test suite, migrations check, static/template checks, and Docker Compose startup.

Files:
- `README.md` (new)

Verify:
- Full test suite passes (`pytest` / `python manage.py test`).
- `python manage.py makemigrations --check --dry-run` passes with no pending migrations.
- `docker compose up --build` starts cleanly and serves Staff, Member, and Wagtail Public pages.

## Done

- All 8 Django apps implemented end-to-end with migrations and tests passing.
- Staff management, HTMX live interactions, approval workflows, Chart.js analytics, Leaflet.js map, Member Portal ownership isolation, and Wagtail CMS public pages verified.
- WCAG 2.1 AA semantics, keyboard navigation, focus states, reduced motion, and responsive layouts verified across Staff, Member, and Public layouts.
- Docker Compose, `seed_data` command, and `README.md` ready for local demonstration.
