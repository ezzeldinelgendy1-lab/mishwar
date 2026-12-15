"""Admin: approvals, accounts, vouchers, zones and platform insights."""
from datetime import date
from decimal import Decimal

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .. import db
from ..filters import day, money
from ..helpers import bad, date_range, f, go_back, is_super, need, need_super, notify, uid, zone_list
from ..logic import rank_zones
from ..messages import say
from ..validation import to_date, to_dec, to_int, validate_account

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("")
@need("admin")
def home():
    health = db.row("SELECT * FROM dbo.Platform_Health_Snapshot()")
    mismatches = db.rows("SELECT * FROM dbo.Reconcile_Order_Totals() ORDER BY order_id")
    pending = db.scalar("SELECT COUNT(*) FROM PendingBusinessApprovals")
    suspended = db.scalar("SELECT COUNT(*) FROM h_SuspendedBusinesses")
    blacklisted = db.scalar("SELECT COUNT(*) FROM h_BlacklistedCustomers")
    return render_template("admin/home.html", health=health, mismatches=mismatches,
                           pending=pending, suspended=suspended, blacklisted=blacklisted)


@bp.route("/approvals")
@need("admin")
def approvals():
    items = db.rows("SELECT * FROM PendingBusinessApprovals ORDER BY business_id")
    return render_template("admin/approvals.html", items=items)


@bp.route("/approvals/<int:bid>", methods=["POST"])
@need("admin")
def decide(bid):
    decision = request.form.get("decision")
    proc = {"approve": "Approve_Business", "reject": "Reject_Business"}.get(decision)
    if not proc:
        abort(400)
    name = db.scalar("SELECT business_name FROM allBusinessProfiles WHERE business_id = ?", bid)
    notify(say(proc, db.call(proc, business_id=bid, admin_id=uid()), business=name or "This business"))
    return go_back(url_for("admin.approvals"))


@bp.route("/businesses")
@need("admin")
def businesses():
    status, btype = request.args.get("status", ""), request.args.get("type", "")
    items = db.rows("SELECT * FROM allBusinessProfiles WHERE (? = '' OR status = ?) AND (? = '' OR business_type = ?) "
                    "ORDER BY status, business_name", status, status, btype, btype)
    reasons = {r["business_id"]: r["suspension_reason"] for r in db.rows("SELECT * FROM h_SuspendedBusinesses")}
    counts = {r["status"]: r["n"] for r in db.rows("SELECT status, COUNT(*) AS n FROM allBusinessProfiles GROUP BY status")}
    return render_template("admin/businesses.html", items=items, reasons=reasons, status=status, btype=btype,
                           counts=counts)


@bp.route("/businesses/<int:bid>/suspend", methods=["POST"])
@need("admin")
def suspend(bid):
    name = db.scalar("SELECT business_name FROM allBusinessProfiles WHERE business_id = ?", bid)
    if not f("reason"):
        notify(say("Suspend_Business", -1, business=name))
    else:
        notify(say("Suspend_Business", db.call("Suspend_Business", business_id=bid, admin_id=uid(), reason=f("reason")),
                   business=name))
    return go_back(url_for("admin.businesses"))


@bp.route("/businesses/<int:bid>/reinstate", methods=["POST"])
@need("admin")
@need_super
def reinstate(bid):
    name = db.scalar("SELECT business_name FROM allBusinessProfiles WHERE business_id = ?", bid)
    notify(say("Reinstate_Business", db.call("Reinstate_Business", business_id=bid, super_admin_id=uid()), business=name))
    return go_back(url_for("admin.businesses"))


@bp.route("/team")
@need("admin")
@need_super
def team():
    return render_template("admin/team.html", admins=db.rows("SELECT * FROM h_AdminList ORDER BY role DESC, admin_name"),
                           zones=zone_list(), form={})


@bp.route("/team/create", methods=["POST"])
@need("admin")
@need_super
def create():
    err = validate_account(request.form)
    role = f("role")
    zone_id = to_int(f("zone_id")) if role == "Zone Admin" else None
    if not err and role == "Zone Admin" and not zone_id:
        err = ("A Zone Admin needs a zone.", "Pick the zone this admin will manage.")
    if err:
        bad(*err)
        return render_template("admin/team.html", admins=db.rows("SELECT * FROM h_AdminList ORDER BY role DESC, admin_name"),
                               zones=zone_list(), form=request.form)
    rc = db.call("Create_Admin", first_name=f("first_name"), middle_name=f("middle_name"), last_name=f("last_name"),
                 username=f("username"), password=request.form["password"], email=f("email"), phone=f("phone"),
                 dob=f("dob"), role=role, zone_id=zone_id, super_admin_id=uid())
    notify(say("Create_Admin", rc, name=f"{f('first_name')} {f('last_name')}", role=role, username=f("username")))
    if rc != 0:
        return render_template("admin/team.html", admins=db.rows("SELECT * FROM h_AdminList ORDER BY role DESC, admin_name"),
                               zones=zone_list(), form=request.form)
    return redirect(url_for("admin.team"))


