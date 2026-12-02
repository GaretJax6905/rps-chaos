"""Review 3 integrated build: maintain my account, stale sessions, second user.

Each test maps to a check in SPEC.md section 3.
"""

import sqlite3

import pytest

import accounts
import app as web

PASSWORD = "correct-horse-1"
NEW_PASSWORD = "battery-staple-2"


@pytest.fixture(name="db_path")
def fixture_db_path(tmp_path, monkeypatch):
    """Fresh SQLite file for each test."""
    path = str(tmp_path / "test.db")
    monkeypatch.setitem(web.app.config, "TESTING", True)
    monkeypatch.setitem(web.app.config, "DATABASE", path)
    return path


@pytest.fixture(name="client")
def fixture_client(db_path):  # pylint: disable=unused-argument
    """First device."""
    with web.app.test_client() as test_client:
        yield test_client


def _register(client, email="tom@example.com", password=PASSWORD, name="Tom"):
    return client.post(
        "/register",
        data={"email": email, "password": password, "display_name": name},
    )


def _login(client, email="tom@example.com", password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password})


def _change_password(client, current=PASSWORD, new=NEW_PASSWORD):
    return client.post(
        "/account",
        data={
            "action": "password",
            "current_password": current,
            "new_password": new,
        },
    )


def _finish_run(client):
    """Start a ladder run and play it until the server ends it."""
    client.post("/api/new", json={"mode": "classic"})
    with client.session_transaction() as sess:
        state = sess["game"]
        state["player_hp"] = 1
        sess["game"] = state
    for _ in range(200):
        body = client.post("/api/play", json={"move": "rock"}).get_json()
        if body["state"]["status"] in ("champion", "lost"):
            return body
    pytest.fail("The run never finished.")
    return None


# ---------- maintain my account ----------


def test_change_display_name(client):
    """The new name shows on the dashboard."""
    _register(client)
    response = client.post(
        "/account", data={"action": "name", "display_name": "  Garet   Jax "}
    )
    assert response.status_code == 200
    assert b"Display name saved" in response.data
    assert b"Garet Jax's runs" in client.get("/dashboard").data


def test_blank_display_name_is_rejected(client):
    """A blank name is an error and the old name stays."""
    _register(client)
    response = client.post("/account", data={"action": "name", "display_name": "  "})
    assert response.status_code == 400
    assert b"cannot be blank" in response.data
    assert b"Tom's runs" in client.get("/dashboard").data


def test_wrong_current_password_changes_nothing(client):
    """Wrong current password: error, and the old password still works."""
    _register(client)
    response = _change_password(client, current="not-my-password")
    assert response.status_code == 400
    assert b"current password is not correct" in response.data
    client.post("/logout")
    assert _login(client).status_code == 302
    client.post("/logout")
    assert _login(client, password=NEW_PASSWORD).status_code == 401


@pytest.mark.parametrize("new", ["short", PASSWORD])
def test_short_or_same_new_password_is_rejected(client, new):
    """New password must be long enough and actually new."""
    _register(client)
    assert _change_password(client, new=new).status_code == 400


def test_old_password_fails_after_change(client):
    """After a change, only the new password signs in."""
    _register(client)
    response = _change_password(client)
    assert response.status_code == 200
    assert b"Other devices have been signed out" in response.data
    # This device stays signed in.
    assert client.get("/dashboard").status_code == 200
    client.post("/logout")
    assert _login(client).status_code == 401
    assert _login(client, password=NEW_PASSWORD).status_code == 302


# ---------- expired (stale) session ----------


def test_other_device_is_signed_out_after_password_change(client):
    """Device 2's session expires: dashboard redirects, API returns 401."""
    _register(client)
    phone = web.app.test_client()  # a second device
    assert _login(phone).status_code == 302
    assert phone.get("/dashboard").status_code == 200
    _change_password(client)
    assert phone.get("/dashboard").status_code == 302
    assert phone.get("/api/results").status_code == 401
    assert phone.get("/api/me").get_json()["user"] is None


