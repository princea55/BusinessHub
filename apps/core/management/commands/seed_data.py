"""Idempotent management command to seed BusinessHub demo and sample data."""

from datetime import date, datetime, time
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image as PILImage
from PIL import ImageDraw
from wagtail.images import get_image_model
from wagtail.models import Page, Site

from apps.accounts.models import UserProfile
from apps.locations.models import Location
from apps.members.models import Member, MemberActivity
from apps.requests.models import ApprovalAction, ChangeRequest
from apps.requests.specs import REQUEST_TYPE_FIELDS, serialize_member_field
from apps.staff.models import Department, StaffMember
from apps.website.models import (
    AboutPage,
    ContactFormField,
    ContactPage,
    FAQPage,
    HomePage,
    NavigationMenu,
    NavigationMenuItem,
    ServicesPage,
    WebsiteSettings,
)

User = get_user_model()
WagtailImage = get_image_model()

DEMO_ACCOUNTS: tuple[dict[str, object], ...] = (
    {
        "username": "admin_demo",
        "email": "admin.demo@businesshub.local",
        "password": "DemoAdmin123!",
        "first_name": "Elena",
        "last_name": "Vance",
        "role": UserProfile.Role.ADMIN,
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "username": "staff_demo",
        "email": "staff.demo@businesshub.local",
        "password": "DemoStaff123!",
        "first_name": "Marcus",
        "last_name": "Chen",
        "role": UserProfile.Role.STAFF,
        "is_staff": True,
        "is_superuser": False,
    },
    {
        "username": "member_demo",
        "email": "member.demo@businesshub.local",
        "password": "DemoMember123!",
        "first_name": "Alex",
        "last_name": "Rivera",
        "role": UserProfile.Role.MEMBER,
        "is_staff": False,
        "is_superuser": False,
    },
)

DEPARTMENT_SPECS: tuple[dict[str, object], ...] = (
    {
        "code": "OPS",
        "name": "Operations",
        "description": "Core business workflows, regional offices, and operational planning.",
        "is_active": True,
    },
    {
        "code": "MEM",
        "name": "Member Services",
        "description": "Member onboarding, portal support, and account lifecycle reviews.",
        "is_active": True,
    },
    {
        "code": "FIN",
        "name": "Finance & Billing",
        "description": "Membership tiers, invoicing operations, and renewal reconciliation.",
        "is_active": True,
    },
    {
        "code": "ENG",
        "name": "Platform Engineering",
        "description": "Internal systems reliability, automation, and security governance.",
        "is_active": True,
    },
    {
        "code": "COMP",
        "name": "Compliance & Risk",
        "description": "Audit readiness, change-request verification, and policy controls.",
        "is_active": True,
    },
    {
        "code": "SUP",
        "name": "Customer Support",
        "description": "Multi-channel member inquiries, escalation handling, and SLA tracking.",
        "is_active": True,
    },
    {
        "code": "GRW",
        "name": "Partnerships & Growth",
        "description": "Enterprise member accounts, regional outreach, and program expansion.",
        "is_active": True,
    },
    {
        "code": "LEG",
        "name": "Legacy Programs",
        "description": "Archived regional transition unit retained for historical reporting.",
        "is_active": False,
    },
)

STAFF_FIRST_NAMES: tuple[str, ...] = (
    "Elena",
    "Marcus",
    "Priya",
    "David",
    "Hannah",
    "Samuel",
    "Claire",
    "Nolan",
    "Sofia",
    "Lucas",
    "Rachel",
    "Ethan",
    "Maya",
    "Trevor",
    "Naomi",
    "Caleb",
    "Grace",
    "Julian",
)

STAFF_LAST_NAMES: tuple[str, ...] = (
    "Vance",
    "Chen",
    "Patel",
    "Miller",
    "Brooks",
    "Kim",
    "Bennett",
    "Foster",
    "Alvarez",
    "Reed",
    "Hayes",
    "Cooper",
    "Sanders",
    "Morales",
    "Hughes",
    "Price",
    "Jenkins",
)

JOB_TITLES: tuple[str, ...] = (
    "Operations Manager",
    "Member Services Specialist",
    "Compliance Analyst",
    "Systems Administrator",
    "Billing Coordinator",
    "Regional Operations Lead",
    "Support Team Lead",
    "Enterprise Account Specialist",
    "Data & Reporting Analyst",
    "Workflow Reviewer",
)

OFFICE_LABELS: tuple[str, ...] = (
    "Austin HQ - Floor 4",
    "New York Hub - Suite 1200",
    "Chicago Office - Floor 7",
    "Seattle Center - Floor 5",
    "Denver Branch - Suite 300",
)

MEMBER_FIRST_NAMES: tuple[str, ...] = (
    "Alex",
    "Jordan",
    "Taylor",
    "Morgan",
    "Casey",
    "Riley",
    "Avery",
    "Quinn",
    "Jamie",
    "Cameron",
    "Dakota",
    "Parker",
    "Skyler",
    "Reese",
    "Rowan",
    "Peyton",
    "Emerson",
    "Hayden",
    "Logan",
    "Kendall",
    "Sydney",
    "Blake",
    "Sawyer",
    "Finley",
)

MEMBER_LAST_NAMES: tuple[str, ...] = (
    "Rivera",
    "Thompson",
    "Garcia",
    "Martinez",
    "Robinson",
    "Clark",
    "Rodriguez",
    "Lewis",
    "Walker",
    "Hall",
    "Allen",
    "Young",
    "King",
    "Wright",
    "Scott",
    "Torres",
    "Nguyen",
    "Hill",
    "Flores",
    "Green",
    "Adams",
    "Nelson",
    "Baker",
)

CITY_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("Austin", "TX", "78701", "United States"),
    ("New York", "NY", "10004", "United States"),
    ("Chicago", "IL", "60601", "United States"),
    ("Seattle", "WA", "98101", "United States"),
    ("Denver", "CO", "80202", "United States"),
    ("Boston", "MA", "02110", "United States"),
    ("Atlanta", "GA", "30303", "United States"),
    ("Portland", "OR", "97204", "United States"),
    ("Minneapolis", "MN", "55401", "United States"),
    ("Toronto", "ON", "M5V 2T6", "Canada"),
)

