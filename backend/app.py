import os
import re
import sqlite3
from datetime import date
from functools import wraps

from flask import Flask, g, jsonify, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

try:
    import pricing
except ImportError:
    from . import pricing

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

APP_ENV = os.environ.get("APP_ENV", "development")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret")
DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "arena.db"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

if APP_ENV == "production" and (not SECRET_KEY or SECRET_KEY == "dev-only-secret"):
    raise RuntimeError("SECRET_KEY must be set in production")

SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",   # staff
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

INT_RE = re.compile(r"^-?\d+$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LOCAL_ORIGIN_RE = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "None" if APP_ENV == "production" else "Lax"
if APP_ENV == "production":
    app.config["SESSION_COOKIE_SECURE"] = True


def _is_allowed_origin(origin):
    if not origin:
        return False
    if origin in CORS_ORIGINS:
        return True
    return APP_ENV != "production" and bool(LOCAL_ORIGIN_RE.match(origin))


@app.before_request
def handle_preflight():
    if request.method == "OPTIONS":
        return "", 204


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")
    if _is_allowed_origin(origin):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers.add("Vary", "Origin")
    return response


def _resolve_db_path():
    return os.environ.get("DATABASE_PATH", DATABASE_PATH)


def get_db():
    conn = sqlite3.connect(_resolve_db_path(), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# AI-assisted (Gemini), checked by me
def init_db():
    with open(os.path.join(BASE_DIR, "schema.sql"), "r", encoding="utf-8") as f:
        schema_sql = f.read()
    with open(os.path.join(BASE_DIR, "seed.sql"), "r", encoding="utf-8") as f:
        seed_sql = f.read()

    conn = get_db()
    try:
        conn.executescript(schema_sql)
        conn.executescript(seed_sql)
        for email, password in SEED_PASSWORDS.items():
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (generate_password_hash(password), email),
            )
        conn.commit()
    finally:
        conn.close()


def is_valid_date(value):
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def is_strict_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def parse_int_arg(raw):
    if not isinstance(raw, str):
        raise ValueError("not a string")
    cleaned = raw.strip()
    if not INT_RE.match(cleaned):
        raise ValueError("not an integer")
    return int(cleaned)


def parse_json_body():
    if not request.is_json:
        return None, (jsonify({"error": "Request body must be JSON"}), 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Request body must be JSON"}), 400)
    return data, None


# AI-assisted (Gemini), checked by me
def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            return jsonify({"error": "Login required"}), 401
        conn = get_db()
        try:
            user = conn.execute(
                "SELECT id, name, email, role FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        finally:
            conn.close()
        if user is None:
            session.clear()
            return jsonify({"error": "Login required"}), 401
        g.current_user = dict(user)
        return fn(*args, **kwargs)

    return wrapper


def staff_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.current_user["role"] != "staff":
            return jsonify({"error": "Staff only"}), 403
        return fn(*args, **kwargs)

    return wrapper


@app.errorhandler(404)
def handle_404(_err):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(405)
def handle_405(_err):
    return jsonify({"error": "Method not allowed"}), 405


@app.errorhandler(500)
def handle_500(_err):
    return jsonify({"error": "Internal server error"}), 500


@app.errorhandler(Exception)
def handle_exception(err):
    if isinstance(err, HTTPException):
        return jsonify({"error": err.name}), err.code
    return jsonify({"error": "Internal server error"}), 500


@app.get("/")
def index():
    return (
        jsonify(
            {
                "status": "ok",
                "service": "Aadukalam Sports Arena API",
                "health": "/api/health",
            }
        ),
        200,
    )


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "env": APP_ENV}), 200


@app.get("/api/courts")
def list_courts():
    sport = request.args.get("sport", "").strip()
    conn = get_db()
    try:
        if sport:
            rows = conn.execute(
                "SELECT id, name, sport, price_per_hour FROM courts "
                "WHERE is_active = 1 AND LOWER(sport) = LOWER(?) ORDER BY id ASC",
                (sport,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, name, sport, price_per_hour FROM courts "
                "WHERE is_active = 1 ORDER BY id ASC"
            ).fetchall()
        courts = [dict(row) for row in rows]
        return jsonify({"count": len(courts), "courts": courts}), 200
    finally:
        conn.close()


@app.get("/api/courts/<int:court_id>")
def get_court(court_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if row is None:
            return jsonify({"error": "Court not found"}), 404
        return jsonify(dict(row)), 200
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.get("/api/courts/<int:court_id>/slots")
def get_court_slots(court_id):
    play_date = request.args.get("date", "")
    conn = get_db()
    try:
        court = conn.execute(
            "SELECT id FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        if not is_valid_date(play_date):
            return (
                jsonify(
                    {
                        "error": "Validation failed",
                        "details": {"date": "Valid YYYY-MM-DD date is required"},
                    }
                ),
                400,
            )

        rows = conn.execute(
            "SELECT start_hour, hours FROM bookings "
            "WHERE court_id = ? AND play_date = ? AND status = 'booked'",
            (court_id, play_date),
        ).fetchall()

        booked_hours = set()
        for row in rows:
            for hr in range(row["start_hour"], row["start_hour"] + row["hours"]):
                booked_hours.add(hr)

        slots = [
            {"hour": hr, "available": hr not in booked_hours}
            for hr in range(pricing.OPEN_HOUR, pricing.CLOSE_HOUR)
        ]
        return jsonify({"court_id": court_id, "date": play_date, "slots": slots}), 200
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.get("/api/quote")
def get_quote():
    details = {}

    raw_court_id = request.args.get("court_id")
    raw_date = request.args.get("date", "")
    raw_selected_hours = request.args.get("selected_hours")
    raw_start_hour = request.args.get("start_hour")
    raw_hours = request.args.get("hours")

    court_id = None
    try:
        court_id = parse_int_arg(raw_court_id)
        if court_id <= 0:
            details["court_id"] = "court_id must be a positive integer"
    except ValueError:
        details["court_id"] = "court_id must be a positive integer"

    if not is_valid_date(raw_date):
        details["date"] = "Valid YYYY-MM-DD date is required"

    selected_hours = None
    if raw_selected_hours is not None:
        try:
            selected_hours = [parse_int_arg(hour) for hour in raw_selected_hours.split(",")]
            if (
                not selected_hours
                or len(selected_hours) > pricing.MAX_HOURS
                or len(set(selected_hours)) != len(selected_hours)
            ):
                details["selected_hours"] = (
                    f"Select 1 to {pricing.MAX_HOURS} unique hours"
                )
            elif any(
                hour < pricing.OPEN_HOUR or hour >= pricing.CLOSE_HOUR
                for hour in selected_hours
            ):
                details["selected_hours"] = (
                    f"Hours must be between {pricing.OPEN_HOUR} and {pricing.CLOSE_HOUR - 1}"
                )
            else:
                selected_hours.sort()
        except ValueError:
            details["selected_hours"] = "selected_hours must be comma-separated integers"
    else:
        start_hour = None
        try:
            start_hour = parse_int_arg(raw_start_hour)
            if start_hour < pricing.OPEN_HOUR or start_hour >= pricing.CLOSE_HOUR:
                details["start_hour"] = f"start_hour must be between {pricing.OPEN_HOUR} and {pricing.CLOSE_HOUR - 1}"
        except ValueError:
            details["start_hour"] = "start_hour must be an integer"

        hours = None
        try:
            hours = parse_int_arg(raw_hours)
            if hours < 1 or hours > pricing.MAX_HOURS:
                details["hours"] = f"hours must be between 1 and {pricing.MAX_HOURS}"
        except ValueError:
            details["hours"] = "hours must be an integer"

        if "start_hour" not in details and "hours" not in details:
            slot_msg = pricing.check_slot(start_hour, hours)
            if slot_msg:
                details["slot"] = slot_msg

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    conn = get_db()
    try:
        court = conn.execute(
            "SELECT id, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        if selected_hours is not None:
            quote_data = pricing.quote_selected(
                court["price_per_hour"], raw_date, selected_hours
            )
        else:
            quote_data = pricing.quote(court["price_per_hour"], raw_date, start_hour, hours)
        return (
            jsonify(
                {
                    "court_id": court_id,
                    "date": raw_date,
                    **(
                        {"selected_hours": selected_hours, "hours": len(selected_hours)}
                        if selected_hours is not None
                        else {"start_hour": start_hour, "hours": hours}
                    ),
                    **quote_data,
                }
            ),
            200,
        )
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.post("/api/auth/register")
def register():
    data, err_resp = parse_json_body()
    if err_resp:
        return err_resp

    raw_name = data.get("name")
    raw_email = data.get("email")
    raw_password = data.get("password")

    details = {}
    name = raw_name.strip() if isinstance(raw_name, str) else ""
    if not (2 <= len(name) <= 60):
        details["name"] = "Name must be 2 to 60 characters"

    email = raw_email.strip().lower() if isinstance(raw_email, str) else ""
    if not EMAIL_RE.match(email):
        details["email"] = "Valid email is required"

    password = raw_password if isinstance(raw_password, str) else ""
    if (
        len(password) < 8
        or not any(ch.isalpha() for ch in password)
        or not any(ch.isdigit() for ch in password)
    ):
        details["password"] = "Password must be at least 8 characters with a letter and a digit"

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if existing is not None:
            return jsonify({"error": "Email already registered"}), 409

        try:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'customer')",
                (name, email, generate_password_hash(password)),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            return jsonify({"error": "Email already registered"}), 409
        user_id = cursor.lastrowid
    finally:
        conn.close()

    return (
        jsonify(
            {
                "user": {
                    "id": user_id,
                    "name": name,
                    "email": email,
                    "role": "customer",
                }
            }
        ),
        201,
    )


@app.post("/api/auth/login")
def login():
    data, err_resp = parse_json_body()
    if err_resp:
        return err_resp

    raw_email = data.get("email")
    raw_password = data.get("password")

    if not isinstance(raw_email, str) or not isinstance(raw_password, str):
        details = {}
        if not isinstance(raw_email, str):
            details["email"] = "Email is required"
        if not isinstance(raw_password, str):
            details["password"] = "Password is required"
        return jsonify({"error": "Validation failed", "details": details}), 400

    email = raw_email.strip().lower()
    conn = get_db()
    try:
        user = conn.execute(
            "SELECT id, name, email, password_hash, role FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()

    if user is None or not check_password_hash(user["password_hash"], raw_password):
        return jsonify({"error": "Invalid email or password"}), 401

    session.clear()
    session["user_id"] = user["id"]

    return (
        jsonify(
            {
                "user": {
                    "id": user["id"],
                    "name": user["name"],
                    "email": user["email"],
                    "role": user["role"],
                }
            }
        ),
        200,
    )


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({"status": "logged out"}), 200


@app.get("/api/auth/me")
@login_required
def auth_me():
    return jsonify({"user": g.current_user}), 200


# AI-assisted (Gemini), checked by me
@app.post("/api/bookings")
@login_required
def create_booking():
    data, err_resp = parse_json_body()
    if err_resp:
        return err_resp

    court_id = data.get("court_id")
    play_date = data.get("date")
    start_hour = data.get("start_hour")
    hours = data.get("hours")

    details = {}
    if not is_strict_int(court_id) or court_id <= 0:
        details["court_id"] = "court_id must be a positive integer"

    if not is_valid_date(play_date):
        details["date"] = "Valid YYYY-MM-DD date is required"

    if not is_strict_int(start_hour) or not (pricing.OPEN_HOUR <= start_hour < pricing.CLOSE_HOUR):
        details["start_hour"] = f"start_hour must be an integer from {pricing.OPEN_HOUR} to {pricing.CLOSE_HOUR - 1}"

    if not is_strict_int(hours) or not (1 <= hours <= pricing.MAX_HOURS):
        details["hours"] = f"hours must be an integer from 1 to {pricing.MAX_HOURS}"

    if "start_hour" not in details and "hours" not in details:
        slot_msg = pricing.check_slot(start_hour, hours)
        if slot_msg:
            details["slot"] = slot_msg

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    conn = get_db()
    try:
        # Serialize clash check + insert to prevent double-booking under concurrent requests.
        conn.execute("BEGIN IMMEDIATE")
        court = conn.execute(
            "SELECT id, name, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            conn.rollback()
            return jsonify({"error": "Court not found"}), 404

        clash = conn.execute(
            "SELECT id FROM bookings "
            "WHERE court_id = ? AND play_date = ? AND status = 'booked' "
            "AND start_hour < ? AND (start_hour + hours) > ? LIMIT 1",
            (court_id, play_date, start_hour + hours, start_hour),
        ).fetchone()
        if clash is not None:
            conn.rollback()
            return jsonify({"error": "Slot already booked"}), 409

        # Always calculate price on the server; never trust client-submitted amount.
        amount = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)["total"]

        cursor = conn.execute(
            "INSERT INTO bookings (user_id, court_id, play_date, start_hour, hours, amount, status) "
            "VALUES (?, ?, ?, ?, ?, ?, 'booked')",
            (g.current_user["id"], court_id, play_date, start_hour, hours, amount),
        )
        conn.commit()
        booking_id = cursor.lastrowid
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()

    return (
        jsonify(
            {
                "id": booking_id,
                "user_id": g.current_user["id"],
                "court_id": court_id,
                "court_name": court["name"],
                "play_date": play_date,
                "start_hour": start_hour,
                "hours": hours,
                "amount": amount,
                "status": "booked",
            }
        ),
        201,
    )


@app.post("/api/bookings/batch")
@login_required
def create_batch_booking():
    data, err_resp = parse_json_body()
    if err_resp:
        return err_resp

    court_id = data.get("court_id")
    play_date = data.get("date")
    selected_hours = data.get("selected_hours")
    details = {}
    if not is_strict_int(court_id) or court_id <= 0:
        details["court_id"] = "court_id must be a positive integer"
    if not is_valid_date(play_date):
        details["date"] = "Valid YYYY-MM-DD date is required"
    if (
        not isinstance(selected_hours, list)
        or not 1 <= len(selected_hours) <= pricing.MAX_HOURS
        or any(not is_strict_int(hour) for hour in selected_hours)
    ):
        details["selected_hours"] = f"Select 1 to {pricing.MAX_HOURS} integer hours"
    elif len(set(selected_hours)) != len(selected_hours):
        details["selected_hours"] = "Selected hours must be unique"
    elif any(
        hour < pricing.OPEN_HOUR or hour >= pricing.CLOSE_HOUR
        for hour in selected_hours
    ):
        details["selected_hours"] = (
            f"Hours must be between {pricing.OPEN_HOUR} and {pricing.CLOSE_HOUR - 1}"
        )

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    selected_hours.sort()
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        court = conn.execute(
            "SELECT id, name, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            conn.rollback()
            return jsonify({"error": "Court not found"}), 404

        quote_data = pricing.quote_selected(
            court["price_per_hour"], play_date, selected_hours
        )
        bookings = []
        for line in quote_data["lines"]:
            clash = conn.execute(
                "SELECT id FROM bookings "
                "WHERE court_id = ? AND play_date = ? AND status = 'booked' "
                "AND start_hour <= ? AND (start_hour + hours) > ? LIMIT 1",
                (court_id, play_date, line["hour"], line["hour"]),
            ).fetchone()
            if clash is not None:
                conn.rollback()
                return jsonify({"error": "Slot already booked"}), 409

            cursor = conn.execute(
                "INSERT INTO bookings (user_id, court_id, play_date, start_hour, hours, amount, status) "
                "VALUES (?, ?, ?, ?, 1, ?, 'booked')",
                (
                    g.current_user["id"],
                    court_id,
                    play_date,
                    line["hour"],
                    line["amount"],
                ),
            )
            bookings.append(
                {
                    "id": cursor.lastrowid,
                    "user_id": g.current_user["id"],
                    "court_id": court_id,
                    "court_name": court["name"],
                    "play_date": play_date,
                    "start_hour": line["hour"],
                    "hours": 1,
                    "amount": line["amount"],
                    "status": "booked",
                }
            )

        conn.commit()
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()

    return (
        jsonify(
            {
                "bookings": bookings,
                "selected_hours": selected_hours,
                "subtotal": quote_data["subtotal"],
                "gst": quote_data["gst"],
                "total": quote_data["total"],
            }
        ),
        201,
    )


@app.get("/api/bookings/mine")
@login_required
def my_bookings():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, "
            "b.play_date, b.start_hour, b.hours, b.amount, b.status "
            "FROM bookings b "
            "JOIN courts c ON b.court_id = c.id "
            "WHERE b.user_id = ? "
            "ORDER BY b.play_date ASC, b.start_hour ASC",
            (g.current_user["id"],),
        ).fetchall()
        bookings = [dict(row) for row in rows]
        return jsonify({"count": len(bookings), "bookings": bookings}), 200
    finally:
        conn.close()


@app.post("/api/bookings/<int:booking_id>/cancel")
@login_required
def cancel_booking(booking_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, "
            "b.play_date, b.start_hour, b.hours, b.amount, b.status "
            "FROM bookings b "
            "JOIN courts c ON b.court_id = c.id "
            "WHERE b.id = ?",
            (booking_id,),
        ).fetchone()
        if row is None:
            conn.rollback()
            return jsonify({"error": "Booking not found"}), 404

        if row["user_id"] != g.current_user["id"] and g.current_user["role"] != "staff":
            conn.rollback()
            return jsonify({"error": "Not your booking"}), 403

        if row["status"] == "cancelled":
            conn.rollback()
            return jsonify({"error": "Booking already cancelled"}), 409

        conn.execute(
            "UPDATE bookings SET status = 'cancelled' WHERE id = ?",
            (booking_id,),
        )
        conn.commit()
        booking = dict(row)
        booking["status"] = "cancelled"
        return jsonify(booking), 200
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


@app.get("/api/admin/bookings")
@staff_required
def admin_bookings():
    play_date = request.args.get("date", "")
    if not is_valid_date(play_date):
        return (
            jsonify(
                {
                    "error": "Validation failed",
                    "details": {"date": "Valid YYYY-MM-DD date is required"},
                }
            ),
            400,
        )

    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT b.id, b.user_id, u.name AS customer_name, b.court_id, c.name AS court_name, "
            "b.play_date, b.start_hour, b.hours, b.amount, b.status "
            "FROM bookings b "
            "JOIN users u ON b.user_id = u.id "
            "JOIN courts c ON b.court_id = c.id "
            "WHERE b.play_date = ? "
            "ORDER BY b.court_id ASC, b.start_hour ASC",
            (play_date,),
        ).fetchall()
        bookings = [dict(row) for row in rows]
        return jsonify({"count": len(bookings), "date": play_date, "bookings": bookings}), 200
    finally:
        conn.close()


@app.get("/api/admin/bookings/all")
@staff_required
def admin_all_bookings():
    status_filter = request.args.get("status", "").strip().lower()
    date_filter = request.args.get("date", "").strip()

    details = {}
    if status_filter and status_filter not in ("booked", "cancelled"):
        details["status"] = "status must be 'booked' or 'cancelled'"
    if date_filter and not is_valid_date(date_filter):
        details["date"] = "Valid YYYY-MM-DD date is required"
    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    clauses = []
    params = []
    if status_filter:
        clauses.append("b.status = ?")
        params.append(status_filter)
    if date_filter:
        clauses.append("b.play_date = ?")
        params.append(date_filter)

    where_sql = ("WHERE " + " AND ".join(clauses) + " ") if clauses else ""

    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT b.id, b.user_id, u.name AS customer_name, u.email AS customer_email, "
            "b.court_id, c.name AS court_name, b.play_date, b.start_hour, b.hours, b.amount, b.status "
            "FROM bookings b "
            "JOIN users u ON b.user_id = u.id "
            "JOIN courts c ON b.court_id = c.id "
            + where_sql
            + "ORDER BY b.play_date DESC, b.start_hour ASC, b.id DESC",
            tuple(params),
        ).fetchall()
        bookings = [dict(row) for row in rows]
        booked_count = sum(1 for item in bookings if item["status"] == "booked")
        cancelled_count = sum(1 for item in bookings if item["status"] == "cancelled")
        return (
            jsonify(
                {
                    "count": len(bookings),
                    "booked_count": booked_count,
                    "cancelled_count": cancelled_count,
                    "bookings": bookings,
                }
            ),
            200,
        )
    finally:
        conn.close()


db_path = _resolve_db_path()
if not os.path.exists(db_path) or os.path.getsize(db_path) == 0:
    init_db()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
