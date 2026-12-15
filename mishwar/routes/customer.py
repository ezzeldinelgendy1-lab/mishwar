"""Customer: browsing, cart, checkout, orders and feedback."""
from datetime import date, datetime
from decimal import Decimal

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .. import db
from ..filters import money
from ..helpers import bad, f, go_back, need, notify, uid, zone_list
from ..logic import estimate_arrival
from ..messages import say
from ..validation import CARD_RE, to_date, to_int

bp = Blueprint("customer", __name__, url_prefix="/customer")


def profile():
    return db.row("SELECT * FROM dbo.h_CustomerProfile(?)", uid())


def active_cart():
    return db.scalar("SELECT dbo.h_MyActiveCart(?)", uid())


def ratings_map():
    return {r["business_id"]: r for r in db.rows("SELECT * FROM BusinessRatingsSummary")}


@bp.route("")
@need("customer")
def home():
    nearby = db.rows("SELECT * FROM dbo.t98_ZoneBusinesses(?) ORDER BY is_open_now DESC, business_name", uid())
    cats = db.rows("SELECT * FROM t98_ProductCategories ORDER BY business_count DESC, category")
    recommended = db.rows("SELECT * FROM dbo.Recommended_Products(?)", uid())[:4]
    live = db.rows("SELECT * FROM dbo.My_Order_History(?) WHERE status IN ('Placed','In Progress') ORDER BY order_date DESC",
                   uid())
    return render_template("customer/home.html", nearby=nearby, cats=cats, recommended=recommended, live=live,
                           ratings=ratings_map())


@bp.route("/browse")
@need("customer")
def browse():
    q, cat = request.args.get("q", "").strip(), request.args.get("category", "").strip()
    results, mode = [], None
    ratings = ratings_map()
    if q:
        mode = "search"
        for hit in db.rows("SELECT * FROM dbo.Search_Platform(?, ?) ORDER BY priority, business_id", uid(), q):
            d = db.row("SELECT * FROM dbo.h_BusinessDetails(?)", hit["business_id"])
            d["same_zone"] = 1
            results.append(d)
    elif cat:
        mode = "category"
        prof = profile()
        if prof and prof["active_address_id"]:
            for hit in db.rows("SELECT * FROM dbo.Nearby_Businesses_By_Category(?, ?) "
                               "ORDER BY same_zone DESC, zone_avg_delivery_time, business_id",
                               prof["active_address_id"], cat):
                d = db.row("SELECT * FROM dbo.h_BusinessDetails(?)", hit["business_id"])
                d["same_zone"] = hit["same_zone"]
                d["zone_avg"] = hit["zone_avg_delivery_time"]
                results.append(d)
    types = {r["business_id"]: r["business_type"] for r in db.rows("SELECT business_id, business_type FROM allBusinessProfiles")}
    for d in results:
        d["business_type"] = types.get(d["business_id"])
    cats = db.rows("SELECT * FROM t98_ProductCategories ORDER BY category")
    return render_template("customer/browse.html", q=q, cat=cat, results=results, mode=mode, cats=cats, ratings=ratings)


@bp.route("/business/<int:bid>")
@need("customer")
def business(bid):
    biz = db.row("SELECT * FROM dbo.h_BusinessDetails(?)", bid)
    if not biz:
        abort(404)
    products = db.rows("SELECT * FROM dbo.h_BusinessProducts(?) ORDER BY category, product_name", bid)
    fav_products = {r["product_id"] for r in db.rows("SELECT product_id FROM dbo.My_Favorites(?)", uid())}
    fav_biz = bool(db.row("SELECT 1 AS x FROM dbo.t98_MyFavoriteBusinesses(?) WHERE business_id = ?", uid(), bid))
    phones = db.rows("SELECT * FROM dbo.h_BusinessPhones(?)", bid)
    grouped = {}
    for p in products:
        grouped.setdefault(p["category"], []).append(p)
    return render_template("customer/business.html", biz=biz, grouped=grouped, fav_products=fav_products,
                           fav_biz=fav_biz, phones=phones, rating=ratings_map().get(bid))


