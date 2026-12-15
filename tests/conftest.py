import pytest

from mishwar import create_app, db


@pytest.fixture
def app():
    return create_app(TESTING=True, WTF_CSRF_ENABLED=False, SECRET_KEY="test")


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def no_db(monkeypatch):
    """Replace the database with an empty one and record every procedure call."""
    calls = []

    def call(proc, **params):
        calls.append((proc, params))
        return 0

    monkeypatch.setattr(db, "rows", lambda sql, *p: [])
    monkeypatch.setattr(db, "row", lambda sql, *p: None)
    monkeypatch.setattr(db, "scalar", lambda sql, *p: None)
    monkeypatch.setattr(db, "call", call)
    return calls
