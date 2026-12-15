# Aadukalam Sports Arena – Court Booking App

Frontend: `https://<your-frontend-host>` · Backend API: `https://<your-backend-host>`

Full-stack court booking application with a **Flask REST API** backend (`SQLite` via `sqlite3`) and a decoupled **HTML/CSS/JavaScript** frontend using the browser's Fetch API.

## Project Structure

```
├── backend/                # Flask API, pricing rules, SQLite schema/seed, venv & Python tests
│   ├── venv/
│   ├── app.py
│   ├── pricing.py
│   ├── schema.sql
│   ├── seed.sql
│   ├── queries.sql
│   ├── requirements.txt
│   ├── .env.example
│   └── tests/
└── frontend/               # Multi-page HTML, CSS, JavaScript UI & Node unit tests
    ├── index.html
    ├── book.html
    ├── bookings.html
    ├── login.html
    ├── register.html
    ├── staff.html
    ├── css/style.css
    ├── js/app.js
    ├── js/quote.js
    └── tests/
```

## How to Run Locally

1. **Create and activate the virtual environment inside `backend/`** (Python 3.10+):
   ```powershell
   python -m venv backend\venv
   .\backend\venv\Scripts\Activate.ps1
   ```
   *(On Mac/Linux: `source backend/venv/bin/activate`)*

2. **Install dependencies**:
   ```powershell
   pip install -r backend/requirements.txt
   ```

3. **Start the Flask API backend** (port `5000`):
   ```powershell
   python backend/app.py
   ```
   The database (`backend/arena.db`) is automatically initialized from `backend/schema.sql` and `backend/seed.sql` on first run if missing. Visiting `http://127.0.0.1:5000` or `http://127.0.0.1:5000/api/health` returns the JSON health status.

4. **Start the standalone frontend** (port `5500`, connected to the backend via Fetch):
   ```powershell
   python -m http.server 5500 --directory frontend
   ```
   Open `http://127.0.0.1:5500/index.html` in your browser *(or serve `frontend/` with VS Code Live Server on port `5500`)*.

5. **Run the automated tests**:
   ```powershell
   python -m pytest backend/tests -v
   node --test frontend/tests/quote.test.js
   ```

## Deploy Frontend and Backend Separately

The backend URL is an API service, not the website. Deploy the two folders as separate services:

1. Deploy `backend/` as a Python web service. Use build command `pip install -r requirements.txt` and start command `gunicorn app:app`.
2. Deploy `frontend/` as a static site. Set `configuredApiBaseUrl` in `frontend/js/config.js` to the backend's base URL (for example, `https://your-api.onrender.com`).
3. Set backend environment variables `APP_ENV=production`, a random `SECRET_KEY`, and `CORS_ORIGINS` to the exact frontend origin (for example, `https://your-site.onrender.com`).
4. Open the frontend URL to use the website. Opening the backend URL should return API service JSON; `/api/health` returns health JSON.

Booking starts from the home page. Create an account on **Register**, log in, then choose a court and up to three available one-hour slots (they can be non-consecutive). Staff logins open the staff schedule; customer bookings are only available to customer accounts.

## Test Accounts (Seed Data)

| Role | Email | Password |
|---|---|---|
| Staff | `nandhini@aadukalam.in` | `Staff@2026` |
| Customer | `arun@example.com` | `Arun@2026` |
| Customer | `divya@example.com` | `Divya@2026` |
| Customer | `farhan@example.com` | `Farhan@2026` |

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | Set to `production` on the live host (enables `SESSION_COOKIE_SECURE` and enforces a non-default `SECRET_KEY`). |
| `SECRET_KEY` | `dev-only-secret` | Flask session cookie signing secret. Must be set to a random secret in `production` (e.g., `python -c "import secrets; print(secrets.token_hex(32))"`). |
| `DATABASE_PATH` | `backend/arena.db` | Path to the SQLite database file (tests set this to `backend/test_arena.db`). |
| `CORS_ORIGINS` | `""` *(localhost/127.0.0.1 allowed in dev)* | Comma-separated allowed frontend origins for CORS with credentials in `production`. |

## API Endpoints

| Method & Path | Auth | Description | Status Codes |
|---|---|---|---|
| `GET /` | Public | Returns API service info & health path | `200` |
| `GET /api/health` | Public | Returns `{"status": "ok", "env": APP_ENV}` | `200` |
| `GET /api/courts` | Public | Lists active courts (optional `?sport=` filter, case-insensitive) | `200` |
| `GET /api/courts/<id>` | Public | Returns one active court | `200`, `404` |
| `GET /api/courts/<id>/slots?date=YYYY-MM-DD` | Public | Returns 16 hourly slots (6–21) with availability | `200`, `400`, `404` |
| `GET /api/quote?court_id=&date=&start_hour=&hours=` | Public | Quotes a contiguous booking; returns hourly rates, `subtotal`, `gst`, and `total` | `200`, `400`, `404` |
| `GET /api/quote?court_id=&date=&selected_hours=6,9,18` | Public | Quotes selected one-hour slots (up to three, not necessarily consecutive) | `200`, `400`, `404` |
| `POST /api/auth/register` | Public | Registers a new customer; log in separately afterward | `201`, `400`, `409` |
| `POST /api/auth/login` | Public | Logs in a user and sets `HttpOnly` session cookie | `200`, `400`, `401` |
| `POST /api/auth/logout` | Public | Clears the session cookie | `200` |
| `GET /api/auth/me` | Login | Returns the currently logged-in user | `200`, `401` |
| `POST /api/bookings` | Login | Books a slot with server-calculated `amount` | `201`, `400`, `401`, `404`, `409` |
| `POST /api/bookings/batch` | Login | Atomically books selected one-hour slots and returns the combined server-calculated total | `201`, `400`, `401`, `404`, `409` |
| `GET /api/bookings/mine` | Login | Lists the logged-in user's bookings | `200`, `401` |
| `POST /api/bookings/<id>/cancel` | Owner or Staff | Cancels a booking | `200`, `401`, `403`, `404`, `409` |
| `GET /api/admin/bookings?date=YYYY-MM-DD` | Staff | Lists all bookings on a date with `customer_name` | `200`, `400`, `401`, `403` |
| `GET /api/admin/bookings/all` | Staff | Lists all bookings across all dates (optional `?status=` / `?date=`) with `customer_name` & `customer_email` | `200`, `400`, `401`, `403` |
