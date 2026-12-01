"""Real Chromium journey through the Review 3 account page, CSRF on."""

# pytest injects fixtures by name.
# pylint: disable=redefined-outer-name

import pytest
from playwright.sync_api import Page, expect

import app as web

pytestmark = pytest.mark.e2e


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    """Empty database, with the real form token check switched on."""
    monkeypatch.setitem(web.app.config, "DATABASE", str(tmp_path / "e2e.db"))
    monkeypatch.setitem(web.app.config, "CSRF_IN_TESTS", True)


def test_rename_change_password_and_sign_back_in(page: Page, live_server, fresh_db):
    """Register, rename, change password, sign out, and only the new one works."""
    # pylint: disable=unused-argument
    page.goto(f"{live_server}/register")
    page.get_by_label("Email").fill("tom@example.com")
    page.get_by_label("Display name").fill("Tom")
    page.get_by_label("Password").fill("correct-horse-1")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("heading", name="Tom's runs")).to_be_visible()

    page.get_by_role("link", name="Account settings").click()
    page.get_by_label("Display name").fill("Garet")
    page.get_by_role("button", name="Save name").click()
    expect(page.get_by_role("status")).to_have_text("Display name saved.")

    page.get_by_label("Current password").fill("wrong-password")
    page.get_by_label("New password").fill("battery-staple-2")
    page.get_by_role("button", name="Change password").click()
    expect(page.get_by_role("alert")).to_contain_text("not correct")

    page.get_by_label("Current password").fill("correct-horse-1")
    page.get_by_label("New password").fill("battery-staple-2")
    page.get_by_role("button", name="Change password").click()
    expect(page.get_by_role("status")).to_contain_text("Other devices")

    page.get_by_role("link", name="Back to my runs").click()
    page.get_by_role("button", name="Sign out").click()
    page.get_by_label("Email").fill("tom@example.com")
    page.get_by_label("Password").fill("correct-horse-1")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_have_text("Wrong email or password.")
    page.get_by_label("Password").fill("battery-staple-2")
    page.get_by_label("Email").fill("tom@example.com")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Garet's runs")).to_be_visible()