@bp.route("/team/assign", methods=["POST"])
@need("admin")
@need_super
def assign():
    admin_id, zone_id = to_int(f("admin_id")), to_int(f("zone_id"))
    who = db.scalar("SELECT admin_name FROM h_AdminList WHERE admin_id = ?", admin_id)
    zone = db.scalar("SELECT zone_name FROM h_ZoneList WHERE zone_id = ?", zone_id)
    notify(say("Assign_Admin_Zone", db.call("Assign_Admin_Zone", admin_id=admin_id, zone_id=zone_id, super_admin_id=uid()),
               name=who, zone=zone))
    return redirect(url_for("admin.team"))


@bp.route("/vouchers", methods=["GET", "POST"])
@need("admin")
def vouchers():
    if request.method == "POST":
        customer_id = to_int(f("customer_id"))
        cust = db.scalar("SELECT customer_name FROM h_CustomerList WHERE customer_id = ?", customer_id)
        amount = to_dec(f("amount"))
        if not customer_id or not f("promo_code") or amount is None or not to_date(f("expiry_date")):
            bad("Pick a customer and fill in the code, amount and expiry date.", "All four are required.")
        else:
            code = f("promo_code").upper()
            rc = db.call("Issue_Voucher", customer_id=customer_id, promo_code=code,
                         is_percentage=1 if f("kind") == "percent" else 0, amount=amount,
                         expiry_date=f("expiry_date"), admin_id=uid())
            notify(say("Issue_Voucher", rc, code=code, customer=cust, expiry=day(to_date(f("expiry_date")))))
        return redirect(url_for("admin.vouchers"))
    vouchers = db.rows("SELECT v.*, c.customer_name FROM ActiveVouchers v "
                       "LEFT JOIN h_CustomerList c ON c.customer_id = v.customer_id ORDER BY v.expiry_date, v.promo_code")
    customers = db.rows("SELECT * FROM h_CustomerList WHERE account_status = 'Active' ORDER BY customer_name")
    return render_template("admin/vouchers.html", vouchers=vouchers, customers=customers)


@bp.route("/customers")
@need("admin")
def customers():
    customers = db.rows("SELECT * FROM h_CustomerList ORDER BY customer_name")
    blacklisted = db.rows("SELECT * FROM h_BlacklistedCustomers ORDER BY customer_name")
    return render_template("admin/customers.html", customers=customers, blacklisted=blacklisted)


@bp.route("/customers/<int:cid>/blacklist", methods=["POST"])
@need("admin")
def blacklist(cid):
    cust = db.scalar("SELECT customer_name FROM h_CustomerList WHERE customer_id = ?", cid)
    if not f("reason"):
        notify(say("Blacklist_Customer", -1, customer=cust))
    else:
        notify(say("Blacklist_Customer", db.call("Blacklist_Customer", customer_id=cid, admin_id=uid(), reason=f("reason")),
                   customer=cust))
    return redirect(url_for("admin.customers"))


@bp.route("/customers/<int:cid>/lift", methods=["POST"])
@need("admin")
def lift(cid):
    entry = db.row("SELECT * FROM h_BlacklistedCustomers WHERE customer_id = ?", cid)
    rc = db.call("Lift_Customer_Blacklist", customer_id=cid, admin_id=uid())
    notify(say("Lift_Customer_Blacklist", rc, customer=entry["customer_name"] if entry else "This customer",
               owner=entry["blacklisted_by"] if entry else "the admin who set it"))
    return redirect(url_for("admin.customers"))


