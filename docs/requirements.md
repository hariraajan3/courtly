# Courtly Requirements Checklist

Audit of the attached Courtly requirements against the current repository on
2026-12-15. This records observed implementation, tests, and gaps; it does not
claim that every requirement is complete.

Status legend: `Implemented` = present in the code and covered by tests or
observed behavior; `Partial` = some of the requirement exists; `Missing` = no
implementation found; `Unverified` = code/configuration exists but has not been
verified in the target environment.

## Project Goal

Courtly is a sports-court booking and management system for football, badminton,
and cricket facilities. Customers discover courts, check availability, receive
a price quote, and manage their bookings. Staff manage booking operations.
Administrators manage courts, users, and system-wide booking activity.

## Roles and Permissions

| Role | Required access | Current status |
|---|---|---|
| Customer | Browse courts, book, view and cancel own bookings | Partial: booking and own-booking APIs/pages exist; profile and richer history views do not |
| Staff | View bookings and perform authorized booking operations | Partial: staff schedule and cancellation exist; court/search filters and detailed views are incomplete |
| System administrator | Manage courts, users, roles, and all bookings | Missing: current schema only has `customer` and `staff`; no administrator operations |

Public registration must always create a customer. Staff and administrator
accounts must be provisioned through a protected process, never by accepting a
role from public registration.

## Functional Requirements

### Account Management

| Requirement | Status | Evidence / gap |
|---|---|---|
| Customer registration, duplicate prevention, password validation, default customer role | Implemented | API and backend tests cover these; registration cannot select staff |
| Login, logout, authenticated session lookup | Implemented | Session APIs and customer journey test |
| Customer profile viewing/updating | Missing | No profile page or update API |
| Password change/reset | Missing | No password-management flow |
| Administrator user viewing/role management | Missing | No administrator role or endpoints |

### Court Discovery and Administration

| Requirement | Status | Evidence / gap |
|---|---|---|
| List active courts | Implemented | API and home-page court cards |
| Filter courts by sport | Partial | API accepts `?sport=`; no filter control in the frontend |
| View an individual court and hourly rate | Partial | API returns basic details; no dedicated court-details page |
| View availability | Implemented | API provides per-hour slots; booking page renders them |
| Show/manage inactive status | Missing | Inactive courts are hidden from public APIs; no management UI |
| Add/edit/activate/deactivate courts | Missing | No court-management endpoints or pages |
| Search/filter staff bookings by court | Missing | Staff page offers date/status scopes only |

### Customer Booking

| Requirement | Status | Evidence / gap |
|---|---|---|
| Select a court, date, and up to three individual one-hour slots | Implemented | Booking page and batch API accept non-consecutive hours and validate availability atomically |
| Show availability; cancelled bookings release slots | Implemented | Slot API and end-to-end backend test |
| Calculate final amount on the server | Implemented | Shared pricing module; client amount is ignored |
| Detect overlaps and recheck when confirming | Implemented | Half-open overlap query within `BEGIN IMMEDIATE` transaction |
| Detailed quote with court, date, base, peak/weekend breakdown | Partial | Quote includes hourly rates, subtotal, GST, total; UI shows only a short total summary and omits the requested breakdown |
| View own bookings | Partial | List includes ID, court name, date, start, duration, amount, status; omits sport and dedicated details |
| Upcoming/past/cancelled views | Missing | One combined list; no such filters |
| Customer cancellation | Partial | Owner/staff check and already-cancelled check exist; no policy for cancellation eligibility or confirmation prompt |
| Booking confirmation/details page | Missing | Success message only; no dedicated details view |

### Staff Booking Operations

| Requirement | Status | Evidence / gap |
|---|---|---|
| Staff-only schedule and booking list | Implemented | Staff page and backend `staff_required` checks |
| Filter by date and status | Implemented | Staff UI/API support these filters |
| View customer information | Implemented | Staff listing includes customer name/email |
| Cancel bookings | Implemented | Backend permits staff cancellation |
| Search, court filter, detailed views, utilization | Missing | No search/court filter, detail page, or utilization metrics |

### Administrator Operations

All administrator requirements are **Missing**: there is no administrator role,
dashboard, court CRUD, user/role management, or administrator booking workflow.
The current `/api/admin/...` endpoints are actually staff-protected, not
administrator-protected.

## Business Rules and Acceptance Criteria

- Arena hours are 06:00 through 22:00; a booking must end by 22:00.
- A booking selection contains at least 1 and at most 3 one-hour slots; slots may be non-consecutive.
- The API validates date format/calendar validity, but does not reject past dates
  or enforce an advance-booking window; those rules need a product decision.
- Booking intervals use `[start, end)` semantics. Same-court bookings on the same
  date conflict when `existing_start < requested_end` and
  `requested_start < existing_end`.