LOCATION_SPECS: tuple[dict[str, object], ...] = (
    {
        "code": "OFF-AUS-01",
        "name": "Austin Headquarters",
        "location_type": Location.LocationType.OFFICE,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("30.267153"),
        "longitude": Decimal("-97.743057"),
        "street_address": "500 Congress Ave, Suite 400",
        "city": "Austin",
        "region": "TX",
        "postal_code": "78701",
        "country": "United States",
        "contact_phone": "+1 (512) 555-0100",
        "contact_email": "austin@businesshub.local",
        "operating_hours": "Mon-Fri 08:30-17:30 CST",
        "notes": "Primary corporate headquarters and member operations center.",
    },
    {
        "code": "OFF-NYC-02",
        "name": "New York Financial Hub",
        "location_type": Location.LocationType.OFFICE,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("40.706192"),
        "longitude": Decimal("-74.009160"),
        "street_address": "120 Broadway, Floor 12",
        "city": "New York",
        "region": "NY",
        "postal_code": "10271",
        "country": "United States",
        "contact_phone": "+1 (212) 555-0140",
        "contact_email": "nyc@businesshub.local",
        "operating_hours": "Mon-Fri 09:00-18:00 EST",
        "notes": "East Coast enterprise relations and compliance office.",
    },
    {
        "code": "OFF-CHI-03",
        "name": "Chicago Midwest Center",
        "location_type": Location.LocationType.OFFICE,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("41.883718"),
        "longitude": Decimal("-87.632382"),
        "street_address": "225 W Wacker Dr, Suite 700",
        "city": "Chicago",
        "region": "IL",
        "postal_code": "60606",
        "country": "United States",
        "contact_phone": "+1 (312) 555-0182",
        "contact_email": "chicago@businesshub.local",
        "operating_hours": "Mon-Fri 08:30-17:00 CST",
        "notes": "Central region member onboarding and billing desk.",
    },
    {
        "code": "OFF-SEA-04",
        "name": "Seattle Pacific Office",
        "location_type": Location.LocationType.OFFICE,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("47.606209"),
        "longitude": Decimal("-122.332069"),
        "street_address": "1420 5th Ave, Suite 550",
        "city": "Seattle",
        "region": "WA",
        "postal_code": "98101",
        "country": "United States",
        "contact_phone": "+1 (206) 555-0195",
        "contact_email": "seattle@businesshub.local",
        "operating_hours": "Mon-Fri 08:30-17:30 PST",
        "notes": "Platform engineering and Pacific Northwest support hub.",
    },
    {
        "code": "OFF-DEN-05",
        "name": "Denver Mountain Office",
        "location_type": Location.LocationType.OFFICE,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("39.749203"),
        "longitude": Decimal("-104.996521"),
        "street_address": "1700 Lincoln St, Suite 300",
        "city": "Denver",
        "region": "CO",
        "postal_code": "80203",
        "country": "United States",
        "contact_phone": "+1 (303) 555-0166",
        "contact_email": "denver@businesshub.local",
        "operating_hours": "Mon-Fri 08:30-17:00 MST",
        "notes": "Regional member support and field operations office.",
    },
    {
        "code": "OFF-TOR-06",
        "name": "Toronto Annex (Seasonal)",
        "location_type": Location.LocationType.OFFICE,
        "status": Location.Status.INACTIVE,
        "latitude": Decimal("43.648690"),
        "longitude": Decimal("-79.381470"),
        "street_address": "100 King St W, Suite 900",
        "city": "Toronto",
        "region": "ON",
        "postal_code": "M5X 1A9",
        "country": "Canada",
        "contact_phone": "+1 (416) 555-0115",
        "contact_email": "toronto@businesshub.local",
        "operating_hours": "By appointment",
        "notes": "Seasonal regional partner coordination office.",
    },
    {
        "code": "MEM-AREA-01",
        "name": "Austin North Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("30.391000"),
        "longitude": Decimal("-97.721000"),
        "city": "Austin",
        "region": "TX",
        "postal_code": "78758",
        "country": "United States",
        "notes": "Aggregated member cluster for North Austin.",
    },
    {
        "code": "MEM-AREA-02",
        "name": "Austin South Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("30.209000"),
        "longitude": Decimal("-97.798000"),
        "city": "Austin",
        "region": "TX",
        "postal_code": "78745",
        "country": "United States",
        "notes": "Aggregated member cluster for South Austin.",
    },
    {
        "code": "MEM-AREA-03",
        "name": "Brooklyn Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("40.678178"),
        "longitude": Decimal("-73.944158"),
        "city": "Brooklyn",
        "region": "NY",
        "postal_code": "11216",
        "country": "United States",
        "notes": "Anonymized NYC metro member coverage zone.",
    },
    {
        "code": "MEM-AREA-04",
        "name": "Jersey City Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("40.717754"),
        "longitude": Decimal("-74.043143"),
        "city": "Jersey City",
        "region": "NJ",
        "postal_code": "07302",
        "country": "United States",
        "notes": "Anonymized Hudson River corridor service area.",
    },
    {
        "code": "MEM-AREA-05",
        "name": "Evanston Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("42.045072"),
        "longitude": Decimal("-87.687697"),
        "city": "Evanston",
        "region": "IL",
        "postal_code": "60201",
        "country": "United States",
        "notes": "Anonymized North Shore member zone.",
    },
    {
        "code": "MEM-AREA-06",
        "name": "Bellevue Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("47.610150"),
        "longitude": Decimal("-122.201516"),
        "city": "Bellevue",
        "region": "WA",
        "postal_code": "98004",
        "country": "United States",
        "notes": "Anonymized Eastside member service area.",
    },
    {
        "code": "MEM-AREA-07",
        "name": "Boulder Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("40.014986"),
        "longitude": Decimal("-105.270546"),
        "city": "Boulder",
        "region": "CO",
        "postal_code": "80302",
        "country": "United States",
        "notes": "Anonymized Front Range member coverage area.",
    },
    {
        "code": "MEM-AREA-08",
        "name": "Boston Back Bay Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.ACTIVE,
        "latitude": Decimal("42.350265"),
        "longitude": Decimal("-71.080976"),
        "city": "Boston",
        "region": "MA",
        "postal_code": "02116",
        "country": "United States",
        "notes": "Anonymized New England member cluster.",
    },
    {
        "code": "MEM-AREA-09",
        "name": "Atlanta Midtown Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.INACTIVE,
        "latitude": Decimal("33.783823"),
        "longitude": Decimal("-84.383148"),
        "city": "Atlanta",
        "region": "GA",
        "postal_code": "30309",
        "country": "United States",
        "notes": "Archived Southeast regional service coverage area.",
    },
    {
        "code": "MEM-AREA-10",
        "name": "Portland Pearl Service Area",
        "location_type": Location.LocationType.MEMBER_LOCATION,
        "status": Location.Status.INACTIVE,
        "latitude": Decimal("45.526697"),
        "longitude": Decimal("-122.681900"),
        "city": "Portland",
        "region": "OR",
        "postal_code": "97209",
        "country": "United States",
        "notes": "Inactive Northwest pilot service zone.",
    },
)

