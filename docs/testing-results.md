# Courtly Project Test Results

Test run: 2026-12-15. These results describe the current local checkout only.
They do not certify every Courtly requirement or a production deployment.

## Automated Checks

| Check | Result |
|---|---|
| `.\\backend\\venv\\Scripts\\python.exe -m pytest -v` | **19 passed** |
| `node --test frontend/tests/*.test.js` | **5 passed** |
| `node --check frontend/js/app.js` | Passed |
| `node --check frontend/js/config.js` | Passed |
| `node --check frontend/js/quote.js` | Passed |
| `git diff --check` | Passed |
| Frontend HTML local `href`/`src` reference scan | Passed; all referenced local assets/pages exist |

Backend coverage includes health/root JSON, courts and sport API filtering,
valid/invalid dates and slots, quote boundaries and GST rounding, registration,
role assignment, login/logout/session behavior, booking ownership checks during
cancellation, staff authorization and filters, adjacent bookings, and concurrent
same-slot requests (exactly one succeeds).

## Local Browser Checks

Executed against the local frontend and Flask API, including a fresh `localhost`
origin to avoid relying on the browser's cached Axios file:

- Landing page loaded all five active courts.
- A guest opening the booking page was redirected to login.
- Registration created an account but did not sign the customer in; separate
  login continued to booking.
- Selected a court/date/slot and received a quote matching the server amount.
- Created a booking, found it in My Bookings, cancelled it, and confirmed the
  same slot appeared available again.
- Staff login from a customer booking redirect opened `staff.html`; staff could
  view customer booking information and filter booked/cancelled listings.
- At a 375px viewport, the home and staff pages had no horizontal overflow.
- The backend root returned JSON while the frontend server returned HTML.

Browser-created customer accounts and bookings were removed from the local
development database after these checks.

## Fixes Found During Testing

- The missing `axios.min.js` caused a clean browser to fail at startup. The
  frontend now uses native Fetch, and a fresh-origin end-to-end booking flow
  passed.
- Staff login could honor a customer `next=book.html` redirect. It now routes
  staff to their staff schedule; browser-tested.
- Added repeatable backend checks for adjacent booking intervals and concurrent
  same-slot booking requests.

See [BUGS.md](../BUGS.md) for the tracked issue list.

## Requirements Not Satisfied or Not Verified

Passing tests do **not** mean the entire attached requirements document is
satisfied. The current code still lacks an administrator role and dashboard,
court management, user/role administration, customer profile/password
management, complete court detail pages, search/court filters for staff,
utilization reporting, expanded booking history/detail views, cancellation
eligibility rules, and several requested project documents.

Production deployment, production cookie/CORS behavior, persistent production
storage, backups, and a deployed end-to-end workflow were not verified in this
test run. Past-date booking policy also remains unspecified.