@bp.route("/favorite", methods=["POST"])
@need("customer")
def favorite():
    item_type, item_id = f("item_type"), to_int(f("item_id"))
    if item_type == "Business":
        was = bool(db.row("SELECT 1 AS x FROM dbo.t98_MyFavoriteBusinesses(?) WHERE business_id = ?", uid(), item_id))
    else:
        was = bool(db.row("SELECT 1 AS x FROM dbo.My_Favorites(?) WHERE product_id = ?", uid(), item_id))
    rc = db.call("Toggle_Favorite", customer_id=uid(), item_id=item_id, item_type=item_type)
    notify(say("Toggle_Favorite", rc, "remove" if was else "add", name=f("name") or "It"))
    return go_back(url_for("customer.favorites"))


@bp.route("/cart/create", methods=["POST"])
@need("customer")
def cart_create():
    prof = profile()
    notify(say("Create_Cart", db.call("Create_Cart", customer_id=uid()),
               address=prof["active_address"] if prof else ""))
    return go_back(url_for("customer.cart"))


@bp.route("/cart/add", methods=["POST"])
@need("customer")
def cart_add():
    pid, qty = to_int(f("product_id")), to_int(f("quantity"))
    name = f("name") or "The product"
    if qty is None or qty < 1:
        notify(say("Add_To_Cart", -1))
        return go_back(url_for("customer.cart"))
    cart_id = active_cart()
    if not cart_id:  # first product: start a cart for the active address
        rc = db.call("Create_Cart", customer_id=uid())
        if rc != 0:
            prof = profile()
            notify(say("Create_Cart", rc, address=prof["active_address"] if prof else ""))
            return go_back(url_for("customer.cart"))
        cart_id = active_cart()
    rc = db.call("Add_To_Cart", cart_id=cart_id, product_id=pid, quantity=qty, notes=f("notes"))
    notify(say("Add_To_Cart", rc, qty=qty, product=name))
    return go_back(url_for("customer.cart"))


@bp.route("/cart/remove/<int:pid>", methods=["POST"])
@need("customer")
def cart_remove(pid):
    cart_id = active_cart()
    rc = db.call("Remove_From_Cart", cart_id=cart_id, product_id=pid) if cart_id else -1
    notify(say("Remove_From_Cart", rc, product=f("name") or "The product"))
    return redirect(url_for("customer.cart"))


def cart_breakdown(cart_id, prof):
    items = db.rows("SELECT * FROM dbo.h_CartItems(?) ORDER BY business_name, product_name", cart_id) if cart_id else []
    groups = {}
    for it in items:
        grp = groups.setdefault(it["business_id"], {"name": it["business_name"], "items": [], "subtotal": Decimal(0)})
        grp["items"].append(it)
        grp["subtotal"] += it["line_total"]
    fee = db.scalar("SELECT delivery_fee FROM h_ZoneList WHERE zone_id = ?", prof["active_zone_id"]) \
        if prof and prof["active_zone_id"] else Decimal(0)
    subtotal = sum((g_["subtotal"] for g_ in groups.values()), Decimal(0))
    return items, groups, fee or Decimal(0), subtotal


@bp.route("/cart")
@need("customer")
def cart():
    prof = profile()
    cart_id = active_cart()
    items, groups, fee, subtotal = cart_breakdown(cart_id, prof)
    fees = fee * len(groups)
    vouchers = db.rows("SELECT * FROM dbo.h_MyVouchers(?) ORDER BY expiry_date", uid())
    for v in vouchers:
        v["discount"] = db.scalar("SELECT dbo.Calculate_Voucher_Discount(?, ?)", v["voucher_id"], subtotal)
    cards = db.rows("SELECT * FROM dbo.h_MyCards(?)", uid())
    for c in cards:
        c["expired"] = c["expiration_date"] < date.today()
    return render_template("customer/cart.html", prof=prof, cart_id=cart_id, items=items, groups=groups, fee=fee,
                           fees=fees, subtotal=subtotal, vouchers=vouchers, cards=cards)


