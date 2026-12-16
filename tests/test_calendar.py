import re
from datetime import date, datetime, timedelta

from app import calendar, calsync, db
from tests.test_app import kiosk_client, login, phone_client

TODAY = date.today()


def csrf(c, path="/calendar"):
    return re.search(r'name="csrf_token" value="([^"]+)"', c.get(path).text).group(1)


def test_parse_form():
    assert calendar.parse_form("2030-01-02", "", "") == ("2030-01-02", None, True)
    assert calendar.parse_form("2030-01-02", "09:30", "10:15") == ("2030-01-02T09:30", "2030-01-02T10:15", False)
    assert calendar.parse_form("2030-01-02", "09:30", "08:00") == ("2030-01-02T09:30", None, False)
    assert calendar.parse_form("bad", "", "") is None


def test_add_edit_delete_event_and_show_on_kiosk(users):
    day = (TODAY + timedelta(days=1)).isoformat()
    with phone_client() as c:
        login(c)
        token = csrf(c)
        c.post("/calendar", data={"title": "Doctor", "day": day, "start_time": "10:00", "csrf_token": token})
        page = c.get("/calendar").text
        assert "Doctor" in page and "Tomorrow" in page and "10 AM" in page
        with kiosk_client() as k:
            assert "Doctor" in k.get("/display/events").text
        c.post("/calendar/1", data={"title": "Dentist", "day": day, "start_time": "", "csrf_token": token})
        page = c.get("/calendar").text
        assert "Dentist" in page and "All day" in page
        c.post("/calendar/1/delete", data={"csrf_token": token})
        assert "Dentist" not in c.get("/calendar").text


def test_event_post_requires_csrf(users):
    with phone_client() as c:
        login(c)
        r = c.post("/calendar", data={"title": "X", "day": TODAY.isoformat(), "csrf_token": "bad"},
                   follow_redirects=False)
        assert r.headers["location"] == "/login"


def test_finished_events_today_are_hidden():
    with db.get_conn() as conn:
        calendar.create(conn, "Breakfast", f"{TODAY}T07:00", f"{TODAY}T08:00", False, None, None)
        calendar.create(conn, "Dinner", f"{TODAY}T19:00", None, False, None, None)
        items = calendar.agenda(conn, TODAY, 1, now=datetime.combine(TODAY, datetime.min.time()).replace(hour=12))
    assert [i["title"] for i in items] == ["Dinner"]


ICS = f"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//test//EN
BEGIN:VEVENT
UID:weekly@test
DTSTART:{TODAY.strftime('%Y%m%d')}T150000Z
DTEND:{TODAY.strftime('%Y%m%d')}T160000Z
RRULE:FREQ=WEEKLY;COUNT=3
SUMMARY:Weekly call
END:VEVENT
BEGIN:VEVENT
UID:holiday@test
DTSTART;VALUE=DATE:{(TODAY + timedelta(days=2)).strftime('%Y%m%d')}
DTEND;VALUE=DATE:{(TODAY + timedelta(days=4)).strftime('%Y%m%d')}
SUMMARY:Trip
END:VEVENT
BEGIN:VEVENT
UID:gone@test
DTSTART:{TODAY.strftime('%Y%m%d')}T170000Z
STATUS:CANCELLED
SUMMARY:Cancelled thing
END:VEVENT
END:VCALENDAR
""".encode()


def test_parse_expands_recurrence_and_multiday():
    rows = calsync.parse(ICS, TODAY, 30)
    titles = [r["title"] for r in rows]
    assert titles.count("Weekly call") == 3
    assert titles.count("Trip") == 2           # two days, both shown
    assert "Cancelled thing" not in titles


def test_sync_success_then_failure_keeps_old_copy():
    url = "https://calendar.example/secret-token/basic.ics"
    with db.get_conn() as conn:
        assert calsync.sync_one(conn, "GOOGLE_ICAL_URL_1", url, "Mom", "#123456", fetcher=lambda u: ICS) is None
        n = conn.execute("SELECT COUNT(*) FROM calendar_cache").fetchone()[0]

        def boom(u):
            raise OSError(f"cannot reach {u}")
        err = calsync.sync_one(conn, "GOOGLE_ICAL_URL_1", url, "Mom", "#123456", fetcher=boom)
        assert err and "secret-token" not in err          # the secret URL is never recorded
        assert conn.execute("SELECT COUNT(*) FROM calendar_cache").fetchone()[0] == n
        stored = conn.execute("SELECT last_error FROM calendar_sync").fetchone()[0]
        assert "secret-token" not in stored


def test_google_events_are_read_only_on_phone(users):
    with db.get_conn() as conn:
        calsync.sync_one(conn, "GOOGLE_ICAL_URL_1", "u", "Mom", "#123456", fetcher=lambda u: ICS)
    with phone_client() as c:
        login(c)
        page = c.get("/calendar").text
    assert "Weekly call" in page
    assert 'href="/calendar/weekly@test' not in page


def test_event_without_end_lasts_one_hour():
    with db.get_conn() as conn:
        calendar.create(conn, "Call", f"{TODAY}T10:00", None, False, None, None)
        noon = datetime.combine(TODAY, datetime.min.time())
        assert calendar.agenda(conn, TODAY, 1, now=noon.replace(hour=10, minute=30))
        assert not calendar.agenda(conn, TODAY, 1, now=noon.replace(hour=11, minute=5))
