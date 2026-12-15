"""Start page, login, registration and log out."""
from flask import Blueprint, abort, redirect, render_template, request, session, url_for

from .. import db
from ..helpers import ROLES, bad, f, notify, zone_list
from ..messages import say
from ..validation import to_int, validate_account

bp = Blueprint("auth", __name__)
VEHICLES = ["Motorcycle", "Bicycle", "Car", "Scooter"]


@bp.route("/")
def start():
    if session.get("role"):
        return redirect(url_for(f"{session['role']}.home"))
    return render_template("start.html", zones=zone_list())


@bp.route("/login/<role>", methods=["GET", "POST"])
def login(role):
    if role not in ROLES:
        abort(404)
    if request.method == "POST":
        username, password = f("username"), request.form.get("password", "")
        if not username or not password:
            bad("Your username or password is missing.", "Fill in both boxes, then log in.")
            return render_template("auth_login.html", r=role, R=ROLES[role], username=username or "")
        ok = db.scalar(f"SELECT dbo.{ROLES[role]['login_fn']}(?, ?)", username, password)
        if not ok:
            bad("Wrong username or password.",
                f"Check both and try again. Make sure you chose the {ROLES[role]['label']} door "
                "and that your account is active.")
            return render_template("auth_login.html", r=role, R=ROLES[role], username=username)
        user_id = db.scalar("SELECT dbo.h_GetUserId(?)", username)
        session.clear()
        session.update(uid=user_id, role=role, username=username,
                       name=db.scalar("SELECT dbo.t98_UserName(?)", user_id))
        return redirect(url_for(f"{role}.home"))
    return render_template("auth_login.html", r=role, R=ROLES[role],
                           username=request.args.get("username", ""))


@bp.route("/register/<role>", methods=["GET", "POST"])
def register(role):
    if role not in ROLES or not ROLES[role]["register"]:
        abort(404)
    if request.method == "POST":
        err = validate_account(request.form)
        if not err and role == "rider":
            if not (f("vehicle_type") and f("plate_no") and f("license_no") and to_int(f("zone_id"))):
                err = ("Your vehicle, plate number, licence number and zone are required.", "Fill them in to ride with us.")
        if err:
            bad(*err)
            return render_template("auth_register.html", r=role, R=ROLES[role], zones=zone_list(),
                                   vehicles=VEHICLES, form=request.form)
        params = dict(first_name=f("first_name"), middle_name=f("middle_name"), last_name=f("last_name"),
                      username=f("username"), password=request.form["password"], email=f("email"),
                      phone=f("phone"), dob=f("dob"))
        if role == "rider":
            params.update(vehicle_type=f("vehicle_type"), plate_no=f("plate_no"),
                          license_no=f("license_no"), zone_id=to_int(f("zone_id")))
        rc = db.call(ROLES[role]["register"], **params)
        msg = say("Rider_Register" if role == "rider" else "Register", rc,
                  name=params["first_name"], role=ROLES[role]["label"].lower())
        notify(msg)
        if rc == 0:
            return redirect(url_for("auth.login", role=role, username=params["username"]))
        return render_template("auth_register.html", r=role, R=ROLES[role], zones=zone_list(),
                               vehicles=VEHICLES, form=request.form)
    return render_template("auth_register.html", r=role, R=ROLES[role], zones=zone_list(), vehicles=VEHICLES, form={})


@bp.route("/logout", methods=["POST"])
def logout():
    name = session.get("name")
    session.clear()
    notify({"kind": "ok", "title": f"Signed out. See you soon{', ' + name.split()[0] if name else ''}.", "fix": ""})
    return redirect(url_for("auth.start"))