@bp.route("/checkout", methods=["POST"])
@need("customer")
def checkout():
    cart_id = active_cart()
    method = f("payment_method")
    voucher_id = to_int(f("voucher_id"))
    card_id = to_int(f("card_id")) if method == "Card" else None
    if not cart_id:
        notify(say("Checkout_Cart", -9))
        return redirect(url_for("customer.cart"))
    if method not in ("Cash", "Card", "Wallet"):
        notify(say("Checkout_Cart", -1))
        return redirect(url_for("customer.cart"))
    prof = profile()
    _items, groups, fee, subtotal = cart_breakdown(cart_id, prof)
    discount = db.scalar("SELECT dbo.Calculate_Voucher_Discount(?, ?)", voucher_id, subtotal) or 0
    total = subtotal + fee * len(groups) - Decimal(discount)
    rc = db.call("Checkout_Cart", cart_id=cart_id, voucher_id=voucher_id, payment_method=method, card_id=card_id)
    notify(say("Checkout_Cart", rc, method, total=money(total)))
    return redirect(url_for("customer.orders") if rc == 0 else url_for("customer.cart"))


@bp.route("/places")
@need("customer")
def places():
    addresses = db.rows("SELECT * FROM dbo.h_MyAddresses(?) ORDER BY is_active DESC, address_id", uid())
    cards = db.rows("SELECT * FROM dbo.h_MyCards(?)", uid())
    for c in cards:
        c["expired"] = c["expiration_date"] < date.today()
    return render_template("customer/places.html", addresses=addresses, cards=cards, zones=zone_list())


@bp.route("/address/add", methods=["POST"])
@need("customer")
def address_add():
    desc, zid = f("description"), to_int(f("zone_id"))
    rc = db.call("Add_Customer_Address", customer_id=uid(), description=desc, zone_id=zid) if desc and zid else -1
    notify(say("Add_Customer_Address", rc, address=desc))
    return redirect(url_for("customer.places"))


@bp.route("/address/<int:aid>/<action>", methods=["POST"])
@need("customer")
def address_action(aid, action):
    if action == "activate":
        desc = db.scalar("SELECT description FROM dbo.h_MyAddresses(?) WHERE address_id = ?", uid(), aid)
        notify(say("Change_Active_Address", db.call("Change_Active_Address", customer_id=uid(), new_address_id=aid),
                   address=desc))
    elif action == "update":
        desc, zid = f("description"), to_int(f("zone_id"))
        rc = db.call("Update_Delete_Customer_Address", customer_id=uid(), address_id=aid, description=desc,
                     zone_id=zid, action="Update") if desc and zid else -1
        notify(say("Update_Address", rc))
    elif action == "delete":
        rc = db.call("Update_Delete_Customer_Address", customer_id=uid(), address_id=aid, description=None,
                     zone_id=None, action="Delete")
        notify(say("Delete_Address", rc))
    else:
        abort(404)
    return go_back(url_for("customer.places"))


@bp.route("/card/add", methods=["POST"])
@need("customer")
def card_add():
    number = (f("card_no") or "").replace(" ", "")
    if not CARD_RE.match(number) or not f("card_holder_name") or not to_date(f("expiration_date")):
        notify(say("Add_Card", -1))
        return redirect(url_for("customer.places"))
    rc = db.call("Add_Card", customer_id=uid(), card_no=number, card_holder_name=f("card_holder_name"),
                 expiration_date=f("expiration_date"))
    notify(say("Add_Card", rc, last4=number[-4:]))
    return redirect(url_for("customer.places"))


@bp.route("/orders")
@need("customer")
def orders():
    now = datetime.now()
    orders = db.rows("SELECT * FROM dbo.My_Order_History(?) ORDER BY order_date DESC", uid())
    zone_avg = {r["zone_name"]: r["avg_tracking_time"] for r in db.rows("SELECT * FROM ZoneDeliveryPerformance")}
    for o in orders:
        o["parts"] = db.rows("SELECT * FROM dbo.h_OrderSubOrders(?) ORDER BY suborder_id", o["order_id"])
        etas = []
        for p in o["parts"]:
            p["eta"] = estimate_arrival(p, zone_avg.get(o["zone_name"]), now)
            if p["eta"]:
                etas.append(p["eta"])
        o["eta"] = max(etas, key=lambda e: e["eta"]) if etas else None
        o["refundable"] = (o["total_amount"] or 0) - (o["refunded_amount"] or 0)
        o["live"] = o["status"] in ("Placed", "In Progress")
        o["cancellable"] = o["live"] and not any(p["status"] in ("Picked Up", "Delivered") for p in o["parts"])
    addresses = db.rows("SELECT * FROM dbo.h_MyAddresses(?) ORDER BY is_active DESC, address_id", uid())
    tab = request.args.get("tab", "live")
    return render_template("customer/orders.html", orders=orders, addresses=addresses, tab=tab)


