# Courtly System Design

Status: proposed Phase 2 design, based on the attached requirements and the
current Flask + SQLite + static HTML/CSS/JavaScript project. Product decisions
listed at the end must be confirmed before implementing the dependent features.

## 1. Architecture

```mermaid
flowchart LR
    Browser["Customer / Staff / Admin browser"]
    Static["Static frontend<br/>HTML, CSS, JavaScript, Fetch"]
    API["Flask REST API<br/>authentication, authorization, validation"]
    Logic["Pricing and booking rules"]
    DB[("SQLite database")]

    Browser -->|"Loads pages and assets"| Static
    Static -->|"HTTPS JSON requests<br/>credentials: include"| API
    API --> Logic
    API --> DB
```

The frontend and API are separate deployable services. The API root returns
service JSON and does not serve web pages. The frontend calls the API using
`API_BASE_URL`, Fetch, credentialed requests, and a server-side CORS allowlist.
No new frontend framework or database service is required for the initial
implementation.

### Backend responsibilities

- Validate requests and return consistent JSON errors.
- Authenticate users with hashed passwords and signed, HTTP-only session cookies.
- Enforce role and booking-ownership checks on every protected endpoint.
- Own court availability, overlap checks, pricing, booking creation, and
  cancellation rules.
- Use SQLite transactions for booking conflict detection and insertion.
- Keep production configuration and persistent database paths external to code.

### Frontend responsibilities

- Provide separate public, customer, staff, and administrator pages.
- Collect inputs, show available slots and a detailed server quote, and submit
  booking actions.
- Render loading, error, success, and empty states.
- Never decide authorization or trust a client-supplied booking price.

## 2. Roles and Authorization

| Role | Permitted operations |
|---|---|
| Customer | Browse active courts, view availability/quotes, create bookings, view own bookings/profile, update permitted profile fields, cancel eligible own bookings |
| Staff | View and search bookings, filter by date/court/status, inspect customer booking information, cancel bookings where authorized |
| Administrator | Manage courts and prices, manage users/roles where permitted, view and manage all bookings, view system summary metrics |

Authorization is enforced by backend decorators/helpers, not by navigation
visibility. Public registration always creates a customer. Staff/admin accounts
must be provisioned through a protected administrative process. The initial
administrator provisioning mechanism is still a decision to confirm.

## 3. Page Structure

| Area | Pages |
|---|---|
| Public | Landing/court listing, login, registration |
| Customer | Dashboard, court listing/details, booking, booking history/details, profile |
| Staff | Staff dashboard, booking management, booking details |
| Administrator | Overview dashboard, court list/add/edit, user management, booking management/details |

Pages remain separate HTML documents consistent with the current project. Shared
navigation and small UI helpers should be kept lightweight; introducing a
framework is out of scope unless separately approved.