@bp.route("/zones", methods=["GET", "POST"])
@need("admin")
def zones():
    if request.method == "POST":
        if not is_super():
            bad("Only a Super Admin can change zones.", "Ask a Super Admin to make this change.")
            return redirect(url_for("admin.zones"))
        fee = to_dec(f("fee"))
        if request.form.get("action") == "create":
            name = f("zone_name")
            notify(say("Create_Zone", db.call("Create_Zone", zone_name=name, delivery_fee=fee, super_admin_id=uid()),
                       zone=name, fee=money(fee) if fee is not None else ""))
        else:
            zid = to_int(f("zone_id"))
            name = db.scalar("SELECT zone_name FROM h_ZoneList WHERE zone_id = ?", zid)
            notify(say("Update_Zone_Fee", db.call("Update_Zone_Fee", zone_id=zid, new_fee=fee, super_admin_id=uid()),
                       zone=name, fee=money(fee) if fee is not None else ""))
        return redirect(url_for("admin.zones"))
    bpz = {r["zone_id"]: r["business_count"] for r in db.rows("SELECT * FROM BusinessesPerZone")}
    return render_template("admin/zones.html", zones=zone_list(), bpz=bpz)


# ---------- insights
@bp.route("/insights/zones")
@need("admin")
def insight_zones():
    d_from, d_to = date_range()
    bpz = {r["zone_id"]: r["business_count"] for r in db.rows("SELECT * FROM BusinessesPerZone")}
    perf = {r["zone_id"]: r for r in db.rows("SELECT * FROM ZoneDeliveryPerformance")}
    table = []
    for z in zone_list():
        rep = db.row("SELECT * FROM dbo.ZoneOrderReport(?, ?, ?)", z["zone_id"], d_from, d_to) or {}
        p = perf.get(z["zone_id"], {})
        table.append({
            "zone": z["zone_name"], "fee": z["delivery_fee"],
            "businesses": bpz.get(z["zone_id"], 0),
            "orders": rep.get("number_of_orders") or 0,
            "avg_order": rep.get("avg_order_total"),
            "commission": rep.get("platform_commission") or Decimal(0),
            "deliveries": p.get("delivery_count") or 0,
            "speed": p.get("avg_tracking_time"),
        })
    best, worst = rank_zones(table)
    tops = {k: max([r[k] or 0 for r in table] or [0]) for k in ("businesses", "orders", "commission", "speed")}
    return render_template("admin/insight_zones.html", table=table, best=best, worst=worst, tops=tops,
                           d_from=d_from, d_to=d_to)


@bp.route("/insights/revenue")
@need("admin")
def insight_revenue():
    days = db.rows("SELECT * FROM t98_OrderDays ORDER BY order_day DESC")
    d = to_date(request.args.get("date")) or (days[0]["order_day"] if days else date.today())
    lines = db.rows("SELECT * FROM dbo.Daily_Revenue_Report(?) ORDER BY zone_name, business_type", d)
    totals = {k: sum((r[k] or 0) for r in lines) for k in ("number_of_suborders", "gross_sales", "delivery_fees",
                                                         "platform_commission")}
    by_zone = {}
    for r in lines:
        by_zone[r["zone_name"]] = by_zone.get(r["zone_name"], 0) + (r["gross_sales"] or 0)
    return render_template("admin/insight_revenue.html", d=d, days=days, lines=lines, totals=totals, by_zone=by_zone)


@bp.route("/insights/riders")
@need("admin")
def insight_riders():
    d_from, d_to = date_range()
    top = db.rows("SELECT * FROM dbo.TopRiders(?, ?) ORDER BY rider_rank", d_from, d_to)
    summary = db.rows("SELECT * FROM RiderPerformanceSummary ORDER BY completed_deliveries DESC, avg_rating DESC")
    behind = [r for r in summary if r["completed_deliveries"] == 0 or (r["avg_rating"] is not None and r["avg_rating"] < 4)]
    behind.sort(key=lambda r: (r["completed_deliveries"], r["avg_rating"] or 0))
    return render_template("admin/insight_riders.html", top=top, summary=summary, behind=behind,
                           d_from=d_from, d_to=d_to)


@bp.route("/insights/market")
@need("admin")
def insight_market():
    top = db.rows("SELECT * FROM TopSellingProducts ORDER BY units_sold DESC, product_id")
    ratings = db.rows("SELECT * FROM BusinessRatingsSummary ORDER BY avg_rating DESC, ratings_count DESC")
    loved = [r for r in ratings if r["avg_rating"] is not None and r["avg_rating"] >= 4]
    avoided = sorted([r for r in ratings if r["avg_rating"] is not None and r["avg_rating"] < 3],
                     key=lambda r: r["avg_rating"])
    middle = [r for r in ratings if r["avg_rating"] is not None and 3 <= r["avg_rating"] < 4]
    unrated = [r for r in ratings if not r["ratings_count"]]
    return render_template("admin/insight_market.html", top=top, loved=loved, avoided=avoided, middle=middle,
                           unrated=unrated)
