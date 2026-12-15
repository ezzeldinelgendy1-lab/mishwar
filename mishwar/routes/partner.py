"""Partner: my business, my products and how they perform."""
from decimal import Decimal

from flask import Blueprint, redirect, render_template, request, url_for

from .. import db
from ..filters import money
from ..helpers import bad, date_range, f, need, notify, uid, zone_list
from ..messages import say
from ..validation import PHONE_RE, to_dec, to_int

bp = Blueprint("partner", __name__, url_prefix="/partner")


def my_business():
    return db.row("SELECT * FROM dbo.h_MyBusiness(?)", uid())


@bp.route("")
@need("partner")
def home():
    biz = my_business()
    phones = db.rows("SELECT * FROM dbo.h_BusinessPhones(?)", biz["business_id"]) if biz else []
    products = db.rows("SELECT * FROM dbo.h_MyProducts(?)", uid()) if biz else []
    feedback = db.row("SELECT * FROM dbo.BusinessFeedbackOverview(?)", biz["business_id"]) if biz else None
    return render_template("partner/home.html", biz=biz, phones=phones, zones=zone_list(), products=products,
                           feedback=feedback, form={})


@bp.route("/business/register", methods=["POST"])
@need("partner")
def register_business():
    btype = f("business_type")
    phone = f("phone")
    err = None
    if not (f("name") and to_int(f("zone_id")) and f("opening_hour") and f("closing_hour")
            and to_int(f("expected_delivery_time"))):
        err = ("Fill in the name, zone, opening and closing hours and the delivery time.", "These are required.")
    elif phone and not PHONE_RE.match(phone):
        err = ("The phone number must be exactly 11 digits.", "For example 0221234567 needs one more digit.")
    elif btype == "Restaurant" and not (f("cuisine_type") and f("food_category")):
        err = ("A restaurant needs a cuisine and a food category.", "Fill in both, for example Italian and Pizza.")
    elif btype == "Pharmacy" and not f("pharmacy_type"):
        err = ("A pharmacy needs a type.", "Fill it in, for example Retail.")
    elif btype not in ("Restaurant", "Pharmacy"):
        err = ("Choose whether your business is a restaurant or a pharmacy.", "Pick one of the two types.")
    if err:
        bad(*err)
        biz = my_business()
        return render_template("partner/home.html", biz=biz, phones=[], zones=zone_list(), products=[], feedback=None,
                               form=request.form, open_register=True)
    rc = db.call("Register_Business", partner_id=uid(), name=f("name"), description=f("description"),
                 link_website=f("link_website"), zone_id=to_int(f("zone_id")), opening_hour=f("opening_hour"),
                 closing_hour=f("closing_hour"), expected_delivery_time=to_int(f("expected_delivery_time")),
                 phone=phone, business_type=btype,
                 cuisine_type=f("cuisine_type") if btype == "Restaurant" else None,
                 food_category=f("food_category") if btype == "Restaurant" else None,
                 pharmacy_type=f("pharmacy_type") if btype == "Pharmacy" else None)
    notify(say("Register_Business", rc, business=f("name")))
    return redirect(url_for("partner.home"))


@bp.route("/business/update", methods=["POST"])
@need("partner")
def update_business():
    biz = my_business()
    if not biz:
        bad("You don't have a business yet.", "Register your business on this page first.")
        return redirect(url_for("partner.home"))
    phone = f("phone")
    if phone and not PHONE_RE.match(phone):
        notify(say("Update_Business_Info", -1))
        return redirect(url_for("partner.home"))
    rc = db.call("Update_Business_Info", business_id=biz["business_id"], opening_hour=f("opening_hour"),
                 closing_hour=f("closing_hour"), phone=phone, link_website=f("link_website"))
    notify(say("Update_Business_Info", rc))
    return redirect(url_for("partner.home"))


@bp.route("/products")
@need("partner")
def products():
    biz = my_business()
    products = db.rows("SELECT * FROM dbo.h_MyProducts(?) ORDER BY is_available DESC, category, product_name", uid())
    categories = sorted({p["category"] for p in products} |
                        {r["category"] for r in db.rows("SELECT category FROM t98_ProductCategories")})
    return render_template("partner/products.html", biz=biz, products=products, categories=categories)


def own_product(pid):
    return db.row("SELECT * FROM dbo.h_MyProducts(?) WHERE product_id = ?", uid(), pid)


@bp.route("/products/save", methods=["POST"])
@need("partner")
def save_product():
    biz = my_business()
    if not biz:
        bad("Register your business before adding products.", "Open My business and register it.")
        return redirect(url_for("partner.home"))
    pid = to_int(f("product_id"))
    if pid and not own_product(pid):
        notify(say("Upsert_Product", -3))
        return redirect(url_for("partner.products"))
    price = to_dec(f("price"))
    if not f("name") or not f("category") or price is None or price <= 0:
        notify(say("Upsert_Product", -1))
        return redirect(url_for("partner.products"))
    rc = db.call("Upsert_Product", business_id=biz["business_id"], product_id=pid, name=f("name"),
                 description=f("description"), category=f("category"), price=price,
                 is_available=1 if request.form.get("is_available") else 0)
    notify(say("Upsert_Product", rc, product=f("name")))
    return redirect(url_for("partner.products"))


@bp.route("/products/<int:pid>/toggle", methods=["POST"])
@need("partner")
def toggle_product(pid):
    p = own_product(pid)
    if not p:
        notify(say("Toggle_Product_Status", -1))
        return redirect(url_for("partner.products"))
    on = 0 if p["is_available"] else 1
    rc = db.call("Toggle_Product_Status", product_id=pid, is_available=on)
    notify(say("Toggle_Product_Status", rc, "on" if on else "off", product=p["product_name"]))
    return redirect(url_for("partner.products"))


@bp.route("/products/<int:pid>/promo", methods=["POST"])
@need("partner")
def promo(pid):
    p = own_product(pid)
    if not p:
        notify(say("Set_Product_Promotion", -1))
        return redirect(url_for("partner.products"))
    amount = Decimal(0) if request.form.get("remove") else to_dec(f("discount_amount"))
    rc = db.call("Set_Product_Promotion", product_id=pid, discount_amount=amount)
    notify(say("Set_Product_Promotion", rc, "remove" if amount == 0 else "set", product=p["product_name"],
               amount=money(amount) if amount is not None else "", final=money(p["price"] - amount) if amount is not None else "",
               max=money(p["price"] / 2)))
    return redirect(url_for("partner.products"))


@bp.route("/performance")
@need("partner")
def performance():
    biz = my_business()
    d_from, d_to = date_range()
    sales, feedback = [], None
    if biz:
        sales = db.rows("SELECT * FROM dbo.BusinessSalesReport(?, ?, ?) ORDER BY revenue_per_product DESC",
                        biz["business_id"], d_from, d_to)
        feedback = db.row("SELECT * FROM dbo.BusinessFeedbackOverview(?)", biz["business_id"])
    total = sum((s["revenue_per_product"] or 0) for s in sales)
    units = sum((s["units_sold"] or 0) for s in sales)
    return render_template("partner/performance.html", biz=biz, sales=sales, feedback=feedback, total=total,
                           units=units, d_from=d_from, d_to=d_to)
