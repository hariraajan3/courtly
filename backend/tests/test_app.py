import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ["DATABASE_PATH"] = os.path.join(BACKEND_DIR, "test_arena.db")   # tests use their own database
import pytest

import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()   # fresh tables + seed data for every test
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


def test_quote_6pm_weekday_peak():
    assert pricing.is_peak(18) is True
    q = pricing.quote(400, "2026-12-14", 18, 1)
    assert q["lines"][0]["rate"] == 500
    assert q["total"] == 590


def test_9pm_one_hour_slot_allowed(client):
    assert pricing.check_slot(21, 1) is None
    assert pricing.check_slot(20, 3) == "Arena closes at 22:00"
    resp = client.get("/api/quote?court_id=4&date=2026-12-15&start_hour=21&hours=1")
    assert resp.status_code == 200
    assert resp.get_json()["total"] == 590


def test_gst_half_rounds_up(client):
    resp = client.get("/api/quote?court_id=5&date=2026-12-14&start_hour=19&hours=1")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["subtotal"] == 375
    assert data["gst"] == 68
    assert data["total"] == 443


def test_quote_weekend_peak_and_transition(client):
    weekend = client.get("/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2")
    assert weekend.status_code == 200
    w_data = weekend.get_json()
    assert [line["rate"] for line in w_data["lines"]] == [1600, 1600]
    assert w_data["subtotal"] == 3200
    assert w_data["gst"] == 576
    assert w_data["total"] == 3776

    transition = client.get("/api/quote?court_id=4&date=2026-12-14&start_hour=17&hours=2")
    assert transition.status_code == 200
    t_data = transition.get_json()
    assert [line["rate"] for line in t_data["lines"]] == [400, 500]
    assert t_data["total"] == 1062

    closing = client.get("/api/quote?court_id=3&date=2026-12-14&start_hour=20&hours=3")
    assert closing.status_code == 400
    assert closing.get_json()["details"]["slot"] == "Arena closes at 22:00"