IMAGE_SPECS: tuple[dict[str, object], ...] = (
    {
        "key": "hero",
        "title": "BusinessHub Hero Workspace",
        "filename": "businesshub-hero.png",
        "palette": ("#1e1b4b", "#4f46e5", "#c7d2fe"),
    },
    {
        "key": "about",
        "title": "About BusinessHub Team",
        "filename": "businesshub-about.png",
        "palette": ("#0f172a", "#0284c7", "#bae6fd"),
    },
    {
        "key": "services",
        "title": "Services Platform Overview",
        "filename": "businesshub-services.png",
        "palette": ("#064e3b", "#059669", "#a7f3d0"),
    },
    {
        "key": "analytics",
        "title": "Operations Analytics Banner",
        "filename": "businesshub-analytics.png",
        "palette": ("#312e81", "#6366f1", "#e0e7ff"),
    },
    {
        "key": "contact",
        "title": "Contact Support Hub",
        "filename": "businesshub-contact.png",
        "palette": ("#1e293b", "#475569", "#cbd5e1"),
    },
)

CONTACT_FORM_FIELDS: tuple[dict[str, object], ...] = (
    {
        "label": "Full Name",
        "field_type": "singleline",
        "required": True,
        "help_text": "Enter your full name.",
    },
    {
        "label": "Email Address",
        "field_type": "email",
        "required": True,
        "help_text": "We will send our reply to this email address.",
    },
    {
        "label": "Topic",
        "field_type": "radio",
        "choices": "General Inquiry,Membership,Enterprise Onboarding,Support",
        "required": True,
        "help_text": "Select the area closest to your question.",
    },
    {
        "label": "Message",
        "field_type": "multiline",
        "required": True,
        "help_text": "Share details about your request or question.",
    },
)


def _shift_month(month_start: date, offset: int) -> date:
    """Return the first day of the calendar month shifted by offset months."""
    total_months = (month_start.year * 12 + (month_start.month - 1)) + offset
    year, zero_based_month = divmod(total_months, 12)
    return date(year, zero_based_month + 1, 1)


def _date_in_month_offset(today: date, offset: int, day_hint: int) -> date:
    """Return a valid date in the target month offset, never exceeding today."""
    target_first = _shift_month(today.replace(day=1), offset)
    next_first = _shift_month(target_first, 1)
    days_in_month = (next_first - target_first).days
    max_day = today.day if offset == 0 else days_in_month
    return target_first.replace(day=min(max(day_hint, 1), max_day))


def _datetime_for_date(target_date: date, hour: int, now: datetime) -> datetime:
    """Convert target_date and hour to a local-aware datetime clamped to now."""
    naive = datetime.combine(target_date, time(hour % 24, 15))
    candidate = (
        timezone.make_aware(naive, timezone.get_current_timezone()) if settings.USE_TZ else naive
    )
    return min(candidate, now)


def _generate_pillow_png(
    *,
    filename: str,
    palette: tuple[str, str, str],
    width: int = 1200,
    height: int = 800,
) -> ContentFile:
    """Create a deterministic geometric PNG asset in memory using Pillow."""
    bg_color, primary_color, accent_color = palette
    image = PILImage.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, height // 2, width, height], fill=primary_color)
    draw.ellipse([width - 440, -120, width + 80, 400], fill=accent_color)
    draw.rounded_rectangle([80, 120, 620, 560], radius=28, fill="#ffffff")
    draw.rounded_rectangle([120, 170, 340, 210], radius=12, fill=primary_color)
    draw.rounded_rectangle([120, 240, 560, 280], radius=12, fill="#e2e8f0")
    draw.rounded_rectangle([120, 310, 480, 350], radius=12, fill="#e2e8f0")
    draw.rounded_rectangle([120, 410, 280, 490], radius=16, fill=accent_color)
    draw.rounded_rectangle([310, 410, 560, 490], radius=16, fill="#f1f5f9")

    with BytesIO() as buffer:
        image.save(buffer, format="PNG")
        return ContentFile(buffer.getvalue(), name=filename)


def _seed_demo_accounts() -> tuple[dict[str, User], int]:
    """Create local demo accounts if missing, leaving existing accounts untouched."""
    users: dict[str, User] = {}
    created_count = 0

    for spec in DEMO_ACCOUNTS:
        username = str(spec["username"])
        existing = User.objects.filter(username=username).first()
        if existing is not None:
            users[username] = existing
            continue

        user = User.objects.create_user(
            username=username,
            email=str(spec["email"]),
            password=str(spec["password"]),
            first_name=str(spec["first_name"]),
            last_name=str(spec["last_name"]),
            is_staff=bool(spec["is_staff"]),
            is_superuser=bool(spec["is_superuser"]),
            is_active=True,
        )
        UserProfile.objects.update_or_create(
            user=user,
            defaults={"role": str(spec["role"])},
        )
        users[username] = user
        created_count += 1

    return users, created_count


def _seed_departments() -> dict[str, Department]:
    """Create or restore the canonical set of organizational departments."""
    departments: dict[str, Department] = {}
    for spec in DEPARTMENT_SPECS:
        code = str(spec["code"])
        department, _ = Department.objects.update_or_create(
            code=code,
            defaults={
                "name": str(spec["name"]),
                "description": str(spec["description"]),
                "is_active": bool(spec["is_active"]),
            },
        )
        departments[code] = department
    return departments


def _seed_staff(
    *,
    departments: dict[str, Department],
    demo_users: dict[str, User],
    today: date,
) -> list[StaffMember]:
    """Create or restore 34 staff records across active and inactive departments."""
    dept_rotation = (
        departments["OPS"],
        departments["MEM"],
        departments["FIN"],
        departments["ENG"],
        departments["COMP"],
        departments["SUP"],
        departments["GRW"],
    )
    staff_records: list[StaffMember] = []

    for idx in range(34):
        emp_num = 1001 + idx
        employee_id = f"EMP-{emp_num}"

        if idx == 0:
            first_name = "Elena"
            last_name = "Vance"
            email = "admin.demo@businesshub.local"
            department = departments["OPS"]
            role = StaffMember.Role.ADMIN
            status = StaffMember.Status.ACTIVE
            job_title = "Platform Administrator"
            linked_user = demo_users["admin_demo"]
        elif idx == 1:
            first_name = "Marcus"
            last_name = "Chen"
            email = "staff.demo@businesshub.local"
            department = departments["MEM"]
            role = StaffMember.Role.STAFF
            status = StaffMember.Status.ACTIVE
            job_title = "Senior Member Operations Specialist"
            linked_user = demo_users["staff_demo"]
        else:
            first_name = STAFF_FIRST_NAMES[idx % len(STAFF_FIRST_NAMES)]
            last_name = STAFF_LAST_NAMES[(idx * 3) % len(STAFF_LAST_NAMES)]
            email = f"{first_name.lower()}.{last_name.lower()}.{emp_num}@businesshub.local"
            if idx >= 32:
                department = departments["LEG"]
            else:
                department = dept_rotation[idx % len(dept_rotation)]
            role = StaffMember.Role.ADMIN if idx in {7, 15, 23} else StaffMember.Role.STAFF
            status = (
                StaffMember.Status.INACTIVE
                if idx in {5, 11, 18, 25, 30, 33}
                else StaffMember.Status.ACTIVE
            )
            job_title = JOB_TITLES[idx % len(JOB_TITLES)]
            linked_user = None

        hire_offset = -((idx % 18) + 1)
        hire_date = _date_in_month_offset(today, hire_offset, ((idx * 3) % 26) + 1)
        staff_member, _ = StaffMember.objects.update_or_create(
            employee_id=employee_id,
            defaults={
                "user": linked_user,
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "phone": f"+1 (555) 2{idx:02d}-{(4100 + idx):04d}",
                "department": department,
                "role": role,
                "job_title": job_title,
                "status": status,
                "hire_date": hire_date,
                "office_location": OFFICE_LABELS[idx % len(OFFICE_LABELS)],
                "bio": f"{job_title} supporting {department.name} workflows.",
            },
        )
        staff_records.append(staff_member)

    return staff_records


