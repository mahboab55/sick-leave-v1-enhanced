from app import app


def assert_status(resp, expected, name):
    if resp.status_code != expected:
        raise AssertionError(f"{name}: expected {expected}, got {resp.status_code}: {resp.data[:200]!r}")

with app.test_client() as client:
    resp = client.get("/")
    assert resp.status_code in (301, 302), "home should redirect to login"

    resp = client.post("/login", data={"username": "admin", "password": "admin123"}, follow_redirects=True)
    assert_status(resp, 200, "login")
    assert "تطبيق".encode("utf-8") in resp.data

    resp = client.post("/api/convert-date", json={"date": "1446-10-20", "source": "hijri"})
    assert_status(resp, 200, "hijri convert")
    data = resp.get_json()
    assert data["ok"] and data["gregorian"] == "18-04-2025", data

    resp = client.post("/api/convert-date", json={"date": "18-04-2025", "source": "gregorian"})
    assert_status(resp, 200, "gregorian convert")
    data = resp.get_json()
    assert data["ok"] and data["hijri"] == "1446-10-20", data

    resp = client.post("/api/translate", json={"text": "طبيب عام", "field": "physician_title"})
    assert_status(resp, 200, "translate")
    data = resp.get_json()
    assert data["ok"] and data["translation"], data

    resp = client.get("/admin/users")
    assert_status(resp, 200, "admin users")
    assert "إدارة المستخدمين".encode("utf-8") in resp.data

print("SMOKE_TEST_OK")