def test_stale_session_cannot_save_a_run(client):
    """A run finished on the signed-out device is not saved to the account."""
    _register(client)
    phone = web.app.test_client()  # a second device
    _login(phone)
    phone.post("/api/new", json={"mode": "classic"})
    _change_password(client)
    body = _finish_run(phone)
    assert body["saved"] is None
    assert client.get("/api/results").get_json()["summary"]["played"] == 0


def test_signed_out_account_page_redirects(client):
    """No session: /account sends you to sign in, and a POST changes nothing."""
    assert client.get("/account").status_code == 302
    assert _change_password(client).status_code == 302


# ---------- second user's access ----------


def test_second_user_cannot_change_first_users_account(client):
    """Account B's /account only ever touches account B."""
    _register(client)
    client.post("/logout")
    _register(client, email="mo@example.com", name="Mo")
    client.post("/account", data={"action": "name", "display_name": "Hacked"})
    # B tries A's current password; it is checked against B's account, so it fails.
    assert _change_password(client, current=PASSWORD + "x").status_code == 400
    client.post("/logout")
    assert _login(client).status_code == 302
    assert b"Tom's runs" in client.get("/dashboard").data


def test_editing_the_session_user_id_is_not_enough(client):
    """Pointing a session at another user id without their version is rejected."""
    _register(client)
    _change_password(client)  # account 1 is now on session version 2
    client.post("/logout")
    _register(client, email="mo@example.com")  # account 2, version 1
    with client.session_transaction() as sess:
        sess["user_id"] = 1  # keep version 1
    assert client.get("/api/results").status_code == 401


# ---------- repeated save of the same result ----------


def test_repeated_finish_request_saves_once(client):
    """Re-sending the finishing move after the run ended adds no second result."""
    _register(client)
    assert _finish_run(client)["saved"] is True
    again = client.post("/api/play", json={"move": "rock"}).get_json()
    assert again.get("saved") in (None, False)
    assert client.get("/api/results").get_json()["summary"]["played"] == 1


# ---------- CSRF on forms ----------


def test_form_post_without_csrf_token_is_rejected(client, monkeypatch):
    """With CSRF checking on, a form post missing the token is refused."""
    _register(client)
    monkeypatch.setitem(web.app.config, "CSRF_IN_TESTS", True)
    response = client.post(
        "/account", data={"action": "name", "display_name": "Forged"}
    )
    assert response.status_code == 400
    monkeypatch.setitem(web.app.config, "CSRF_IN_TESTS", False)
    assert b"Tom's runs" in client.get("/dashboard").data


def test_form_post_with_page_token_is_accepted(client, monkeypatch):
    """The token rendered into the page lets the real form through."""
    _register(client)
    monkeypatch.setitem(web.app.config, "CSRF_IN_TESTS", True)
    page = client.get("/account").get_data(as_text=True)
    token = page.split('name="csrf_token" value="')[1].split('"')[0]
    response = client.post(
        "/account",
        data={"action": "name", "display_name": "Real", "csrf_token": token},
    )
    assert response.status_code == 200
    assert b"Real's runs" in client.get("/dashboard").data


def test_json_api_still_works_with_csrf_on(client, monkeypatch):
    """Game moves are JSON and are not blocked by the form check."""
    monkeypatch.setitem(web.app.config, "CSRF_IN_TESTS", True)
    assert client.post("/api/new", json={"mode": "classic"}).status_code == 200


# ---------- upgrade of an older database ----------


def test_review_2_database_gets_session_version(db_path):
    """A database made before Review 3 gains the column on startup."""
    old = sqlite3.connect(db_path)
    old.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " email TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL,"
        " password_hash TEXT NOT NULL, created REAL NOT NULL)"
    )
    old.commit()
    old.close()
    db = accounts.connect(db_path)
    user_id = accounts.register(db, "old@example.com", PASSWORD)
    assert accounts.get_user(db, user_id)["session_version"] == 1
    db.close()
