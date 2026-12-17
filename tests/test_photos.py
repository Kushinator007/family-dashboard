import io
import os

from PIL import Image

from app import photos
from tests.test_app import csrf, kiosk_client, login, phone_client


def jpeg_bytes(size=(3000, 2000), exif_gps=True):
    im = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"          # Make
    if exif_gps:
        exif[0x8825] = {2: (40.0, 44.0, 0.0)}  # GPS IFD
    buf = io.BytesIO()
    im.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def upload(c, files):
    return c.post("/photos", data={"csrf_token": csrf(c)}, files=[("files", f) for f in files],
                  follow_redirects=False)


def test_process_resizes_and_strips_metadata():
    big, thumb, size = photos.process(jpeg_bytes())
    assert size == (1200, 800)
    out = Image.open(io.BytesIO(big))
    assert out.size == (1200, 800) and not out.getexif()
    assert Image.open(io.BytesIO(thumb)).size == photos.THUMB


def test_process_rejects_garbage():
    try:
        photos.process(b"not an image at all")
    except photos.PhotoError:
        pass
    else:
        raise AssertionError("expected PhotoError")


def test_upload_list_view_delete(users):
    with phone_client() as c:
        login(c)
        r = upload(c, [("a.jpg", jpeg_bytes(), "image/jpeg"), ("b.txt", b"hello", "text/plain")])
        assert r.status_code == 303 and "added=1" in r.headers["location"]
        page = c.get(r.headers["location"]).text
        assert "Added 1 photo." in page and "b.txt" in page
        name = page.split("/media/photos/")[1].split('"')[0]
        assert c.get(f"/media/thumbs/{name}").headers["content-type"] == "image/jpeg"
        assert c.get(f"/media/photos/{name}").status_code == 200
    with kiosk_client() as k:
        assert k.get("/display/photos.json").json() == {"photos": [{"url": f"/media/photos/{name}", "fit": "fit"}]}
    with phone_client() as c:
        login(c)
        c.post("/photos/1/fit", data={"fit": "fill", "csrf_token": csrf(c)})
        assert 'class="fill"' in c.get("/photos").text
        c.post("/photos/1/fit", data={"fit": "sideways", "csrf_token": csrf(c)})
    with kiosk_client() as k:
        assert k.get("/display/photos.json").json()["photos"][0]["fit"] == "fill"
        assert k.get(f"/media/photos/{name}").status_code == 200
    with phone_client() as c:
        login(c)
        token = csrf(c)
        c.post("/photos/1/delete", data={"csrf_token": token})
        assert "No photos yet" in c.get("/photos").text
    assert not (photos.photo_dir() / name).exists()


def test_media_needs_login_from_lan(users):
    with phone_client() as c:
        login(c)
        page = c.get(upload(c, [("a.jpg", jpeg_bytes((800, 600)), "image/jpeg")]).headers["location"]).text
        name = page.split("/media/photos/")[1].split('"')[0]
    with phone_client() as anon:
        r = anon.get(f"/media/photos/{name}", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"
    with phone_client() as c:
        login(c)
        assert c.get("/media/photos/../dashboard.db").status_code == 404
        assert c.get("/media/photos/%2e%2e%2fx.jpg").status_code == 404


def test_photos_json_is_kiosk_only(users):
    with phone_client() as c:
        login(c)
        r = c.get("/display/photos.json", follow_redirects=False)
        assert r.status_code == 303


def test_upload_needs_csrf(users):
    with phone_client() as c:
        login(c)
        r = c.post("/photos", data={"csrf_token": "nope"},
                   files=[("files", ("a.jpg", jpeg_bytes((100, 100)), "image/jpeg"))], follow_redirects=False)
        assert r.headers["location"] == "/login"
        assert "No photos yet" in c.get("/photos").text


def test_albums_limit_order_and_screen_lists(users):
    from app import db
    with phone_client() as c:
        login(c, "Mom", "secret123")
        upload(c, [jpeg_bytes((800, 600), exif_gps=False) for _ in range(7)])
        with db.get_conn() as conn:
            ids = [r["id"] for r in photos.all_photos(conn)]
        tok = csrf(c)
        for pid in ids[:6]:
            c.post(f"/photos/{pid}/album", data={"album": "theater", "csrf_token": tok})
        assert "already has 5 photos" in c.get("/photos?album=full").text
        c.post(f"/photos/{ids[0]}/album", data={"album": "background", "csrf_token": tok})
        c.post(f"/photos/{ids[1]}/album", data={"album": "theater", "csrf_token": tok})  # remove
    with db.get_conn() as conn:
        assert photos.album_ids(conn, "theater") == [ids[0], ids[2], ids[3], ids[4]]
    with kiosk_client() as k:
        assert len(k.get("/display/photos.json?album=background").json()["photos"]) == 1
        assert len(k.get("/display/photos.json?album=theater").json()["photos"]) == 4
        assert len(k.get("/display/photos.json?album=nope").json()["photos"]) == 7
