from datetime import date, datetime, timedelta

from app import db, tasks
from tests.test_app import csrf, kiosk_client, login, phone_client


def test_valid_time():
    assert tasks.valid_time("08:30") == "08:30"
    assert tasks.valid_time("8:30") is None and tasks.valid_time("25:00") is None and tasks.valid_time("") is None


def test_alerts_due_logic(users):
    now = datetime(2026, 12, 16, 9, 0)
    with db.get_conn() as conn:
        a = tasks.create(conn, "Pills", "", "2026-12-16", None, None, "", "08:30")
        tasks.create(conn, "Later today", "", "2026-12-16", None, None, "", "17:00")
        tasks.create(conn, "No time", "", "2026-12-16", None, None)
        c = tasks.create(conn, "Yesterday", "", "2026-12-15", None, None, "", "20:00")
        tasks.create(conn, "Tomorrow", "", "2026-12-17", None, None, "", "08:00")
        assert {r["id"] for r in tasks.alerts(conn, now)} == {a, c}


def test_time_without_date_means_today(users):
    with db.get_conn() as conn:
        tid = tasks.create(conn, "Call", "", None, None, None, "", "10:00")
        assert tasks.get_task(conn, tid)["due_date"] == date.today().isoformat()


def test_phone_add_with_time_and_kiosk_popup(users):
    past = (datetime.now() - timedelta(minutes=5)).strftime("%H:%M")
    if datetime.now().hour == 0 and datetime.now().minute < 5:
        past = "00:00"
    with phone_client() as c:
        login(c)
        c.post("/tasks", data={"title": "Take pills", "due_time": past, "csrf_token": csrf(c)})
        from app.main import _hm12
        assert _hm12(past) in c.get("/tasks").text
    with kiosk_client() as k:
        html = k.get("/display/alerts").text
        assert "alert-overlay" in html and "Take pills" in html
        r = k.post("/display/alerts/1/snooze")
        assert "alert-overlay" not in r.text
        with db.get_conn() as conn:
            conn.execute("UPDATE tasks SET snooze_until = '2000-01-01T00:00:00Z'")
        assert "Take pills" in k.get("/display/alerts").text
        r = k.post("/display/alerts/1/done")
        assert "alert-overlay" not in r.text and r.headers.get("hx-trigger") == "tasks-changed"
        # Pressing Done again (double tap) must not un-tick it.
        k.post("/display/alerts/1/done")
    with db.get_conn() as conn:
        assert tasks.get_task(conn, 1)["completed_at"] is not None


def test_repeating_timed_keeps_time(users):
    with db.get_conn() as conn:
        tid = tasks.create(conn, "Pills", "", None, None, None, "daily", "08:00")
        tasks.toggle(conn, tid, None)
        nxt = conn.execute("SELECT due_time, due_date FROM tasks WHERE id = (SELECT next_id FROM tasks WHERE id = ?)",
                           (tid,)).fetchone()
    assert nxt["due_time"] == "08:00" and nxt["due_date"] > date.today().isoformat()


def test_alert_endpoints_kiosk_only(users):
    with phone_client() as c:
        login(c)
        assert c.get("/display/alerts", follow_redirects=False).status_code == 303
        assert c.post("/display/alerts/1/done", follow_redirects=False).status_code == 303


def test_edit_sets_time_and_clears_snooze(users):
    with phone_client() as c:
        login(c)
        token = csrf(c)
        c.post("/tasks", data={"title": "Walk", "csrf_token": token})
        with db.get_conn() as conn:
            conn.execute("UPDATE tasks SET snooze_until = '2999-01-01T00:00:00Z'")
        c.post("/tasks/1", data={"title": "Walk", "due_time": "07:15", "csrf_token": token})
        assert 'value="07:15"' in c.get("/tasks/1/edit").text
    with db.get_conn() as conn:
        assert tasks.get_task(conn, 1)["snooze_until"] is None


def test_hm12():
    from app.main import _hm12
    assert _hm12("00:05") == "12:05 AM" and _hm12("12:30") == "12:30 PM" and _hm12("17:00") == "5:00 PM"
