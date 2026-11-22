"""Demo-Faelle fuer LoginGuard: schickt jeden Fall an die API und vergleicht mit der Erwartung.

Aufruf (im Projektordner, venv aktiv):
    python Code/demo_faelle.py                                         # lokal (uvicorn muss laufen)
    python Code/demo_faelle.py https://loginguard-xrby.onrender.com    # Cloud
"""
import sys

import requests

BASE_URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")

BASIS = {
    "user_id": "U-1001",
    "login_time": "2026-11-20T14:32:00Z",
    "ip_address": "85.5.20.14",
    "country": "Switzerland",
    "device": "laptop-reto",
    "known_devices": ["laptop-reto", "handy-reto"],
    "failed_attempts": 0,
}
VORHER_CH_GESTERN = {"login_time": "2026-11-19T09:00:00Z", "country": "Switzerland"}
VORHER_CH_10MIN = {"login_time": "2026-11-20T14:22:00Z", "country": "Switzerland"}

# (Nr, Titel, Aenderungen gegenueber BASIS, erwarteter Status, erwartete Massnahme)
FAELLE = [
    (1, "Normaler Login (gleiches Land, bekanntes Geraet)", {"previous_login": VORHER_CH_GESTERN}, 200, "allow"),
    (2, "Erster Login ohne Historie", {"known_devices": [], "device": "neues-geraet"}, 200, "allow"),
    (3, "Unbekanntes Geraet", {"device": "pc-unbekannt", "previous_login": VORHER_CH_GESTERN}, 200, "require_mfa"),
    (4, "3 Fehlversuche (leicht auffaellig)", {"failed_attempts": 3}, 200, "allow"),
    (5, "7 Fehlversuche (Brute Force?)", {"failed_attempts": 7}, 200, "require_mfa"),
    (6, "Impossible Travel: Schweiz -> Singapur in 10 Min.", {"country": "Singapore", "previous_login": VORHER_CH_10MIN}, 200, "block_and_verify"),
    (7, "Impossible Travel + unbekanntes Geraet", {"country": "Singapore", "device": "pc-unbekannt", "previous_login": VORHER_CH_10MIN}, 200, "block_and_verify"),
    (8, "Plausibler Langstreckenflug: Schweiz -> Singapur in 15 Std.",
        {"country": "Singapore", "previous_login": {"login_time": "2026-11-19T23:32:00Z", "country": "CH"}}, 200, "allow"),
    (9, "Nachbarland: Schweiz -> Deutschland in 10 Min. (kein Fehlalarm)", {"country": "Germany", "previous_login": VORHER_CH_10MIN}, 200, "allow"),
    (10, "Genaue Koordinaten: Zuerich -> Genf in 10 Min.",
        {"latitude": 46.20, "longitude": 6.14,
         "previous_login": {"login_time": "2026-11-20T14:22:00Z", "country": "Switzerland", "latitude": 47.37, "longitude": 8.54}},
        200, "block_and_verify"),
    (11, "Unbekanntes Land (Atlantis)", {"country": "Atlantis", "previous_login": VORHER_CH_10MIN}, 200, "require_mfa"),
    (12, "Deutsche Laendernamen (Schweiz -> Singapur)", {"country": "Singapur", "previous_login": {"login_time": "2026-11-20T14:22:00Z", "country": "schweiz"}}, 200, "block_and_verify"),
    (13, "Worst Case: Impossible Travel + neues Geraet + 7 Fehlversuche",
        {"country": "Brazil", "device": "pc-unbekannt", "failed_attempts": 7, "previous_login": VORHER_CH_10MIN}, 200, "block_and_verify"),
    (14, "IPv6-Adresse wird akzeptiert", {"ip_address": "2001:db8::1"}, 200, "allow"),
    (15, "Ungueltige IP-Adresse", {"ip_address": "999.1.1.1"}, 422, None),
    (16, "Vorheriger Login liegt in der Zukunft", {"previous_login": {"login_time": "2026-11-21T00:00:00Z", "country": "CH"}}, 422, None),
    (17, "Pflichtfeld fehlt (Geraet leer)", {"device": ""}, 422, None),
]


def main():
    print(f"API: {BASE_URL}")
    health = requests.get(f"{BASE_URL}/health", timeout=60)  # render Free-Tier braucht beim Aufwachen etwas Zeit
    print(f"GET /health -> {health.status_code} {health.json()}\n")

    ok = 0
    for nr, titel, aenderung, exp_status, exp_action in FAELLE:
        r = requests.post(f"{BASE_URL}/check-login", json={**BASIS, **aenderung}, timeout=30)
        if r.status_code == 200:
            d = r.json()
            gruende = ", ".join(x["type"] for x in d["reasons"]) or "-"
            ergebnis = f"{d['recommended_action']:17s} Score {d['risk_score']:.2f}  Gruende: {gruende}"
            passt = r.status_code == exp_status and d["recommended_action"] == exp_action
        else:
            ergebnis = f"HTTP {r.status_code} (Eingabe abgelehnt)"
            passt = r.status_code == exp_status
        ok += passt
        print(f"{'OK ' if passt else 'XX '} {nr:2d}. {titel}\n      -> {ergebnis}")
    print(f"\n{ok} von {len(FAELLE)} Faellen wie erwartet.")


if __name__ == "__main__":
    main()