def _ensure_member_activity(
    *,
    member: Member,
    event_type: str,
    summary: str,
    details: str,
    actor: User | None,
    occurred_at: datetime,
) -> MemberActivity:
    """Create or restore a deterministic MemberActivity entry without duplicates."""
    activity, _ = MemberActivity.objects.update_or_create(
        member=member,
        event_type=event_type,
        summary=summary,
        defaults={
            "details": details,
            "actor": actor,
            "occurred_at": occurred_at,
        },
    )
    return activity


def _seed_members(
    *,
    demo_users: dict[str, User],
    today: date,
    now: datetime,
) -> tuple[list[Member], int]:
    """Create or restore 108 members with 6-month + current-month registration spread."""
    members: list[Member] = []
    activity_count = 0
    month_offsets = (-5, -4, -3, -2, -1, 0)
    tiers = (
        Member.Tier.STANDARD,
        Member.Tier.STANDARD,
        Member.Tier.PREMIUM,
        Member.Tier.STANDARD,
        Member.Tier.PREMIUM,
        Member.Tier.ENTERPRISE,
    )
    contact_methods = (
        Member.ContactMethod.EMAIL,
        Member.ContactMethod.PHONE,
        Member.ContactMethod.MAIL,
    )
    admin_user = demo_users["admin_demo"]
    staff_user = demo_users["staff_demo"]

    for idx in range(108):
        mem_num = 1001 + idx
        member_id = f"MEM-{mem_num}"

        if idx == 0:
            first_name = "Alex"
            last_name = "Rivera"
            email = "member.demo@businesshub.local"
            status = Member.Status.ACTIVE
            tier = Member.Tier.PREMIUM
            month_offset = -4
            joined_date = _date_in_month_offset(today, month_offset, 12)
            linked_user = demo_users["member_demo"]
            city, region, postal_code, country = CITY_SPECS[0]
            street_1 = "742 Evergreen Terrace"
            phone = "+1 (555) 310-1001"
            preferred_contact = Member.ContactMethod.PHONE
        else:
            first_name = MEMBER_FIRST_NAMES[idx % len(MEMBER_FIRST_NAMES)]
            last_name = MEMBER_LAST_NAMES[(idx * 5) % len(MEMBER_LAST_NAMES)]
            email = f"{first_name.lower()}.{last_name.lower()}.{mem_num}@example.org"
            linked_user = None
            tier = tiers[idx % len(tiers)]
            month_offset = month_offsets[idx % len(month_offsets)]
            if idx >= 96:
                month_offset = 0
            joined_date = _date_in_month_offset(today, month_offset, ((idx * 2) % 25) + 1)

            if idx % 13 == 0:
                status = Member.Status.SUSPENDED
            elif idx % 8 == 0:
                status = Member.Status.INACTIVE
            elif idx % 7 == 0:
                status = Member.Status.PENDING
            else:
                status = Member.Status.ACTIVE

            city, region, postal_code, country = CITY_SPECS[idx % len(CITY_SPECS)]
            street_1 = f"{100 + idx} Market Plaza"
            phone = f"+1 (555) 3{idx % 90 + 10:02d}-{(2000 + idx):04d}"
            preferred_contact = contact_methods[idx % len(contact_methods)]

        dob = date(1975 + (idx % 25), (idx % 12) + 1, ((idx * 2) % 27) + 1)
        renewal_date = date(
            joined_date.year + 1,
            joined_date.month,
            min(joined_date.day, 28),
        )

        member, _ = Member.objects.update_or_create(
            member_id=member_id,
            defaults={
                "user": linked_user,
                "first_name": first_name,
                "last_name": last_name,
                "date_of_birth": dob,
                "email": email,
                "phone": phone,
                "preferred_contact_method": preferred_contact,
                "emergency_contact_name": f"Jordan {last_name}",
                "emergency_contact_phone": f"+1 (555) 8{idx % 90 + 10:02d}-{(7000 + idx):04d}",
                "address_line_1": street_1,
                "address_line_2": f"Suite {(idx % 9) + 1}B" if idx % 3 == 0 else "",
                "city": city,
                "state_province": region,
                "postal_code": postal_code,
                "country": country,
                "membership_tier": tier,
                "status": status,
                "joined_date": joined_date,
                "renewal_date": renewal_date,
                "internal_notes": f"Seeded {tier} tier record for portal and reporting demos.",
            },
        )
        members.append(member)

        created_dt = _datetime_for_date(joined_date, 9 + (idx % 6), now)
        _ensure_member_activity(
            member=member,
            event_type=MemberActivity.EventType.ACCOUNT_CREATED,
            summary=f"Member record created ({member.member_id})",
            details=f"Enrolled on {member.get_membership_tier_display()} tier.",
            actor=staff_user if idx % 2 == 0 else admin_user,
            occurred_at=created_dt,
        )
        activity_count += 1

        if idx % 4 == 0:
            recent_offset = 0 if idx % 8 == 0 else max(month_offset, -2)
            event_day = _date_in_month_offset(today, recent_offset, ((idx * 3) % 24) + 1)
            event_dt = _datetime_for_date(event_day, 14, now)
            if status == Member.Status.INACTIVE:
                ev_type = MemberActivity.EventType.STATUS_CHANGED
                ev_summary = f"Account marked inactive ({member.member_id})"
            elif status == Member.Status.SUSPENDED:
                ev_type = MemberActivity.EventType.STATUS_CHANGED
                ev_summary = f"Account placed under review ({member.member_id})"
            elif tier != Member.Tier.STANDARD:
                ev_type = MemberActivity.EventType.MEMBERSHIP_UPDATED
                ev_summary = (
                    f"Membership tier confirmed: {member.get_membership_tier_display()} "
                    f"({member.member_id})"
                )
            else:
                ev_type = MemberActivity.EventType.PROFILE_UPDATED
                ev_summary = f"Annual profile verification completed ({member.member_id})"
            _ensure_member_activity(
                member=member,
                event_type=ev_type,
                summary=ev_summary,
                details="Routine lifecycle update recorded for historical reporting.",
                actor=admin_user if idx % 3 == 0 else staff_user,
                occurred_at=event_dt,
            )
            activity_count += 1

    return members, activity_count


