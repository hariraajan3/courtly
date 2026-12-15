import os
import sys
from concurrent.futures import ThreadPoolExecutor

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ["DATABASE_PATH"] = os.path.join(BACKEND_DIR, "test_arena.db")
import pytest

import app as arena


@pytest.fixture
def client():
    arena.init_db()
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_customer_full_booking_journey(client):
    # 1. Register a new customer
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Meera K",
            "email": "meera@example.com",
            "password": "Password1",
        },
    )
    assert reg.status_code == 201
    assert reg.get_json()["user"]["role"] == "customer"

    # 2. Registration creates an account but requires a separate login
    me_before_login = client.get("/api/auth/me")
    assert me_before_login.status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"email": "meera@example.com", "password": "Password1"},
    )
    assert login.status_code == 200

    # 3. Verify /api/auth/me reflects logged-in user
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "meera@example.com"

    # 4. Check available slots for Badminton Court 1 on 2026-12-16
    slots_before = client.get("/api/courts/3/slots?date=2026-12-16")
    assert slots_before.status_code == 200
    slot_map_before = {s["hour"]: s["available"] for s in slots_before.get_json()["slots"]}
    assert slot_map_before[10] is True
    assert slot_map_before[11] is True

    # 5. Book 10 AM for 2 hours
    book = client.post(
        "/api/bookings",
        json={"court_id": 3, "date": "2026-12-16", "start_hour": 10, "hours": 2},
    )
    assert book.status_code == 201
    booking_id = book.get_json()["id"]
    assert book.get_json()["amount"] == 944

    # 6. Confirm 10 AM and 11 AM are now unavailable
    slots_after = client.get("/api/courts/3/slots?date=2026-12-16")
    slot_map_after = {s["hour"]: s["available"] for s in slots_after.get_json()["slots"]}
    assert slot_map_after[10] is False
    assert slot_map_after[11] is False

    # 7. Check /api/bookings/mine includes the new booking
    mine = client.get("/api/bookings/mine")
    assert mine.status_code == 200
    mine_ids = [b["id"] for b in mine.get_json()["bookings"]]
    assert booking_id in mine_ids

    # 8. Cancel the booking
    cancel = client.post(f"/api/bookings/{booking_id}/cancel")
    assert cancel.status_code == 200
    assert cancel.get_json()["status"] == "cancelled"

    # 9. Confirm 10 AM and 11 AM are free again
    slots_freed = client.get("/api/courts/3/slots?date=2026-12-16")
    slot_map_freed = {s["hour"]: s["available"] for s in slots_freed.get_json()["slots"]}
    assert slot_map_freed[10] is True
    assert slot_map_freed[11] is True

    # 10. Logout and confirm /api/bookings/mine returns 401
    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    mine_after_logout = client.get("/api/bookings/mine")
    assert mine_after_logout.status_code == 401


def test_customer_cannot_cancel_another_customers_booking(client):
    # Log in as Arun (user_id 2); booking 3 belongs to Farhan (user_id 4)
    login = client.post(
        "/api/auth/login",
        json={"email": "arun@example.com", "password": "Arun@2026"},
    )
    assert login.status_code == 200

    resp = client.post("/api/bookings/3/cancel")
    assert resp.status_code == 403
    assert resp.get_json() == {"error": "Not your booking"}


def test_adjacent_bookings_are_allowed(client):
    login(client, "arun@example.com", "Arun@2026")

    first = client.post(
        "/api/bookings",
        json={"court_id": 3, "date": "2027-01-20", "start_hour": 10, "hours": 1},
    )
    adjacent = client.post(
        "/api/bookings",
        json={"court_id": 3, "date": "2027-01-20", "start_hour": 11, "hours": 1},
    )

    assert first.status_code == 201
    assert adjacent.status_code == 201


def test_concurrent_booking_requests_prevent_double_booking(client):
    payload = {
        "court_id": 4,
        "date": "2027-01-21",
        "start_hour": 10,
        "hours": 1,
    }

    def book_as(email, password):
        with arena.app.test_client() as concurrent_client:
            login(concurrent_client, email, password)
            response = concurrent_client.post("/api/bookings", json=payload)
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda credentials: book_as(*credentials),
                [
                    ("arun@example.com", "Arun@2026"),
                    ("divya@example.com", "Divya@2026"),
                ],
            )
        )

    assert sorted(results) == [201, 409]
