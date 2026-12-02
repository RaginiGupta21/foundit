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
