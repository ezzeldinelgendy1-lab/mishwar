"""Tests against a real database with the course's seed data.

They add records, so use a throwaway copy:

    MISHWAR_TEST_DB=MyTestDatabase pytest -m database
"""
import os
import re
import uuid

import pytest

from mishwar import config

DB = os.environ.get("MISHWAR_TEST_DB")
pytestmark = [pytest.mark.database, pytest.mark.skipif(not DB, reason="MISHWAR_TEST_DB is not set")]

USERS = {"admin": ("mona.hassan", "Pass@001"), "partner": ("laura.bianchi", "Pass@005"),
         "rider": ("ali.ibrahim", "Pass@012"), "customer": ("ahmed.salem", "Pass@017")}
PAGES = {
    "admin": ["", "/approvals", "/businesses", "/customers", "/vouchers", "/zones", "/team", "/insights/zones",
              "/insights/revenue", "/insights/riders", "/insights/market"],
    "partner": ["", "/products", "/performance"],
    "rider": ["", "/performance"],
    "customer": ["", "/browse", "/browse?q=pizza", "/cart", "/places", "/orders", "/orders?tab=past", "/favorites"],
}


@pytest.fixture(autouse=True)
def use_test_database(monkeypatch):
    monkeypatch.setattr(config, "DB_NAME", DB)


def login(client, role, username=None, password=None):
    if username is None:
        username, password = USERS[role]
    return client.post(f"/login/{role}", data={"username": username, "password": password})


def new_customer(client):
    name = "t" + uuid.uuid4().hex[:12]
    r = client.post("/register/customer", data={
        "first_name": "Test", "last_name": "Person", "username": name, "email": f"{name}@example.com",
        "phone": "01012345678", "password": "secret1", "password2": "secret1"})
    assert r.status_code == 302
    return name


@pytest.mark.parametrize("role, page", [(r, p) for r, pages in PAGES.items() for p in pages])
def test_page_opens(client, role, page):
    assert login(client, role).location == f"/{role}"
    assert client.get(f"/{role}{page}").status_code == 200


def test_wrong_password_and_wrong_door(client):
    assert b"Wrong username or password" in login(client, "customer", "ahmed.salem", "nope").data
    assert b"Wrong username or password" in login(client, "rider", *USERS["customer"]).data


def test_zone_admin_cannot_open_super_admin_pages(client):
    login(client, "admin", "karim.adel", "Pass@002")
    assert client.get("/admin/team").location == "/admin"


def test_duplicate_username_is_refused(client):
    name = new_customer(client)
    r = client.post("/register/customer", data={
        "first_name": "Test", "last_name": "Person", "username": name, "email": "other@example.com",
        "phone": "01012345678", "password": "secret1", "password2": "secret1"})
    assert b"already registered" in r.data


def test_blacklisted_customer_is_locked_out_until_lifted(app):
    customer, admin = app.test_client(), app.test_client()
    name = new_customer(customer)
    login(customer, "customer", name, "secret1")
    with customer.session_transaction() as s:
        cid = s["uid"]
    login(admin, "admin")
    admin.post(f"/admin/customers/{cid}/blacklist", data={"reason": "Test"})
    assert b"Wrong username or password" in login(app.test_client(), "customer", name, "secret1").data
    admin.post(f"/admin/customers/{cid}/lift")
    assert login(app.test_client(), "customer", name, "secret1").location == "/customer"


def test_order_from_cart_to_cancellation(client):
    name = new_customer(client)
    login(client, "customer", name, "secret1")
    client.post("/customer/address/add", data={"description": "Test street", "zone_id": "1"})
    home = client.get("/customer").text
    for bid in dict.fromkeys(re.findall(r"/customer/business/(\d+)", home)):
        page = client.get(f"/customer/business/{bid}").text
        for pid in re.findall(r'name="product_id" value="(\d+)"', page):
            client.post("/customer/cart/add", data={"product_id": pid, "quantity": "1", "name": "Item"})
    cart = client.get("/customer/cart").text
    if "Your cart is empty" in cart:
        pytest.skip("every business in the zone is closed right now")
    r = client.post("/customer/checkout", data={"payment_method": "Cash"}, follow_redirects=True)
    assert "Order placed" in r.text
    order = re.search(r"/customer/orders/(\d+)/cancel", r.text)[1]
    r = client.post(f"/customer/orders/{order}/cancel", follow_redirects=True)
    assert "was cancelled" in r.text
