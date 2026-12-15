"""Mishwar: a local delivery marketplace on Flask and SQL Server.

    db.py          talks to SQL Server (call a procedure, read a view or function)
    messages.py    turns a procedure's return code into a message a person can act on
    validation.py  checks form input before the database is called
    logic.py       arrival estimate and zone ranking
    routes/        the pages, one module per kind of user
"""
from datetime import date, datetime

from flask import Flask, get_flashed_messages, render_template, session
from flask_wtf.csrf import CSRFError, CSRFProtect

from . import config, db
from .filters import FILTERS, zone_color
from .helpers import admin_profile, is_super, uid
from .routes import BLUEPRINTS

csrf = CSRFProtect()

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; "
        "img-src 'self' data:; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
}


def create_app(**overrides):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=config.SECRET_KEY,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.HTTPS_ONLY,
    )
    app.config.update(overrides)

    csrf.init_app(app)
    app.teardown_appcontext(db.close)
    app.jinja_env.filters.update(FILTERS)
    for bp in BLUEPRINTS:
        app.register_blueprint(bp)

    app.context_processor(page_context)
    app.after_request(add_security_headers)
    app.register_error_handler(404, not_found)
    app.register_error_handler(500, server_error)
    app.register_error_handler(CSRFError, stale_form)
    return app


def page_context():
    """What every page needs: who is signed in, today's date, messages, the cart count."""
    role = session.get("role")
    ctx = {"role": role, "display_name": session.get("name"), "today": date.today(),
           "now": datetime.now(), "zone_color": zone_color}
    if role == "admin":
        ctx["is_super"] = is_super()
        ctx["admin"] = admin_profile()
    if role == "customer":
        ctx["cprofile"] = db.row("SELECT * FROM dbo.h_CustomerProfile(?)", uid())
        cart_id = db.scalar("SELECT dbo.h_MyActiveCart(?)", uid())
        ctx["cart_count"] = (db.scalar("SELECT ISNULL(SUM(quantity),0) FROM dbo.h_CartItems(?)", cart_id)
                             if cart_id else 0)
    ctx["messages"] = get_flashed_messages(category_filter=["msg"])
    return ctx


def add_security_headers(response):
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    return response


def not_found(_error):
    return render_template("error.html", title="We couldn't find that page.",
                           text="Use the menu to get back to where you were."), 404


def server_error(_error):
    return render_template("error.html", title="Something went wrong on our side.",
                           text="Go back, check whether your last action went through, then try again."), 500


def stale_form(_error):
    return render_template("error.html", title="This form has expired.",
                           text="Nothing was changed. Go back, refresh the page and send it again."), 400