## 4. Data Model

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : creates
    COURTS ||--o{ BOOKINGS : receives
    USERS {
        integer id PK
        text name
        text email UK
        text password_hash
        text role
        text created_at
        text updated_at
    }
    COURTS {
        integer id PK
        text name UK
        text sport
        integer price_per_hour
        boolean is_active
        text created_at
        text updated_at
    }
    BOOKINGS {
        integer id PK
        integer user_id FK
        integer court_id FK
        text play_date
        integer start_hour
        integer hours
        integer amount
        text status
        text created_at
        text updated_at
    }
```

Users hold one of `customer`, `staff`, or `admin`; the role is never accepted
from public registration. A booking references exactly one user and court. The
amount is a server-calculated snapshot so later court price changes do not alter
historic bookings. Add database constraints for valid roles, sports, prices,
booking status, opening/closing times, and foreign keys. Add a composite lookup
index on `(court_id, play_date, status, start_hour)`.

The current SQLite schema lacks timestamps and an administrator role. Schema
changes must be delivered through a migration that preserves existing users,
courts, and bookings. Do not execute the current destructive schema-reset SQL
against production data.

## 5. Booking and Pricing Flow

```mermaid
sequenceDiagram
    actor Customer
    participant UI as Frontend
    participant API as Flask API
    participant DB as SQLite
    Customer->>UI: Select court, date, duration
    UI->>API: GET slots for court/date
    API->>DB: Read booked intervals
    DB-->>API: Active bookings
    API-->>UI: Available hourly slots
    Customer->>UI: Select start time
    UI->>API: GET quote
    API->>DB: Read active court rate
    DB-->>API: Court rate
    API-->>UI: Hourly breakdown, subtotal, GST, total
    Customer->>UI: Confirm booking
    UI->>API: POST booking (no trusted client amount)
    API->>DB: BEGIN IMMEDIATE; check overlap; calculate price; insert
    DB-->>API: Commit or conflict
    API-->>UI: Booking confirmation or conflict
```

Use half-open intervals `[start, end)`. A clash exists if
`existing_start < requested_end AND requested_start < existing_end`. A cancelled
booking releases its interval. The API rechecks inside a write transaction so
concurrent requests cannot both claim an overlapping slot.

For each hour, start with the court base rate, apply the 1.25 peak multiplier at
18:00 or later, then add the weekend surcharge of ₹100. Sum hourly rates, compute
18% GST using half-up rupee rounding, and return the same total for quote and
booking. The client never supplies the authoritative amount.

## 6. API Surface

Existing API behavior should remain compatible where possible. New operations
are proposals; role checks are mandatory.

| Method and path | Access | Purpose |
|---|---|---|
| `GET /api/health` | Public | Health status |
| `GET /api/courts`, `GET /api/courts/<id>` | Public | Active court discovery/details |
| `GET /api/courts/<id>/slots?date=...` | Public | Availability |
| `GET /api/quote?...` | Public | Server-calculated price quote |
| `POST /api/auth/register`, `/login`, `/logout` | Public | Customer registration and session |
| `GET /api/auth/me` | Authenticated | Current account |
| `GET /api/profile`, `PUT /api/profile` | Customer | View/update permitted profile fields |
| `POST /api/auth/password` | Authenticated | Change password after current-password verification |
| `POST /api/bookings`, `GET /api/bookings/mine` | Customer | Create and list own bookings |
| `GET /api/bookings/<id>` | Owner or Staff/Admin | Booking detail subject to authorization |
| `POST /api/bookings/<id>/cancel` | Owner, Staff, or Admin | Cancel only when policy permits |
| `GET /api/staff/bookings?...` | Staff/Admin | Search/filter booking operations |
| `GET/POST /api/admin/courts`, `GET/PUT /api/admin/courts/<id>` | Admin | Court management |
| `GET /api/admin/users`, `PUT /api/admin/users/<id>/role` | Admin | User and role administration |
| `GET /api/admin/dashboard` | Admin | Court, user, booking, and utilization metrics |

Filter inputs should be validated and parameterized. Responses must not expose
password hashes or unrestricted customer data to customers.

## 7. Login and Registration Flow

```mermaid
flowchart TD
    Guest["Guest"] --> Register["Register as customer"]
    Register --> Login["Log in"]
    Login --> Role{"Resolved server role"}
    Role -->|customer| Customer["Customer dashboard / requested booking"]
    Role -->|staff| Staff["Staff dashboard"]
    Role -->|admin| Admin["Administrator dashboard"]
    Customer --> Logout["Logout and clear session"]
    Staff --> Logout
    Admin --> Logout
```

The backend clears any prior session on successful login, stores only the
authenticated user identifier, and checks current role/ownership on each
protected request. For separate production origins, cookies require HTTPS,
`Secure`, `HttpOnly`, an appropriate `SameSite` policy, and exact CORS origins.
Production browser behavior still requires deployment verification.

## 8. Deployment and Testing Strategy

- Run Flask API and static frontend as separate services.
- Configure the deployed API base URL in frontend configuration.
- Set production secret, allowed frontend origins, and a persistent SQLite path
  only on the backend host.
- Verify API health, static assets, login/session, booking, cancellation, and
  database persistence against the actual deployed services before claiming
  deployment success.
- Keep automated unit/API tests in the existing pytest and Node test runners.
- Add browser checks for role navigation, customer booking journey, staff/admin
  flows, and responsive layouts.
- Keep test databases isolated; do not use production seed/reset operations in
  tests.

## 9. Decisions Required Before Implementation

1. **Branding:** use Courtly throughout, or retain Aadukalam Sports Arena?
2. **Initial administrator:** provision from protected environment variables or
   an explicit one-time local bootstrap command?
3. **Customer cancellation:** allow cancellation any time before the slot starts,
   or require a cutoff (if so, how many hours)?
4. **Booking date range:** reject past dates; should there also be a maximum
   advance-booking window?
5. **Profile fields:** allow name only, or name and email (with email uniqueness
   and re-verification policy)?
6. **Production hosting/storage:** which host and persistent storage should the
   deployment target use?
