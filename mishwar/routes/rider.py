"""Rider: shifts, active deliveries and performance."""
from flask import Blueprint, abort, redirect, render_template, request, url_for

from .. import db
from ..helpers import date_range, need, notify, uid
from ..messages import say

bp = Blueprint("rider", __name__, url_prefix="/rider")


@bp.route("")
@need("rider")
def home():
    me = db.row("SELECT * FROM dbo.h_RiderProfile(?)", uid())
    runs = db.rows("SELECT * FROM dbo.My_Active_Deliveries(?) ORDER BY CASE status WHEN 'Picked Up' THEN 0 ELSE 1 END, "
                   "assigned_at", uid())
    return render_template("rider/home.html", me=me, runs=runs)


@bp.route("/availability", methods=["POST"])
@need("rider")
def availability():
    on = 1 if request.form.get("is_available") == "1" else 0
    notify(say("Set_Rider_Availability", db.call("Set_Rider_Availability", rider_id=uid(), is_available=on),
               "on" if on else "off"))
    return redirect(url_for("rider.home"))


@bp.route("/deliveries/<int:did>/<step>", methods=["POST"])
@need("rider")
def step(did, step):
    run = db.row("SELECT * FROM dbo.My_Active_Deliveries(?) WHERE delivery_id = ?", uid(), did)
    proc = {"pickup": "Mark_Picked_Up", "deliver": "Mark_Delivered"}.get(step)
    if not proc:
        abort(404)
    if not run:
        notify(say(proc, -1))
    else:
        notify(say(proc, db.call(proc, delivery_id=did), business=run["business_name"], address=run["address_description"]))
    return redirect(url_for("rider.home"))


@bp.route("/performance")
@need("rider")
def performance():
    d_from, d_to = date_range()
    earn = db.row("SELECT * FROM dbo.My_Earnings(?, ?, ?)", uid(), d_from, d_to)
    rating = db.row("SELECT * FROM dbo.My_Rating_Summary(?)", uid())
    history = db.rows("SELECT * FROM dbo.My_Delivery_History(?, ?, ?) ORDER BY assigned_at DESC", uid(), d_from, d_to)
    times = [h["tracking_time"] for h in history if h["tracking_time"] is not None]
    speed = round(sum(times) / len(times), 1) if times else None
    zone_avg = None
    me = db.row("SELECT * FROM dbo.h_RiderProfile(?)", uid())
    if me:
        zone_avg = db.scalar("SELECT avg_tracking_time FROM ZoneDeliveryPerformance WHERE zone_name = ?", me["zone_name"])
    return render_template("rider/performance.html", earn=earn, rating=rating, history=history, speed=speed,
                           zone_avg=zone_avg, me=me, d_from=d_from, d_to=d_to)