def _member_snapshot(member: Member, request_type: str) -> dict[str, str]:
    """Serialize the member fields belonging to the specified request type."""
    return {
        field: serialize_member_field(member, field) for field in REQUEST_TYPE_FIELDS[request_type]
    }


def _build_request_specs(
    members: list[Member],
    today: date,
    now: datetime,
) -> list[dict[str, object]]:
    """Build 28 deterministic change request specs spanning statuses, types, and 6 months."""
    specs: list[dict[str, object]] = [
        {
            "member": members[0],
            "request_type": ChangeRequest.RequestType.CONTACT_INFO,
            "status": ChangeRequest.Status.APPROVED,
            "reason": "Updated primary phone and preferred contact channel to Phone.",
            "previous": {
                "email": members[0].email,
                "phone": "+1 (555) 310-0099",
                "preferred_contact_method": Member.ContactMethod.EMAIL,
                "emergency_contact_name": members[0].emergency_contact_name,
                "emergency_contact_phone": members[0].emergency_contact_phone,
            },
            "proposed": {
                "email": members[0].email,
                "phone": members[0].phone,
                "preferred_contact_method": members[0].preferred_contact_method,
                "emergency_contact_name": members[0].emergency_contact_name,
                "emergency_contact_phone": members[0].emergency_contact_phone,
            },
            "acted_at": _datetime_for_date(_date_in_month_offset(today, -2, 14), 11, now),
            "comment": "Verified phone update with member portal confirmation.",
            "approver_key": "staff_demo",
        },
        {
            "member": members[0],
            "request_type": ChangeRequest.RequestType.PROFILE_UPDATE,
            "status": ChangeRequest.Status.REJECTED,
            "reason": "Requested legal name abbreviation update on profile.",
            "previous": {
                "first_name": members[0].first_name,
                "last_name": members[0].last_name,
                "date_of_birth": serialize_member_field(members[0], "date_of_birth"),
            },
            "proposed": {
                "first_name": "A.",
                "last_name": members[0].last_name,
                "date_of_birth": serialize_member_field(members[0], "date_of_birth"),
            },
            "acted_at": _datetime_for_date(_date_in_month_offset(today, -1, 16), 15, now),
            "comment": "Full legal first name is required on membership records.",
            "approver_key": "admin_demo",
        },
        {
            "member": members[0],
            "request_type": ChangeRequest.RequestType.ADDRESS_CHANGE,
            "status": ChangeRequest.Status.PENDING,
            "reason": "Relocating to updated downtown Austin suite next month.",
            "previous": _member_snapshot(members[0], ChangeRequest.RequestType.ADDRESS_CHANGE),
            "proposed": {
                "address_line_1": "901 Congress Ave",
                "address_line_2": "Apt 14C",
                "city": "Austin",
                "state_province": "TX",
                "postal_code": "78701",
                "country": "United States",
            },
            "acted_at": None,
            "comment": "",
            "approver_key": "staff_demo",
        },
    ]

    request_types = (
        ChangeRequest.RequestType.PROFILE_UPDATE,
        ChangeRequest.RequestType.ADDRESS_CHANGE,
        ChangeRequest.RequestType.CONTACT_INFO,
    )
    month_cycle = (-5, -4, -3, -2, -1, 0)

    for idx in range(9):
        member = members[idx + 2]
        req_type = request_types[idx % len(request_types)]
        snapshot = _member_snapshot(member, req_type)
        proposed = dict(snapshot)
        previous = dict(snapshot)
        if req_type == ChangeRequest.RequestType.PROFILE_UPDATE:
            previous["last_name"] = f"{member.last_name}-Prior"
        elif req_type == ChangeRequest.RequestType.ADDRESS_CHANGE:
            previous["address_line_1"] = f"{80 + idx} Old Oak Blvd"
        else:
            previous["phone"] = f"+1 (555) 900-1{idx:03d}"

        acted_date = _date_in_month_offset(today, month_cycle[idx % len(month_cycle)], 10 + idx)
        specs.append(
            {
                "member": member,
                "request_type": req_type,
                "status": ChangeRequest.Status.APPROVED,
                "reason": f"Routine {req_type.replace('_', ' ')} verification #{idx + 1}.",
                "previous": previous,
                "proposed": proposed,
                "acted_at": _datetime_for_date(acted_date, 13, now),
                "comment": "Approved after member identity confirmation.",
                "approver_key": "staff_demo" if idx % 2 == 0 else "admin_demo",
            }
        )

    for idx in range(7):
        member = members[idx + 15]
        req_type = request_types[(idx + 1) % len(request_types)]
        snapshot = _member_snapshot(member, req_type)
        proposed = dict(snapshot)
        if req_type == ChangeRequest.RequestType.PROFILE_UPDATE:
            proposed["date_of_birth"] = "1901-01-01"
        elif req_type == ChangeRequest.RequestType.ADDRESS_CHANGE:
            proposed["postal_code"] = "00000"
        else:
            proposed["phone"] = "000"

        acted_date = _date_in_month_offset(
            today,
            month_cycle[(idx + 1) % len(month_cycle)],
            12 + idx,
        )
        specs.append(
            {
                "member": member,
                "request_type": req_type,
                "status": ChangeRequest.Status.REJECTED,
                "reason": f"Incomplete {req_type.replace('_', ' ')} submission #{idx + 1}.",
                "previous": snapshot,
                "proposed": proposed,
                "acted_at": _datetime_for_date(acted_date, 16, now),
                "comment": "Submitted details did not pass validation requirements.",
                "approver_key": "admin_demo" if idx % 2 == 0 else "staff_demo",
            }
        )

    for idx in range(9):
        member = members[idx + 28]
        req_type = request_types[(idx + 2) % len(request_types)]
        snapshot = _member_snapshot(member, req_type)
        proposed = dict(snapshot)
        if req_type == ChangeRequest.RequestType.PROFILE_UPDATE:
            proposed["first_name"] = f"{member.first_name} Jr."
        elif req_type == ChangeRequest.RequestType.ADDRESS_CHANGE:
            proposed["address_line_1"] = f"{400 + idx} Innovation Way"
            proposed["address_line_2"] = f"Suite {20 + idx}"
        else:
            proposed["phone"] = f"+1 (555) 740-{3100 + idx:04d}"
            proposed["preferred_contact_method"] = Member.ContactMethod.EMAIL

        specs.append(
            {
                "member": member,
                "request_type": req_type,
                "status": ChangeRequest.Status.PENDING,
                "reason": f"Pending {req_type.replace('_', ' ')} review #{idx + 1}.",
                "previous": snapshot,
                "proposed": proposed,
                "acted_at": None,
                "comment": "",
                "approver_key": "staff_demo",
            }
        )

    return specs


