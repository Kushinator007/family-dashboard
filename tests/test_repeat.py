from datetime import date

from app import db, tasks
from tests.test_app import csrf, kiosk_client, login, phone_client


def test_next_due_rules():
    wed = date(2026, 12, 16)
    assert tasks.next_due("2026-12-16", "daily", wed) == "2026-12-17"
    assert tasks.next_due("2026-12-18", "weekdays", date(2026, 12, 18)) == "2026-12-21"  # Fri -> Mon
    assert tasks.next_due("2026-12-16", "weekly", wed) == "2026-12-23"
    assert tasks.next_due("2026-01-31", "monthly", date(2026, 1, 31)) == "2026-02-28"
    # Monthly keeps the original day after a short month.
    assert tasks.next_due("2026-01-31", "monthly", date(2026, 3, 1)) == "2026-03-31"
    # Overdue: skip ahead past today instead of piling up missed ones.
    assert tasks.next_due("2026-12-01", "daily", wed) == "2026-12-17"


def test_valid_repeat():
    assert tasks.valid_repeat("weekly") == "weekly"
    assert tasks.valid_repeat("hourly") == ""
    assert tasks.valid_repeat(None) == ""


def test_tick_off_creates_next_and_undo_removes_it(users):
    with phone_client() as c:
        login(c)
        token = csrf(c)
        c.post("/tasks", data={"title": "Take pills", "repeat": "daily", "csrf_token": token})
        page = c.get("/tasks").text
        assert "every day" in page
        c.post("/tasks/1/toggle", data={"csrf_token": token})
    with db.connect() as conn:
        rows = conn.execute("SELECT id, due_date, completed_at, next_id, deleted_at FROM tasks ORDER BY id").fetchall()
    assert len(rows) == 2
    assert rows[0]["completed_at"] and rows[0]["next_id"] == 2
    assert rows[1]["due_date"] > date.today().isoformat() and rows[1]["completed_at"] is None

    # Tomorrow's copy is hidden on the kiosk until its day, but visible on the phone.
    with kiosk_client() as k:
        html = k.get("/display/tasks").text
        assert html.count("Take pills") == 1  # only the done-today entry
    with phone_client() as c:
        login(c)
        token = csrf(c)
        assert "Take pills" in c.get("/tasks").text
        c.post("/tasks/1/toggle", data={"csrf_token": token})  # undo
    with db.connect() as conn:
        rows = conn.execute("SELECT id, completed_at, next_id, deleted_at FROM tasks ORDER BY id").fetchall()
    assert rows[0]["completed_at"] is None and rows[0]["next_id"] is None
    assert rows[1]["deleted_at"] is not None


def test_kiosk_tick_off_repeats(users):
    with phone_client() as c:
        login(c)
        c.post("/tasks", data={"title": "Trash night", "repeat": "weekly", "csrf_token": csrf(c)})
    with kiosk_client() as k:
        r = k.post("/display/tasks/1/toggle")
    assert r.status_code == 200
    with db.connect() as conn:
        nxt = conn.execute("SELECT due_date, repeat FROM tasks WHERE id = 2").fetchone()
    assert nxt["repeat"] == "weekly"
    assert nxt["due_date"] == date.fromordinal(date.today().toordinal() + 7).isoformat()


def test_edit_sets_repeat(users):
    with phone_client() as c:
        login(c)
        token = csrf(c)
        c.post("/tasks", data={"title": "Water plants", "csrf_token": token})
        c.post("/tasks/1", data={"title": "Water plants", "repeat": "weekly", "csrf_token": token})
        assert "every week" in c.get("/tasks").text
        assert 'value="weekly" selected' in c.get("/tasks/1/edit").text
