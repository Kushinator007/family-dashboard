from datetime import date, timedelta

from app import db, tasks
from tests.test_app import csrf, kiosk_client, login, phone_client

TODAY = date.today()


def iso(days):
    return (TODAY + timedelta(days=days)).isoformat()


def visible_titles(conn):
    return [t["title"] for t in tasks.open_tasks(conn, TODAY.isoformat())]


def test_show_windows(users):
    with db.get_conn() as conn:
        tasks.create(conn, "One-off later", "", iso(10), None, None)                    # auto: always
        tasks.create(conn, "Weekly later", "", iso(3), None, None, "weekly")            # auto: from its day
        tasks.create(conn, "Pinned weekly", "", iso(3), None, None, "weekly", None, None)
        tasks.create(conn, "Day before", "", iso(1), None, None, "", None, 1)
        tasks.create(conn, "Week before", "", iso(10), None, None, "", None, 7)
        shown = visible_titles(conn)
        up = [t["title"] for t in tasks.upcoming(conn, TODAY.isoformat())]
    assert set(shown) == {"One-off later", "Pinned weekly", "Day before"}
    assert set(up) == {"Weekly later", "Week before"}


def test_parse_show():
    assert tasks.parse_show("always", "daily") is None
    assert tasks.parse_show("3", "") == 3
    assert tasks.parse_show("auto", "daily") == 0 and tasks.parse_show("", "") is None
    assert tasks.parse_show("99", "") is None


def test_important_first_and_highlighted(users):
    with db.get_conn() as conn:
        tasks.create(conn, "Normal", "", None, None, None)
        tasks.create(conn, "Urgent", "", None, None, None, important=True)
        assert visible_titles(conn)[0] == "Urgent"
    with kiosk_client() as k:
        html = k.get("/display/tasks").text
    assert 'class="important"' in html and html.index("Urgent") < html.index("Normal")


def test_pinned_repeating_stays_one_item(users):
    with db.get_conn() as conn:
        tid = tasks.create(conn, "Pills", "", None, None, None, "daily", None, None)  # always on screen
        tasks.toggle(conn, tid, None)
        assert "Pills" not in visible_titles(conn)        # next copy waits; ticked one shows instead
        checked = tasks.checked_list(conn, tasks.local_midnight_utc(), TODAY.isoformat())
        assert [r["title"] for r in checked] == ["Pills"]
        assert tasks.upcoming(conn, TODAY.isoformat()) == []


def test_phone_form_options_and_coming_up(users):
    with phone_client() as c:
        login(c)
        token = csrf(c)
        c.post("/tasks", data={"title": "Dentist", "due_date": iso(5), "show": "1", "important": "1",
                               "notes": "Bring insurance card", "csrf_token": token})
        page = c.get("/tasks").text
        assert "Coming up, not on the screen yet (1)" in page and "1 day before" in page
        edit = c.get("/tasks/1/edit").text
        assert 'value="1" selected' in edit and 'name="important" value="1" checked' in edit
        c.post("/tasks/1", data={"title": "Dentist", "due_date": iso(5), "show": "always", "csrf_token": token})
    with kiosk_client() as k:
        assert "Dentist" in k.get("/display/tasks").text


def test_kiosk_detail_card_and_done(users):
    with db.get_conn() as conn:
        tasks.create(conn, "Dentist", "Bring insurance card", iso(0), None, None, "", "15:00")
    with kiosk_client() as k:
        card = k.get("/display/tasks/1").text
        assert "Bring insurance card" in card and "3:00 PM" in card
        r = k.post("/display/tasks/1/done")
        assert r.headers.get("hx-trigger") == "tasks-changed"
        k.post("/display/tasks/1/done")   # second tap must not un-tick
        assert k.get("/display/blank").text == ""
    with db.get_conn() as conn:
        assert tasks.get_task(conn, 1)["completed_at"] is not None
    with phone_client() as c:
        login(c)
        assert c.get("/display/tasks/1", follow_redirects=False).status_code == 303


def test_edit_updates_waiting_next_copy(users):
    with db.get_conn() as conn:
        tid = tasks.create(conn, "Pills", "", None, None, None, "daily", "08:00")
        tasks.toggle(conn, tid, None)
        tasks.update(conn, tid, "Pills (blue)", "", tasks.get_task(conn, tid)["due_date"], None, "daily", "09:00")
        nxt = conn.execute("SELECT title, due_time FROM tasks WHERE id = (SELECT next_id FROM tasks WHERE id = ?)",
                           (tid,)).fetchone()
    assert nxt["title"] == "Pills (blue)" and nxt["due_time"] == "09:00"


def test_short_date():
    from app.main import _short_date
    assert _short_date(iso(1)) == "tomorrow"
    assert _short_date(iso(3)) == (TODAY + timedelta(days=3)).strftime("%a")
    d = TODAY + timedelta(days=20)
    assert _short_date(d.isoformat()) == f"{d.strftime('%b')} {d.day}"
