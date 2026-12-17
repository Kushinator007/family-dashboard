from datetime import date, datetime

from app import db, lists, modes, schedules, settings, widgets
from tests.test_app import csrf, kiosk_client, login, phone_client


def test_family_dashboard_layout_from_phone_and_render(users):
    with db.get_conn() as conn:
        lid = lists.create_list(conn, "Groceries", "shopping", "sage")
        lists.add_item(conn, lid, "Milk")
    with phone_client() as c:
        login(c, "Mom", "secret123")
        tok = csrf(c)
        c.post("/family-layout", data={"slot0": "clock", "slot1": "countdown", "slot2": "weather", "slot3": "list",
                                       "slot4": "reminders", "slot5": "bogus", "csrf_token": tok})
        c.post("/screen-mode", data={"mode": "family", "csrf_token": tok})
    with db.get_conn() as conn:
        assert widgets.layout(conn) == ["clock", "countdown", "weather", "list", "reminders", "health", "photos"]
    with kiosk_client() as k:
        html = k.get("/display").text
        assert "familymode" in html and "Groceries" in html and "days until" in html and "Set your town" in html


def test_every_widget_renders(users):
    with db.get_conn() as conn:
        for i in range(0, len(widgets.WIDGETS), 6):
            keys = list(widgets.WIDGETS)[i:i + 6]
            widgets.set_layout(conn, keys)
            modes.set_mode(conn, "family")
            conn.commit()
            assert kiosk_client().get("/display").status_code == 200


def test_countdown_holidays():
    assert widgets._thanksgiving(2026) == date(2026, 11, 26)
    assert widgets._nth_sunday(2027, 5, 2) == date(2027, 5, 9)


def test_schedule_picks_mode_and_manual_pick_wins_for_30_min(users):
    with db.get_conn() as conn:
        # Weekdays 07:00-09:00 -> calendar; every day 22:00-06:00 -> clock (crosses midnight)
        assert schedules.create(conn, "Morning", [0, 1, 2, 3, 4], "07:00", "09:00", "calendar")
        assert schedules.create(conn, "Night", list(range(7)), "22:00", "06:00", "clock")
        assert schedules.create(conn, "Bad", [], "07:00", "09:00", "clock") is None
        wed_8 = datetime(2026, 12, 16, 8, 0)
        sat_8 = datetime(2026, 12, 19, 8, 0)
        assert schedules.active_mode(conn, wed_8) == "calendar"
        assert schedules.active_mode(conn, sat_8) is None
        assert schedules.active_mode(conn, datetime(2026, 12, 19, 2, 0)) == "clock"
        assert modes.current(conn, now=wed_8.timestamp()) == "calendar"
        modes.set_mode(conn, "photo", now=wed_8.timestamp())
        assert modes.current(conn, now=wed_8.timestamp() + 600) == "photo"
        assert modes.current(conn, now=sat_8.timestamp() + 3600) == "dashboard"


def test_schedules_from_phone(users):
    with phone_client() as c:
        login(c, "Dad", "secret123")
        tok = csrf(c)
        c.post("/schedules", data={"name": "Evening photos", "mode": "photo", "start": "18:00", "end": "21:00",
                                   "days": ["5", "6"], "csrf_token": tok})
        page = c.get("/settings").text
        assert "Evening photos" in page and "Sat Sun" in page
    with db.get_conn() as conn:
        sid = schedules.all_schedules(conn)[0]["id"]
    with phone_client() as c:
        login(c, "Dad", "secret123")
        c.post(f"/schedules/{sid}", data={"action": "delete", "csrf_token": csrf(c)})
    with db.get_conn() as conn:
        assert schedules.all_schedules(conn) == []