def test_quote_selected_nonconsecutive_hours(client):
    response = client.get(
        "/api/quote?court_id=3&date=2026-12-14&selected_hours=7,18,20"
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["selected_hours"] == [7, 18, 20]
    assert [line["hour"] for line in data["lines"]] == [7, 18, 20]
    assert data["subtotal"] == 1400
    assert data["gst"] == 252
    assert data["total"] == 1652



def test_courts_and_json_errors(client):
    all_courts = client.get("/api/courts")
    assert all_courts.status_code == 200
    assert all_courts.get_json()["count"] == 5

    badminton = client.get("/api/courts?sport=badminton")
    assert badminton.status_code == 200
    assert badminton.get_json()["count"] == 2

    inactive = client.get("/api/courts/6")
    assert inactive.status_code == 404
    assert inactive.get_json() == {"error": "Court not found"}

    not_found = client.get("/api/nothing")
    assert not_found.status_code == 404
    assert not_found.get_json() == {"error": "Not found"}

    method_err = client.delete("/api/courts")
    assert method_err.status_code == 405
    assert method_err.get_json() == {"error": "Method not allowed"}


def test_slots_multi_hour_cancelled_and_bad_date(client):
    r1 = client.get("/api/courts/1/slots?date=2026-12-12")
    assert r1.status_code == 200
    slots1 = r1.get_json()["slots"]
    assert len(slots1) == 16
    unavailable = [s["hour"] for s in slots1 if not s["available"]]
    assert unavailable == [18, 19, 20]

    r2 = client.get("/api/courts/2/slots?date=2026-12-13")
    assert r2.status_code == 200
    assert all(s["available"] for s in r2.get_json()["slots"])

    bad_date = client.get("/api/courts/1/slots?date=2026-02-30")
    assert bad_date.status_code == 400
    assert "date" in bad_date.get_json()["details"]


def test_register_validation_conflict_and_role_ignored(client):
    bad = client.post(
        "/api/auth/register",
        json={"name": "K", "email": "bad", "password": "short"},
    )
    assert bad.status_code == 400
    assert set(bad.get_json()["details"].keys()) == {"name", "email", "password"}

    ok = client.post(
        "/api/auth/register",
        json={
            "name": "Priya S",
            "email": "PRIYA@Example.com",
            "password": "Password1",
            "role": "staff",
        },
    )
    assert ok.status_code == 201
    user = ok.get_json()["user"]
    assert user["email"] == "priya@example.com"
    assert user["role"] == "customer"
    assert "password_hash" not in user

    dup = client.post(
        "/api/auth/register",
        json={"name": "Priya Two", "email": "priya@example.com", "password": "Password1"},
    )
    assert dup.status_code == 409
    assert dup.get_json() == {"error": "Email already registered"}


def test_login_same_error_and_cookie_flags(client):
    wrong_pw = login(client, "arun@example.com", "wrong")
    wrong_email = login(client, "nobody@example.com", "Arun@2026")
    assert wrong_pw.status_code == 401
    assert wrong_email.status_code == 401
    assert wrong_pw.get_json() == wrong_email.get_json() == {
        "error": "Invalid email or password"
    }

    ok = login(client, "arun@example.com", "Arun@2026")
    assert ok.status_code == 200
    cookie = ok.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_booking_ignores_client_amount_and_detects_clash(client):
    unauth = client.post(
        "/api/bookings",
        json={"court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 2},
    )
    assert unauth.status_code == 401

    login(client, "arun@example.com", "Arun@2026")
    bad_types = client.post(
        "/api/bookings",
        json={"court_id": "1", "date": "12-12-2026", "start_hour": 5, "hours": 4},
    )
    assert bad_types.status_code == 400
    assert set(bad_types.get_json()["details"].keys()) == {
        "court_id",
        "date",
        "start_hour",
        "hours",
    }

    created = client.post(
        "/api/bookings",
        json={
            "court_id": 1,
            "date": "2026-12-12",
            "start_hour": 16,
            "hours": 2,
            "amount": 1,
        },
    )
    assert created.status_code == 201
    assert created.get_json()["amount"] == 3068

    clash = client.post(
        "/api/bookings",
        json={"court_id": 1, "date": "2026-12-12", "start_hour": 17, "hours": 1},
    )
    assert clash.status_code == 409
    assert clash.get_json() == {"error": "Slot already booked"}


def test_admin_bookings_staff_only_and_staff_cancel(client):
    login(client, "arun@example.com", "Arun@2026")
    forbidden = client.get("/api/admin/bookings?date=2026-12-12")
    assert forbidden.status_code == 403
    assert forbidden.get_json() == {"error": "Staff only"}

    already_cancelled = client.post("/api/bookings/8/cancel")
    assert already_cancelled.status_code == 409

    login(client, "nandhini@aadukalam.in", "Staff@2026")
    admin_ok = client.get("/api/admin/bookings?date=2026-12-12")
    assert admin_ok.status_code == 200
    bookings = admin_ok.get_json()["bookings"]
    assert len(bookings) == 4
    assert "customer_name" in bookings[0]

    staff_cancel = client.post("/api/bookings/3/cancel")
    assert staff_cancel.status_code == 200
    assert staff_cancel.get_json()["status"] == "cancelled"


def test_admin_all_bookings_with_status_filters(client):
    login(client, "arun@example.com", "Arun@2026")
    assert client.get("/api/admin/bookings/all").status_code == 403

    login(client, "nandhini@aadukalam.in", "Staff@2026")
    all_resp = client.get("/api/admin/bookings/all")
    assert all_resp.status_code == 200
    data = all_resp.get_json()
    assert data["count"] == 8
    assert data["booked_count"] == 6
    assert data["cancelled_count"] == 2
    assert "customer_name" in data["bookings"][0]
    assert "customer_email" in data["bookings"][0]

    booked_resp = client.get("/api/admin/bookings/all?status=booked")
    assert booked_resp.status_code == 200
    assert booked_resp.get_json()["count"] == 6

    cancelled_resp = client.get("/api/admin/bookings/all?status=cancelled")
    assert cancelled_resp.status_code == 200
    assert cancelled_resp.get_json()["count"] == 2

    bad_status = client.get("/api/admin/bookings/all?status=invalid")
    assert bad_status.status_code == 400


def test_quote_rejects_underscore_int_literals(client):
    resp = client.get("/api/quote?court_id=1&date=2026-12-14&start_hour=1_8&hours=1")
    assert resp.status_code == 400
    assert "start_hour" in resp.get_json()["details"]


def test_root_health_and_cors_headers(client):
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    root_data = root_resp.get_json()
    assert root_data["status"] == "ok"
    assert root_data["health"] == "/api/health"

    # Backend does not serve frontend HTML pages
    page_resp = client.get("/book")
    assert page_resp.status_code == 404
    assert page_resp.get_json() == {"error": "Not found"}

    # CORS preflight and credentialed requests from decoupled frontend origin
    origin = "http://127.0.0.1:5500"
    preflight = client.options("/api/courts", headers={"Origin": origin})
    assert preflight.status_code == 204
    assert preflight.headers.get("Access-Control-Allow-Origin") == origin
    assert preflight.headers.get("Access-Control-Allow-Credentials") == "true"

    courts = client.get("/api/courts", headers={"Origin": origin})
    assert courts.status_code == 200
    assert courts.headers.get("Access-Control-Allow-Origin") == origin
    assert courts.headers.get("Access-Control-Allow-Credentials") == "true"