def _seed_change_requests(
    *,
    members: list[Member],
    demo_users: dict[str, User],
    today: date,
    now: datetime,
) -> tuple[int, int]:
    """Create or restore 28 change requests and matching approval audit trails."""
    specs = _build_request_specs(members, today, now)
    request_count = 0
    approval_count = 0

    for spec in specs:
        member: Member = spec["member"]  # type: ignore[assignment]
        request_type = str(spec["request_type"])
        target_status = str(spec["status"])
        reason = str(spec["reason"])
        approver = demo_users[str(spec["approver_key"])]
        acted_at: datetime | None = spec["acted_at"]  # type: ignore[assignment]
        comment = str(spec["comment"])

        existing = ChangeRequest.objects.filter(
            member=member,
            request_type=request_type,
            reason=reason,
        ).first()

        pending_conflict_qs = ChangeRequest.objects.filter(
            member=member,
            request_type=request_type,
            status=ChangeRequest.Status.PENDING,
        )
        if existing is not None:
            pending_conflict_qs = pending_conflict_qs.exclude(pk=existing.pk)
        has_pending_conflict = (
            target_status == ChangeRequest.Status.PENDING and pending_conflict_qs.exists()
        )

        if existing is None and has_pending_conflict:
            continue

        if existing is None:
            change_request = ChangeRequest.objects.create(
                member=member,
                submitted_by=member.user,
                request_type=request_type,
                status=target_status,
                proposed_changes=dict(spec["proposed"]),  # type: ignore[arg-type]
                previous_snapshot=dict(spec["previous"]),  # type: ignore[arg-type]
                reason=reason,
                reviewed_by=approver if target_status != ChangeRequest.Status.PENDING else None,
                reviewed_at=acted_at,
            )
        else:
            change_request = existing
            change_request.submitted_by = member.user
            change_request.proposed_changes = dict(spec["proposed"])  # type: ignore[arg-type]
            change_request.previous_snapshot = dict(spec["previous"])  # type: ignore[arg-type]
            if not has_pending_conflict:
                change_request.status = target_status
            if change_request.status == ChangeRequest.Status.PENDING:
                change_request.reviewed_by = None
                change_request.reviewed_at = None
            else:
                change_request.reviewed_by = approver
                change_request.reviewed_at = acted_at
            change_request.save()

        request_count += 1

        if change_request.status == ChangeRequest.Status.PENDING:
            change_request.approval_actions.all().delete()
            _ensure_member_activity(
                member=member,
                event_type=MemberActivity.EventType.GENERAL,
                summary=(
                    f"Submitted {change_request.get_request_type_display().lower()} "
                    f"request ({change_request.reference_code})"
                ),
                details=reason,
                actor=member.user,
                occurred_at=_datetime_for_date(today, 10, now),
            )
            continue

        decision = (
            ApprovalAction.Decision.APPROVED
            if change_request.status == ChangeRequest.Status.APPROVED
            else ApprovalAction.Decision.REJECTED
        )
        change_request.approval_actions.exclude(decision=decision).delete()
        ApprovalAction.objects.update_or_create(
            change_request=change_request,
            decision=decision,
            defaults={
                "approver": approver,
                "comment": comment,
                "acted_at": acted_at or now,
            },
        )
        approval_count += 1

        verb = "Approved" if decision == ApprovalAction.Decision.APPROVED else "Rejected"
        ev_type = (
            MemberActivity.EventType.PROFILE_UPDATED
            if decision == ApprovalAction.Decision.APPROVED
            else MemberActivity.EventType.GENERAL
        )
        _ensure_member_activity(
            member=member,
            event_type=ev_type,
            summary=(
                f"{verb} {change_request.get_request_type_display().lower()} "
                f"request ({change_request.reference_code})"
            ),
            details=comment,
            actor=approver,
            occurred_at=acted_at or now,
        )

    return request_count, approval_count


def _seed_locations() -> int:
    """Create or restore office and anonymized member service locations."""
    for spec in LOCATION_SPECS:
        code = str(spec["code"])
        defaults = {
            "name": str(spec["name"]),
            "location_type": str(spec["location_type"]),
            "status": str(spec["status"]),
            "latitude": spec["latitude"],
            "longitude": spec["longitude"],
            "street_address": str(spec.get("street_address", "")),
            "city": str(spec["city"]),
            "region": str(spec.get("region", "")),
            "postal_code": str(spec.get("postal_code", "")),
            "country": str(spec.get("country", "United States")),
            "contact_phone": str(spec.get("contact_phone", "")),
            "contact_email": str(spec.get("contact_email", "")),
            "operating_hours": str(spec.get("operating_hours", "")),
            "notes": str(spec.get("notes", "")),
        }
        location, _ = Location.objects.update_or_create(code=code, defaults=defaults)
        location.full_clean()
    return len(LOCATION_SPECS)


def _seed_website_images() -> dict[str, WagtailImage]:
    """Ensure sample Pillow-generated Wagtail images exist for public pages."""
    images: dict[str, WagtailImage] = {}
    for spec in IMAGE_SPECS:
        key = str(spec["key"])
        title = str(spec["title"])
        existing = WagtailImage.objects.filter(title=title).first()
        if (
            existing is not None
            and existing.file
            and existing.file.storage.exists(existing.file.name)
        ):
            images[key] = existing
            continue

        content_file = _generate_pillow_png(
            filename=str(spec["filename"]),
            palette=spec["palette"],  # type: ignore[arg-type]
        )
        if existing is not None:
            existing.file.save(str(spec["filename"]), content_file, save=True)
            images[key] = existing
        else:
            images[key] = WagtailImage.objects.create(title=title, file=content_file)
    return images


def _upsert_child_page(parent: Page, model_cls: type[Page], slug: str, attrs: dict[str, object]):
    """Create or update and publish a Wagtail child page under parent."""
    existing = model_cls.objects.child_of(parent).filter(slug=slug).first()
    if existing is None:
        page = model_cls(slug=slug, **attrs)
        parent.add_child(instance=page)
    else:
        page = existing
        for field_name, value in attrs.items():
            setattr(page, field_name, value)
        page.save()
    page.save_revision().publish()
    return page


