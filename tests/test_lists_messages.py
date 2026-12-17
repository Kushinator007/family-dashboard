from datetime import datetime, timedelta, timezone

from app import db, lists, messages, modes
from tests.test_app import csrf, kiosk_client, login, phone_client


def test_lists_from_phone_and_tick_on_screen(users):
    with phone_client() as c:
        login(c, "Mom", "secret123")
        tok = csrf(c)
        c.post("/lists", data={"name": "Groceries", "kind": "shopping", "color": "sage", "csrf_token": tok})
        with db.get_conn() as conn:
            lid = conn.execute("SELECT id FROM lists").fetchone()[0]
        for t in ("Milk", "Bread", "  "):
            c.post(f"/lists/{lid}", data={"action": "add-item", "text": t, "csrf_token": tok})
        page = c.get("/lists").text
        assert "Groceries" in page and "Milk" in page and "2 left" in page
    with db.get_conn() as conn:
        milk = conn.execute("SELECT id FROM list_items WHERE text='Milk'").fetchone()[0]
        modes.set_mode(conn, "notes")
    with kiosk_client() as k:
        assert "Groceries" in k.get("/display").text
        html = k.post(f"/display/list-items/{milk}/toggle").text
        assert "1 left" in html
    with phone_client() as c:
        login(c, "Mom", "secret123")
        tok = csrf(c)
        c.post(f"/lists/{lid}", data={"action": "clear-done", "csrf_token": tok})
        c.post(f"/lists/{lid}", data={"action": "save", "name": "Shop", "color": "sky", "csrf_token": tok})
    with db.get_conn() as conn:
        [l] = lists.all_lists(conn)
        assert l["name"] == "Shop" and [i["text"] for i in l["items"]] == ["Bread"] and l["on_display"] == 0


def test_messages_banner_fullscreen_dismiss_expiry(users):
    with phone_client() as c:
        login(c, "Dad", "secret123")
        tok = csrf(c)
        c.post("/messages", data={"text": "Dinner at 6", "style": "banner", "hours": "1", "csrf_token": tok})
    with kiosk_client() as k:
        html = k.get("/display/message").text
        assert "Dinner at 6" in html and "msg-banner" in html and "Dad" in html
        with db.get_conn() as conn:
            mid = messages.active(conn)[0]["id"]
        assert "Dinner" not in k.post(f"/display/message/{mid}/dismiss").text
    with db.get_conn() as conn:
        messages.create(conn, "Happy birthday!", "fullscreen", "0", None, "Anton")
    assert "msg-full" in kiosk_client().get("/display/message").text
    with db.get_conn() as conn:
        messages.create(conn, "Old", "banner", "1", None, "x")
        later = datetime.now(timezone.utc) + timedelta(hours=2)
        assert [m["text"] for m in messages.active(conn, later)] == ["Happy birthday!"]
