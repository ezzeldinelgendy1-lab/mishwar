"""Small helpers shared by the pages: messages, form values, access guards."""
from datetime import date, timedelta
from functools import wraps

from flask import flash, g, redirect, request, session, url_for

from . import db
from .validation import to_date

ROLES = {
    "customer": {"label": "Customer", "login_fn": "CustomerLoginValidation", "register": "Customer_Register"},
    "partner": {"label": "Partner", "login_fn": "PartnerLoginValidation", "register": "Partner_Register"},
    "rider": {"label": "Rider", "login_fn": "RiderLoginValidation", "register": "Rider_Register"},
    "admin": {"label": "Admin", "login_fn": "AdminLoginValidation", "register": None},
}


def notify(result):
    flash(result, "msg")


def bad(title, fix=""):
    notify({"kind": "bad", "title": title, "fix": fix})


def f(name):
    """A trimmed form value, or None when empty (so the procedure receives NULL)."""
    v = request.form.get(name, "")
    v = v.strip() if isinstance(v, str) else v
    return v or None


def is_local_path(target):
    """True only for a path on this site, so a crafted ?next= cannot send people elsewhere."""
    return bool(target) and target.startswith("/") and target[1:2] not in ("/", "\\") \
        and not any(ord(c) < 32 for c in target)


def go_back(default):
    nxt = request.form.get("next") or request.args.get("next")
    return redirect(nxt if is_local_path(nxt) else default)


def date_range(default_days=120):
    """from / to dates for report pages (defaults cover the seeded orders)."""
    first = db.scalar("SELECT MIN(order_day) FROM t98_OrderDays")
    d_to = to_date(request.args.get("to")) or date.today()
    d_from = to_date(request.args.get("from")) or first or (d_to - timedelta(days=default_days))
    return d_from, d_to


def uid():
    return session.get("uid")


def need(role):
    """Pages of a user type open only for a signed-in user of that type."""
    def deco(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if session.get("role") != role:
                bad(f"Please sign in as a {ROLES[role]['label'].lower()} to open that page.", "Log in below to continue.")
                return redirect(url_for("auth.login", role=role))
            return view(*args, **kwargs)
        return wrapper
    return deco


def admin_profile():
    if "admin" not in g:
        g.admin = db.row("SELECT * FROM dbo.h_AdminProfile(?)", uid())
    return g.admin


def is_super():
    p = admin_profile()
    return bool(p and p["role"] == "Super Admin")


def need_super(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not is_super():
            bad("Only a Super Admin can open that page.", "Your account is a Zone Admin.")
            return redirect(url_for("admin.home"))
        return view(*args, **kwargs)
    return wrapper


def zone_list():
    return db.rows("SELECT * FROM h_ZoneList ORDER BY zone_name")
