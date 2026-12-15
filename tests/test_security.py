import re
from pathlib import Path

import pytest

import mishwar
from mishwar import create_app
from mishwar.helpers import is_local_path

TEMPLATES = Path(mishwar.__file__).parent / "templates"


@pytest.mark.parametrize("role", ["admin", "partner", "rider", "customer"])
def test_pages_need_a_login(client, no_db, role):
    r = client.get(f"/{role}")
    assert r.status_code == 302 and r.location == f"/login/{role}"


def test_a_customer_cannot_use_admin_actions(client, no_db):
    with client.session_transaction() as s:
        s.update(uid=17, role="customer", name="Test Customer")
    r = client.post("/admin/customers/18/blacklist", data={"reason": "x"})
    assert r.location == "/login/admin" and no_db == []


def test_a_rider_cannot_update_someone_elses_delivery(client, no_db):
    with client.session_transaction() as s:
        s.update(uid=12, role="rider", name="Test Rider")
    client.post("/rider/deliveries/999/deliver")
    assert no_db == []


def test_mismatched_passwords_never_reach_the_database(client, no_db):
    client.post("/register/customer", data={
        "first_name": "A", "last_name": "B", "username": "ab", "email": "a@example.com",
        "phone": "01012345678", "password": "one", "password2": "two"})
    assert no_db == []


def test_post_without_a_csrf_token_is_refused(no_db):
    client = create_app(TESTING=True, SECRET_KEY="test").test_client()
    r = client.post("/login/customer", data={"username": "a", "password": "b"})
    assert r.status_code == 400 and b"This form has expired" in r.data


def test_every_post_form_carries_a_csrf_token():
    for page in TEMPLATES.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert html.count('method="post"') == html.count("csrf_token()"), page.name


def test_security_headers(client, no_db):
    headers = client.get("/").headers
    assert headers["X-Frame-Options"] == "DENY" and "default-src 'self'" in headers["Content-Security-Policy"]


@pytest.mark.parametrize("target, ok", [
    ("/customer/cart", True), ("/", True), ("//evil.example", False), ("/\\evil.example", False),
    ("https://evil.example", False), ("/\t/evil.example", False), ("", False), (None, False),
])
def test_redirects_stay_on_this_site(target, ok):
    assert is_local_path(target) is ok


def test_every_link_in_the_templates_points_to_a_real_page(app):
    known = {rule.endpoint for rule in app.url_map.iter_rules()}
    for page in TEMPLATES.rglob("*.html"):
        used = set(re.findall(r"'((?:auth|admin|partner|rider|customer)\.[a-z_]+)'", page.read_text(encoding="utf-8")))
        assert used - {"admin.insight"} <= known, page.name  # a menu prefix, not a page