def own_order(oid):
    return db.row("SELECT * FROM dbo.My_Order_History(?) WHERE order_id = ?", uid(), oid)


def own_part(sid):
    return db.row("SELECT s.* FROM dbo.My_Order_History(?) o CROSS APPLY dbo.h_OrderSubOrders(o.order_id) s "
                  "WHERE s.suborder_id = ?", uid(), sid)


@bp.route("/orders/<int:oid>/cancel", methods=["POST"])
@need("customer")
def cancel(oid):
    o = own_order(oid)
    if not o:
        notify(say("Cancel_Order", -1))
        return redirect(url_for("customer.orders"))
    refundable = (o["total_amount"] or 0) - (o["refunded_amount"] or 0)
    rc = db.call("Cancel_Order", order_id=oid)
    note = (f"EGP {money(refundable)} goes back to your wallet." if o["payment_method"] != "Cash"
            else "It was a cash order, so you won't be charged.")
    notify(say("Cancel_Order", rc, order=oid, refund_note=note))
    return redirect(url_for("customer.orders", tab="past"))


@bp.route("/orders/<int:oid>/reorder", methods=["POST"])
@need("customer")
def reorder(oid):
    o = own_order(oid)
    if not o:
        notify(say("Reorder", -1))
        return redirect(url_for("customer.orders"))
    rc = db.call("Reorder", order_id=oid, address_id=to_int(f("address_id")))
    notify(say("Reorder", rc, order=oid, zone=o["zone_name"]))
    return redirect(url_for("customer.cart") if rc == 0 else url_for("customer.orders", tab="past"))


@bp.route("/parts/<int:sid>/feedback", methods=["POST"])
@need("customer")
def feedback(sid):
    part = own_part(sid)
    if not part:
        bad("We couldn't find that part of your orders.", "You can only review your own orders. Refresh the page.")
        return redirect(url_for("customer.orders", tab="past"))
    rc = db.call("Submit_Feedback", suborder_id=sid, headline=f("headline"), description=f("description"),
                 rating=to_int(f("rating")))
    notify(say("Submit_Feedback", rc, business=part["business_name"]))
    return redirect(url_for("customer.orders", tab="past"))


@bp.route("/parts/<int:sid>/rate", methods=["POST"])
@need("customer")
def rate(sid):
    part = own_part(sid)
    if not part:
        bad("We couldn't find that delivery in your orders.", "You can only rate riders of your own orders. Refresh the page.")
        return redirect(url_for("customer.orders", tab="past"))
    stars = to_int(f("rider_rating"))
    rc = db.call("Rate_Rider", suborder_id=sid, rider_rating=stars)
    notify(say("Rate_Rider", rc, rider=part["rider_name"] or "your rider", stars=stars))
    return redirect(url_for("customer.orders", tab="past"))


@bp.route("/favorites")
@need("customer")
def favorites():
    favs = db.rows("SELECT * FROM dbo.My_Favorites(?) ORDER BY business_name, product_name", uid())
    fav_biz = db.rows("SELECT * FROM dbo.t98_MyFavoriteBusinesses(?) ORDER BY business_name", uid())
    recommended = db.rows("SELECT * FROM dbo.Recommended_Products(?)", uid())
    biz_of = {r["product_id"]: r["business_id"] for r in db.rows("SELECT * FROM t98_ProductBusiness")}
    return render_template("customer/favorites.html", favs=favs, fav_biz=fav_biz, recommended=recommended,
                           biz_of=biz_of)