- Cancelled bookings do not block availability.
- Booking conflicts are checked again at confirmation time; the server serializes
  the clash check and insert and calculates the amount itself.
- Peak pricing starts at 18:00 and applies a 1.25 multiplier.
- Weekends add ₹100 per booked hour.
- GST is 18%, with half-rupee values rounded up.
- Quotes and confirmed booking totals must use the same pricing logic.
- Customers can only view and cancel their own bookings. Staff/admin permissions
  must be enforced by backend operations, not only by hidden UI.

The current tests cover pricing boundaries, booking conflicts, adjacent
bookings, simultaneous booking requests, the customer booking/cancellation
journey, and staff authorization. They do not test date eligibility,
administrator operations, or production persistence.

## Data Requirements

- Users: ID, name, unique email, password hash, role, created/updated timestamps.
- Courts: ID, name, sport, hourly price, active status, created/updated timestamps.
- Bookings: ID, customer/court references, date, start, duration, final amount,
  status, created/updated timestamps.
- Preserve foreign-key integrity, validation constraints, and efficient lookup
  by court/date/status.
- Prevent duplicate overlapping active bookings while allowing cancelled
  bookings to release the time.

Current SQLite tables cover users, courts, and bookings with basic constraints,
but do not include timestamps, an administrator role, a database-level overlap
constraint or a supporting composite lookup index. The API serializes booking
writes and checks overlap; a concurrent-request test now verifies only one
same-slot request succeeds.

## Quality, UI, and Delivery Requirements

- Keep the existing lightweight implementation approach: Flask API, SQLite,
  plain HTML/CSS/JavaScript, and separate frontend/backend services.
- Responsive styling, basic loading/error/success feedback, and empty states are
  present. Cancellation has no confirmation prompt; page headers/navigation are
  duplicated rather than shared components.
- Required pages include public landing/login/register; customer dashboard,
  court list/details, booking, history, and profile; staff dashboard and booking
  management; and administrator dashboards and management pages.
- Secure production secrets and cross-origin session access; verify health,
  authentication, and persistent database storage before claiming deployment.
- Password hashing, HttpOnly sessions, production Secure cookies, and CORS
  origin allowlisting exist. No explicit CSRF-token mechanism was found; review
  the production auth model before deployment.
- Maintain actual test results and documentation; do not report unverified
  features or deployment as complete.

## Existing Project Baseline and Gaps

The repository currently uses the Aadukalam Sports Arena name and has a Flask
REST API, SQLite schema, and separate static pages for home, login, registration,
booking, booking history, and a staff schedule. The backend implements customer
authentication, court listing/details, slots, quotes, booking creation,
customer booking history/cancellation, and staff booking operations.

The current implementation does not yet satisfy the full Courtly scope:
administrator role and management, profile management, complete court CRUD,
expanded customer/staff dashboards and filters, detailed quote/history pages,
and production persistence/backup remain missing or partial. The requested
Courtly branding also differs from the current product name.

## Test and Deliverable Audit

| Item | Status |
|---|---|
| Backend automated tests | Implemented: 19 tests passed in the last run |
| Frontend automated tests | Implemented: 5 quote-helper tests passed in the last run |
| Browser check | Verified registration/login, guest redirect, quote, booking, history, cancel/release, staff routes/filters, and mobile overflow locally; not an automated browser suite |
| Frontend resource references | All local HTML links/scripts resolve; missing Axios asset was removed and replaced by native Fetch |
| Production cookie/CORS test | Not verified in this run |
| CI workflow | Present for backend and frontend tests |
| Production deployment | Unverified; no deployed environment was checked |
| Persistent production database and backup | Missing/unverified; current deployment guidance does not configure persistent storage or backups |
| README and API endpoint summary | Present |
| Requirements checklist | Present in this file |
| Database schema and seed data | Present |
| System/frontend/backend architecture, ERD, and booking/auth flow diagrams | Present as a proposed design in `docs/system-design.md`; pending approval |
| Separate pricing documentation | Missing |
| Test-results documentation | Present in `docs/testing-results.md` |
| Screenshots, project report, AI-usage log, demo plan | Missing |

## Decisions to Confirm During System Design

- How should the first administrator account be securely provisioned?
- What cancellation deadline or other eligibility rule should customers follow?
- Are bookings allowed for past dates, and what is the maximum advance-booking
  window?
- Which customer profile fields may be changed?
- Which deployment host and persistent database/storage option will be used?

## Completion Checklist

- [ ] Confirm the requirements and resolve the open business decisions.
- [ ] Approve the proposed Phase 2 system design before implementation.
- [ ] Implement and test each approved phase without introducing a different
  frontend/backend framework unless explicitly approved.
