from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from mishwar.logic import estimate_arrival, rank_zones
from mishwar.messages import GENERIC, M, say
from mishwar.validation import to_date, to_dec, to_int, validate_account

NOW = datetime(2026, 1, 10, 12, 0)
ACCOUNT = {"first_name": "Nour", "last_name": "Ali", "username": "nour", "password": "x1", "password2": "x1",
           "email": "nour@example.com", "phone": "01012345678", "dob": "2000-01-01"}


def part(**changes):
    return {"status": "Assigned", "expected_delivery_time": 30, "assigned_at": NOW, "picked_up_at": None,
            "business_name": "Pizza Roma", **changes}


def zone(name, businesses, orders, commission, speed):
    return {"zone": name, "businesses": businesses, "orders": orders, "commission": Decimal(commission), "speed": speed}


# ---------------------------------------------------------------- arrival estimate
def test_assigned_order_uses_the_promised_time():
    assert estimate_arrival(part(), 10, NOW)["mins"] == 30


def test_picked_up_order_uses_the_zone_average():
    sub = part(status="Picked Up", picked_up_at=NOW - timedelta(minutes=5))
    assert estimate_arrival(sub, 20, NOW)["mins"] == 15


def test_late_order_is_flagged():
    sub = part(status="Picked Up", picked_up_at=NOW - timedelta(minutes=50))
    assert estimate_arrival(sub, 20, NOW)["late"]


def test_waiting_order_is_never_promised_sooner_than_one_ride():
    sub = part(assigned_at=NOW - timedelta(hours=2))
    assert estimate_arrival(sub, 12, NOW)["mins"] == 12


def test_delivered_order_has_no_estimate():
    assert estimate_arrival(part(status="Delivered"), 10, NOW) is None


# ---------------------------------------------------------------- zone ranking
def test_best_and_weakest_zone():
    best, worst = rank_zones([zone("A", 5, 50, "90", 12), zone("B", 2, 10, "20", 30), zone("C", 1, 4, "5", 41)])
    assert (best["zone"], worst["zone"]) == ("A", "C")


def test_no_weakest_zone_when_they_tie():
    assert rank_zones([zone("A", 1, 1, "1", 10), zone("B", 1, 1, "1", 10)])[1] is None


def test_zone_ranking_without_zones():
    assert rank_zones([]) == (None, None)


# ---------------------------------------------------------------- form input
def test_valid_account_passes():
    assert validate_account(ACCOUNT) is None


@pytest.mark.parametrize("change", [
    {"first_name": " "}, {"username": ""}, {"password2": "different"}, {"phone": "0101234567"},
    {"phone": "0101234567a"}, {"dob": "2999-01-01"}, {"email": "nour.example.com"},
])
def test_invalid_account_is_explained(change):
    title, fix = validate_account({**ACCOUNT, **change})
    assert title and fix


def test_converters_return_none_for_bad_input():
    assert to_int("abc") is None and to_dec("12,5x") is None and to_date("31/12/2026") is None
    assert (to_int("7"), to_dec("2.50"), to_date("2026-12-31")) == (7, Decimal("2.50"), date(2026, 12, 31))


# ---------------------------------------------------------------- messages
def test_every_failure_message_says_how_to_fix_it():
    missing = [(action, code) for action, table in M.items() for code, (_, fix) in table.items()
               if (code[0] if isinstance(code, tuple) else code) != 0 and not fix]
    assert missing == []
    assert all(fix for _, fix in GENERIC.values())


def test_message_depends_on_the_payment_method():
    assert "wallet" in say("Checkout_Cart", -7, "Wallet", total="90.00")["title"].lower()
    assert "card" in say("Checkout_Cart", -7, "Card")["title"].lower()


def test_unknown_code_never_shows_the_code():
    msg = say("Checkout_Cart", -99)
    assert msg["kind"] == "bad" and "99" not in msg["title"] + msg["fix"]
