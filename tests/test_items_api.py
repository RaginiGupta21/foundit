import io
import threading

from PIL import Image

from tests.conftest import base_form, photo_bytes


def test_create_and_read_public_view_hides_private_fields(client, make_item):
    it = make_item("found", image=photo_bytes())
    assert it["manage_token"] and it["is_owner"]
    pub = client.get(f"/api/items/{it['id']}").json()
    for secret in ("reporter_contact", "verification_answer", "manage_token", "reporter_name"):
        assert secret not in pub
    assert pub["verification_question"] == "What is the wallpaper?" and not pub["is_owner"]
    own = client.get(f"/api/items/{it['id']}", headers={"X-Manage-Token": it["manage_token"]}).json()
    assert own["is_owner"] and own["verification_answer"] == "mountain lake" and own["reporter_contact"]


def test_validation_errors(client):
    def bad(**o):
        d = base_form("lost")
        d.update(o)
        return client.post("/api/items", data=d)
    assert bad(title="ab").status_code == 400
    assert bad(category="Spaceship").status_code == 400
    assert bad(zone_id="999").status_code == 400
    assert bad(event_date="2999-01-01").status_code == 400
    assert bad(kind="stolen").status_code == 400
    f = base_form("found")
    f.pop("verification_question")
    assert client.post("/api/items", data=f).status_code == 400          # found needs a question


def test_honeypot_blocks_bots(client):
    assert client.post("/api/items", data=base_form("lost", website="http://spam")).status_code == 400


def test_upload_rejects_non_images_and_wrong_format(client):
    r = client.post("/api/items", data=base_form("lost"), files={"image": ("x.jpg", b"not an image", "image/jpeg")})
    assert r.status_code == 400
    gif = io.BytesIO()
    Image.new("RGB", (10, 10)).save(gif, "GIF")
    r = client.post("/api/items", data=base_form("lost"), files={"image": ("x.gif", gif.getvalue(), "image/gif")})
    assert r.status_code == 400


def test_upload_size_limit(client):
    r = client.post("/api/items", data=base_form("lost"), files={"image": ("x.jpg", b"\0" * (6 * 1024 * 1024), "image/jpeg")})
    assert r.status_code == 400 and "large" in r.json()["detail"]


def test_exif_gps_is_stripped_and_image_is_reencoded(client, make_item):
    img = Image.new("RGB", (400, 300), (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "SecretPhoneMaker"
    exif[0x8825] = {1: "N", 2: (12.0, 0.0, 0.0), 3: "E", 4: (77.0, 0.0, 0.0)}   # GPS IFD
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    assert b"SecretPhoneMaker" in buf.getvalue()
    it = make_item("lost", image=buf.getvalue())
    served = client.get(it["image_url"]).content
    out = Image.open(io.BytesIO(served))
    assert len(out.getexif()) == 0 and b"SecretPhoneMaker" not in served
    assert client.get(it["thumb_url"]).status_code == 200


def test_sensitive_category_ignores_photo_and_hides_details(client, make_item):
    it = make_item("lost", image=photo_bytes(), category="ID/Documents", title="Aditi Sharma student ID",
                   description="roll number 20CS104", reporter_contact="a@b.c")
    assert it["image_ignored"] and not it["has_image"]
    pub = client.get(f"/api/items/{it['id']}").json()
    assert "Aditi" not in pub["title"] and "20CS104" not in pub["description"] and pub["sensitive"]
    own = client.get(f"/api/items/{it['id']}", headers={"X-Manage-Token": it["manage_token"]}).json()
    assert "Aditi" in own["title"]
    listing = client.get("/api/items").json()["items"]
    assert all("Aditi" not in i["title"] for i in listing)
    assert client.get("/api/items", params={"q": "Aditi"}).json()["total"] == 0      # no search oracle


def test_listing_filters_search_and_pagination(client, make_item):
    make_item("lost", title="Red Nike backpack", category="Bag", color="red", brand="Nike", zone_id="5")
    make_item("found", title="Blue bottle", category="Bottle", color="blue", brand="Milton", zone_id="9")
    make_item("found", title="Black wallet", category="Wallet", color="black", zone_id="3")
    L = lambda **p: client.get("/api/items", params=p).json()
    assert L()["total"] == 3
    assert L(kind="found")["total"] == 2 and L(kind="lost")["total"] == 1
    assert L(category="Bag")["items"][0]["title"] == "Red Nike backpack"
    assert L(zone_id=9)["total"] == 1
    assert L(q="nike")["total"] == 1 and L(q="blue milton")["total"] == 1 and L(q="zzzz")["total"] == 0
    assert L(date_from="2999-01-01")["total"] == 0
    assert len(L(limit=2)["items"]) == 2 and len(L(limit=2, offset=2)["items"]) == 1


def test_manage_actions_need_token(client, make_item):
    it = make_item("lost")
    h = {"X-Manage-Token": it["manage_token"]}
    assert client.patch(f"/api/items/{it['id']}", json={"title": "x" * 10}).status_code == 403
    assert client.patch(f"/api/items/{it['id']}", json={"title": "Edited title"}, headers={"X-Manage-Token": "wrong"}).status_code == 403
    r = client.patch(f"/api/items/{it['id']}", json={"title": "Edited title"}, headers=h)
    assert r.status_code == 200 and r.json()["title"] == "Edited title"
    assert client.post(f"/api/items/{it['id']}/close", headers=h).json()["status"] == "closed"
    assert client.patch(f"/api/items/{it['id']}", json={"title": "again"}, headers=h).status_code == 409


def test_delete_my_report_removes_files_and_rows(client, make_item):
    from app import config
    it = make_item("lost", image=photo_bytes())
    assert len(list(config.UPLOAD_DIR.glob("*.jpg"))) == 2
    assert client.delete(f"/api/items/{it['id']}", headers={"X-Manage-Token": "nope"}).status_code == 403
    assert client.delete(f"/api/items/{it['id']}", headers={"X-Manage-Token": it["manage_token"]}).json()["deleted"]
    assert client.get(f"/api/items/{it['id']}").status_code == 404
    assert len(list(config.UPLOAD_DIR.glob("*.jpg"))) == 0


def test_timeline_and_flagging(client, make_item):
    it = make_item("lost")
    client.post(f"/api/items/{it['id']}/close", headers={"X-Manage-Token": it["manage_token"]})
    tl = client.get(f"/api/items/{it['id']}/timeline").json()
    assert [e["to"] for e in tl] == ["open", "closed"]
    assert client.post(f"/api/items/{it['id']}/flag", json={"reason": "looks like spam"}).json()["flagged"]


def test_rate_limit_kicks_in(client, monkeypatch):
    from app import config
    from app.deps import reset_rate_limits
    monkeypatch.setattr(config, "RATE_LIMIT_ENABLED", True)
    reset_rate_limits()
    codes = [client.post("/api/items", data=base_form("lost")).status_code for _ in range(22)]
    assert codes.count(201) == 20 and codes[-1] == 429