def _seed_website() -> dict[str, int]:
    """Create or restore Wagtail CMS pages, images, menus, and site settings."""
    images = _seed_website_images()
    root = Page.get_first_root_node()
    default_site = Site.objects.filter(is_default_site=True).first()

    home_body = [
        (
            "section_heading",
            {
                "eyebrow": "Unified Platform",
                "heading": "Built for modern member organizations",
                "subheading": (
                    "Coordinate internal teams, member records, approvals, and service "
                    "coverage from one accessible workspace."
                ),
                "alignment": "center",
            },
        ),
        (
            "feature_grid",
            {
                "heading": "Core Capabilities",
                "subheading": "End-to-end tools designed for operational clarity.",
                "items": [
                    {
                        "icon": "users",
                        "title": "Member Portal",
                        "description": (
                            "Self-service profile records, status visibility, and change requests."
                        ),
                        "link_label": "Member Sign In",
                        "link_url": "/accounts/login/",
                    },
                    {
                        "icon": "check",
                        "title": "Approval Workflows",
                        "description": (
                            "Structured staff review queues with full decision audit trails."
                        ),
                        "link_label": "Staff Workspace",
                        "link_url": "/staff/dashboard/",
                    },
                    {
                        "icon": "chart",
                        "title": "Live Analytics",
                        "description": (
                            "Database-backed KPIs and monthly activity tracking across teams."
                        ),
                        "link_label": "View Services",
                        "link_url": "/services/",
                    },
                ],
            },
        ),
        (
            "stats_row",
            {
                "heading": "Platform Snapshot",
                "stats": [
                    {"value": "100+", "label": "Active Members", "caption": "Across 3 tiers"},
                    {"value": "30+", "label": "Staff Specialists", "caption": "7 active teams"},
                    {"value": "99.9%", "label": "Availability", "caption": "Verified health"},
                ],
            },
        ),
        (
            "image_banner",
            {
                "heading": "Operational visibility across every office",
                "body": (
                    "Explore regional office locations and anonymized member service coverage "
                    "with real-time filtering."
                ),
                "image": images["analytics"],
                "image_alt": "Operations analytics banner illustration",
                "cta_label": "Explore Services",
                "cta_url": "/services/",
            },
        ),
        (
            "testimonial",
            {
                "quote": (
                    "BusinessHub unified our member updates and regional operations without "
                    "adding friction for staff or members."
                ),
                "author_name": "Jordan Lee",
                "author_role": "Director of Operations",
                "organization": "Northwind Partners",
            },
        ),
        (
            "cta_banner",
            {
                "heading": "Ready to join BusinessHub?",
                "body": (
                    "Register for a member account or contact our team for a guided walkthrough."
                ),
                "primary_label": "Register as a Member",
                "primary_url": "/portal/register/",
                "secondary_label": "Contact Us",
                "secondary_url": "/contact/",
            },
        ),
    ]

    home_attrs: dict[str, object] = {
        "title": "Home",
        "slug": "businesshub-home",
        "seo_title": "BusinessHub | Operations & Member Portal",
        "search_description": (
            "Unified business management, member portal, analytics, and Wagtail CMS."
        ),
        "show_in_menus": True,
        "hero_eyebrow": "Enterprise Platform",
        "hero_title": "Unified Operations & Member Portal",
        "hero_subtitle": (
            "Manage internal departments, member records, change-request approvals, and "
            "service locations in one accessible Django and Wagtail workspace."
        ),
        "hero_image": images["hero"],
        "hero_image_alt": "BusinessHub workspace platform overview",
        "hero_primary_cta_label": "Register as a Member",
        "hero_primary_cta_url": "/portal/register/",
        "hero_secondary_cta_label": "Sign In",
        "hero_secondary_cta_url": "/accounts/login/",
        "body": home_body,
    }

    home = HomePage.objects.first()
    if home is None:
        home = HomePage(**home_attrs)
        root.add_child(instance=home)
    else:
        for field_name, value in home_attrs.items():
            setattr(home, field_name, value)
        home.save()
    home.save_revision().publish()

    if default_site is not None:
        old_root = default_site.root_page
        default_site.root_page = home
        default_site.site_name = "BusinessHub"
        default_site.save()
        if (
            old_root is not None
            and old_root.pk != home.pk
            and old_root.depth > 1
            and old_root.specific_class is Page
        ):
            old_root.delete()
    else:
        default_site = Site.objects.create(
            hostname="localhost",
            port=80,
            site_name="BusinessHub",
            root_page=home,
            is_default_site=True,
        )

    about = _upsert_child_page(
        home,
        AboutPage,
        "about",
        {
            "title": "About Us",
            "seo_title": "About Us · BusinessHub",
            "search_description": "Learn how BusinessHub connects operations teams and members.",
            "show_in_menus": True,
            "intro_heading": "About BusinessHub",
            "intro_summary": (
                "Connecting internal teams and members with transparent workflows and "
                "accessible design."
            ),
            "banner_image": images["about"],
            "banner_image_alt": "BusinessHub operations team overview",
            "body": [
                (
                    "rich_text",
                    {
                        "heading": "Our Mission",
                        "body": (
                            "<p>BusinessHub gives operations teams and members a shared, "
                            "auditable source of truth for onboarding, account updates, and "
                            "regional coordination.</p>"
                        ),
                    },
                ),
                (
                    "stats_row",
                    {
                        "heading": "Organization Footprint",
                        "stats": [
                            {"value": "6", "label": "Regional Offices", "caption": "North America"},
                            {"value": "8", "label": "Departments", "caption": "Dedicated teams"},
                            {"value": "24h", "label": "Review Target", "caption": "Change SLA"},
                        ],
                    },
                ),
            ],
        },
    )

    services = _upsert_child_page(
        home,
        ServicesPage,
        "services",
        {
            "title": "Services",
            "seo_title": "Services · BusinessHub",
            "search_description": (
                "Explore BusinessHub member portal, approval, and analytics tools."
            ),
            "show_in_menus": True,
            "intro_heading": "Platform Services",
            "intro_summary": "Modular workflows tailored for staff coordinators and members.",
            "banner_image": images["services"],
            "banner_image_alt": "BusinessHub platform service modules",
            "body": [
                (
                    "services_grid",
                    {
                        "heading": "Service Catalog",
                        "subheading": "Core capabilities included across membership tiers.",
                        "services": [
                            {
                                "title": "Member Onboarding & Portal",
                                "category": "Portal",
                                "badge": "Self-Service",
                                "summary": (
                                    "Streamlined registration, membership tiers, and personal "
                                    "account history."
                                ),
                                "image": images["hero"],
                                "image_alt": "Member portal onboarding illustration",
                                "cta_label": "Register now",
                                "cta_url": "/portal/register/",
                            },
                            {
                                "title": "Verified Change Approvals",
                                "category": "Compliance",
                                "badge": "Audited",
                                "summary": (
                                    "Submit profile, address, and contact updates with clear "
                                    "before-and-after staff review."
                                ),
                                "image": images["services"],
                                "image_alt": "Verified approval workflow illustration",
                                "cta_label": "Sign in",
                                "cta_url": "/accounts/login/",
                            },
                            {
                                "title": "Analytics & Coverage Maps",
                                "category": "Operations",
                                "badge": "Real-Time",
                                "summary": (
                                    "Monitor department capacity, registration trends, and "
                                    "anonymized service zones."
                                ),
                                "image": images["analytics"],
                                "image_alt": "Operations analytics and coverage map",
                                "cta_label": "Contact team",
                                "cta_url": "/contact/",
                            },
                        ],
                    },
                )
            ],
        },
    )

    faq = _upsert_child_page(
        home,
        FAQPage,
        "faq",
        {
            "title": "FAQ",
            "seo_title": "FAQ · BusinessHub",
            "search_description": (
                "Frequently asked questions about BusinessHub accounts and portal."
            ),
            "show_in_menus": True,
            "intro_heading": "Frequently Asked Questions",
            "intro_summary": "Answers to common member portal and onboarding questions.",
            "banner_image": images["about"],
            "banner_image_alt": "BusinessHub help and FAQ banner",
            "body": [
                (
                    "faq_section",
                    {
                        "heading": "Membership & Portal",
                        "subheading": "Everything you need to get started.",
                        "items": [
                            {
                                "question": "How do I update my address or contact details?",
                                "answer": (
                                    "<p>Sign in to the Member Portal and open Change Requests "
                                    "to submit an update for staff verification.</p>"
                                ),
                            },
                            {
                                "question": "Can pending members sign in to the portal?",
                                "answer": (
                                    "<p>Yes. Pending members can sign in to view their account "
                                    "status, history, and request status.</p>"
                                ),
                            },
                            {
                                "question": "How is member address privacy protected?",
                                "answer": (
                                    "<p>Member street addresses are visible only to the owning "
                                    "member and authorized staff, never on public pages.</p>"
                                ),
                            },
                        ],
                    },
                )
            ],
        },
    )

    contact = _upsert_child_page(
        home,
        ContactPage,
        "contact",
        {
            "title": "Contact Us",
            "seo_title": "Contact Us · BusinessHub",
            "search_description": "Get in touch with the BusinessHub operations and member team.",
            "show_in_menus": True,
            "intro_heading": "Contact Our Team",
            "intro_summary": (
                "Reach out with membership inquiries, onboarding questions, or feedback."
            ),
            "banner_image": images["contact"],
            "banner_image_alt": "BusinessHub contact and support banner",
            "submit_button_label": "Send Inquiry",
            "thank_you_title": "Thank you for contacting BusinessHub",
            "thank_you_text": "<p>Our team has received your inquiry and will reply shortly.</p>",
            "from_address": "noreply@businesshub.local",
            "to_address": "support@businesshub.local",
            "subject": "BusinessHub Website Contact Inquiry",
            "body": [
                (
                    "rich_text",
                    {
                        "heading": "Support Hours",
                        "body": "<p>Monday to Friday, 8:30 AM - 5:30 PM local office time.</p>",
                    },
                )
            ],
        },
    )
    contact.form_fields.all().delete()
    for sort_order, field_spec in enumerate(CONTACT_FORM_FIELDS, start=1):
        ContactFormField.objects.create(page=contact, sort_order=sort_order, **field_spec)
    contact.refresh_from_db()
    contact.save_revision().publish()

    header_menu, _ = NavigationMenu.objects.update_or_create(
        slug="main-header",
        defaults={"title": "Main Header"},
    )
    header_menu.items.all().delete()
    header_items = (
        {"label": "Home", "link_page": home},
        {"label": "About Us", "link_page": about},
        {"label": "Services", "link_page": services},
        {"label": "FAQ", "link_page": faq},
        {"label": "Contact", "link_page": contact},
    )
    for sort_order, item_spec in enumerate(header_items, start=1):
        NavigationMenuItem.objects.create(menu=header_menu, sort_order=sort_order, **item_spec)

    footer_menu, _ = NavigationMenu.objects.update_or_create(
        slug="footer-links",
        defaults={"title": "Footer Links"},
    )
    footer_menu.items.all().delete()
    footer_items = (
        {"label": "About Us", "link_page": about},
        {"label": "Services", "link_page": services},
        {"label": "FAQ", "link_page": faq},
        {"label": "Contact", "link_page": contact},
        {"label": "Member Portal", "link_url": "/portal/"},
        {"label": "Staff Workspace", "link_url": "/staff/dashboard/"},
    )
    for sort_order, item_spec in enumerate(footer_items, start=1):
        NavigationMenuItem.objects.create(menu=footer_menu, sort_order=sort_order, **item_spec)

    WebsiteSettings.objects.update_or_create(
        site=default_site,
        defaults={
            "brand_name": "BusinessHub",
            "footer_tagline": "Enterprise Business Management & Member Portal",
            "header_menu": header_menu,
            "footer_menu": footer_menu,
        },
    )

    return {"pages": 5, "images": len(images), "menus": 2}


