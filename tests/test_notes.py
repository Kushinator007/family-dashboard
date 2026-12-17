from app import db, modes, notes
from tests.test_app import csrf, kiosk_client, login, phone_client


def test_notes_add_edit_pin_top_delete_and_screen(users):
    with phone_client() as c:
        login(c, "Mom", "secret123")
        tok = csrf(c)
        c.post("/notes", data={"body": "Plumber Thursday", "color": "blue", "csrf_token": tok})
        c.post("/notes", data={"body": "Call Aunt Ruth", "color": "bogus", "csrf_token": tok})
        c.post("/notes", data={"body": "   ", "csrf_token": tok})
        with db.get_conn() as conn:
            items = notes.active(conn)
            assert [n["body"] for n in items] == ["Call Aunt Ruth", "Plumber Thursday"]
            assert items[0]["color"] == "yellow"
            plumber = items[1]["id"]
        c.post(f"/notes/{plumber}", data={"action": "pin", "csrf_token": tok})
        c.post(f"/notes/{plumber}", data={"action": "save", "body": "Plumber Thu 10-12", "color": "green", "csrf_token": tok})
        assert "Plumber Thu 10-12" in c.get("/notes").text
        c.post("/notes", data={"body": "no csrf"}, follow_redirects=False)
        assert "no csrf" not in c.get("/notes").text
    with db.get_conn() as conn:
        items = notes.active(conn)
        assert items[0]["body"] == "Plumber Thu 10-12" and items[0]["pinned"] == 1
        modes.set_mode(conn, "notes")
    with kiosk_client() as k:
        html = k.get("/display").text
        assert "<h1>Notes</h1>" in html and "Plumber Thu 10-12" in html and "Call Aunt Ruth" in html
        assert "Call Aunt Ruth" in k.get("/display/notes").text
    with phone_client() as c:
        login(c, "Mom", "secret123")
        c.post(f"/notes/{plumber}", data={"action": "delete", "csrf_token": csrf(c)})
    with kiosk_client() as k:
        assert "Plumber" not in k.get("/display/notes").text


def test_display_notes_is_kiosk_only(users):
    with phone_client() as c:
        r = c.get("/display/notes", follow_redirects=False)
        assert r.status_code != 200
