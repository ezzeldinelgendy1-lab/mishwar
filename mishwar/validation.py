"""Checks on form input, made before the database is called."""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

PHONE_RE = re.compile(r"^\d{11}$")
CARD_RE = re.compile(r"^\d{16}$")


def to_int(v):
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def to_dec(v):
    try:
        return Decimal(str(v)) if v not in (None, "") else None
    except (InvalidOperation, ValueError):
        return None


def to_date(v):
    try:
        return date.fromisoformat(v) if v else None
    except ValueError:
        return None


def validate_account(form):
    for key, label in (("first_name", "first name"), ("last_name", "last name"), ("username", "username"),
                       ("password", "password"), ("email", "email")):
        if not form.get(key, "").strip():
            return f"Your {label} is missing.", "Fill in every field marked as required."
    if form.get("password") != form.get("password2"):
        return "The two passwords don't match.", "Type the same password in both boxes."
    if form.get("phone") and not PHONE_RE.match(form["phone"].strip()):
        return "The phone number must be exactly 11 digits.", "For example 01012345678."
    if form.get("dob") and (to_date(form["dob"]) is None or to_date(form["dob"]) > date.today()):
        return "The birth date can't be in the future.", "Pick a valid date."
    if "@" not in form.get("email", ""):
        return "The email address doesn't look right.", "Use the form name@example.com."
    return None