class Command(BaseCommand):
    """Seed BusinessHub with idempotent demo users, domain data, and Wagtail pages."""

    help = "Populate BusinessHub with idempotent demo accounts, sample data, and Wagtail CMS pages."

    def handle(self, *args, **options) -> None:
        """Execute all idempotent seed routines inside a single database transaction."""
        today = timezone.localdate()
        now = timezone.now()

        with transaction.atomic():
            demo_users, created_demo_count = _seed_demo_accounts()
            departments = _seed_departments()
            staff_records = _seed_staff(
                departments=departments,
                demo_users=demo_users,
                today=today,
            )
            members, activity_count = _seed_members(
                demo_users=demo_users,
                today=today,
                now=now,
            )
            request_count, approval_count = _seed_change_requests(
                members=members,
                demo_users=demo_users,
                today=today,
                now=now,
            )
            location_count = _seed_locations()
            website_counts = _seed_website()

        self.stdout.write(
            self.style.SUCCESS(
                "BusinessHub seed complete: "
                f"demo_users_created={created_demo_count}, "
                f"departments={len(departments)}, "
                f"staff={len(staff_records)}, "
                f"members={len(members)}, "
                f"member_activities={activity_count}, "
                f"change_requests={request_count}, "
                f"approval_actions={approval_count}, "
                f"locations={location_count}, "
                f"wagtail_pages={website_counts['pages']}, "
                f"wagtail_images={website_counts['images']}"
            )
        )
        self.stdout.write("Demo usernames: admin_demo (admin), staff_demo (staff), member_demo")
