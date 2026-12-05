def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_meta_lists_zones_and_weights(client):
    m = client.get("/api/meta").json()
    assert len(m["zones"]) == 20 and "Phone" in m["categories"]
    assert abs(sum(m["weights"].values()) - 1.0) < 1e-9


def test_security_headers(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_static_assets_and_custom_404(client):
    f = client.get("/fonts/inter-latin-wght-normal.woff2")
    assert f.status_code == 200 and f.headers["content-type"].startswith("font/") and len(f.content) > 10_000
    assert client.get("/js/icons.js").status_code == 200 and client.get("/img/logo.svg").status_code == 200
    for page in ("", "browse.html", "report.html", "item.html", "claim.html", "my.html", "dashboard.html", "about.html", "admin.html", "guide.html"):
        r = client.get("/" + page)
        assert r.status_code == 200 and "/js/theme.js" in r.text and "__HEAD__" not in r.text and "__SCRIPTS__" not in r.text
    for img in ("report", "claims", "approved"):
        assert client.get(f"/img/guide/{img}.webp").status_code == 200
    assert client.get("/js/tour.js").status_code == 200
    r = client.get("/definitely-not-a-page.html")
    assert r.status_code == 404 and "Page not found" in r.text


def test_no_inline_scripts_or_handlers_so_csp_can_stay_strict():
    import pathlib, re
    for f in pathlib.Path("static").glob("*.html"):
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>\s*\S", t), f"inline script in {f.name}"
        assert not re.search(r"\son(click|change|submit|load|error)=", t), f"inline handler in {f.name}"
