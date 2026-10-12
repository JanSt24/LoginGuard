from fastapi.testclient import TestClient

from Code.main import app

client = TestClient(app)

BASE = {
    "user_id": "U-1",
    "login_time": "2026-09-15T14:32:00Z",
    "ip_address": "185.23.44.12",
    "country": "Switzerland",
    "device": "d1",
    "known_devices": ["d1"],
}


def post(**overrides):
    return client.post("/check-login", json={**BASE, **overrides})


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_normal_login_is_allowed():
    r = post(previous_login={"login_time": "2026-09-14T09:00:00Z", "country": "Switzerland"})
    data = r.json()
    assert r.status_code == 200
    assert data["anomaly_detected"] is False
    assert data["recommended_action"] == "allow"
    assert data["risk_score"] == 0.0


def test_impossible_travel_zurich_to_singapore_in_10_minutes():
    r = post(country="Singapore", device="d2",
             previous_login={"login_time": "2026-09-15T14:22:00Z", "country": "Switzerland"})
    data = r.json()
    types = {x["type"] for x in data["reasons"]}
    assert {"impossible_travel", "unknown_device"} <= types
    assert data["risk_score"] == 0.9
    assert data["recommended_action"] == "block_and_verify"


def test_long_flight_is_plausible():
    # Schweiz -> Singapur in 15 Stunden: ca. 10'000 km / 15 h = ~670 km/h
    r = post(country="Singapore",
             previous_login={"login_time": "2026-09-14T23:32:00Z", "country": "CH"})
    assert "impossible_travel" not in {x["type"] for x in r.json()["reasons"]}


def test_neighbour_countries_not_flagged_with_rough_centroids():
    r = post(country="Germany",
             previous_login={"login_time": "2026-09-15T14:22:00Z", "country": "Switzerland"})
    assert r.json()["anomaly_detected"] is False


def test_failed_attempts_levels():
    assert post(failed_attempts=3).json()["reasons"][0]["severity"] == "medium"
    high = post(failed_attempts=7).json()
    assert high["reasons"][0]["severity"] == "high"
    assert high["recommended_action"] == "require_mfa"


def test_no_device_history_means_no_device_flag():
    r = post(known_devices=[], device="brand-new")
    assert r.json()["anomaly_detected"] is False


def test_somalia_is_now_known_and_flagged_as_impossible_travel():
    r = post(country="Somalia",
             previous_login={"login_time": "2026-09-15T14:22:00Z", "country": "Switzerland"})
    types = {x["type"] for x in r.json()["reasons"]}
    assert "impossible_travel" in types
    assert "unknown_country" not in types
    assert r.json()["recommended_action"] == "block_and_verify"


def test_unrecognised_country_is_not_silently_ignored():
    r = post(country="Atlantis",
             previous_login={"login_time": "2026-09-15T14:22:00Z", "country": "Switzerland"})
    data = r.json()
    assert "unknown_country" in {x["type"] for x in data["reasons"]}
    assert data["risk_score"] == 0.2
    assert data["recommended_action"] == "require_mfa"


def test_unrecognised_previous_country_is_flagged():
    r = post(previous_login={"login_time": "2026-09-14T09:00:00Z", "country": "Narnia"})
    assert "unknown_country" in {x["type"] for x in r.json()["reasons"]}


def test_german_country_names_and_codes_are_accepted():
    r = post(country="Singapur",
             previous_login={"login_time": "2026-09-15T14:22:00Z", "country": "schweiz"})
    types = {x["type"] for x in r.json()["reasons"]}
    assert "impossible_travel" in types and "unknown_country" not in types


def test_invalid_ip_is_rejected():
    assert post(ip_address="999.1.1.1").status_code == 422


def test_previous_login_in_the_future_is_rejected():
    r = post(previous_login={"login_time": "2026-09-16T00:00:00Z", "country": "CH"})
    assert r.status_code == 422


def test_naive_timestamps_are_treated_as_utc():
    r = post(login_time="2026-09-15T14:32:00",
             previous_login={"login_time": "2026-09-15T14:22:00Z", "country": "CH"})
    assert r.status_code == 200
