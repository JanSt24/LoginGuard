# LoginGuard

Login-Anomalie-Detektor als lokale REST-API (FastAPI) mit kleiner Web-Oberfläche.

**Input:** Login-Zeit, IP, Land, Gerät, bekannte Geräte, Fehlversuche, vorheriger Login
**Output:** Anomalie-Gründe (z. B. Impossible Travel), Risikoscore (0–1), empfohlene Massnahme (`allow` / `require_mfa` / `block_and_verify`)

## Lokal starten

```bash
python -m venv .venv
.\.venv\Scripts\activate          # Windows PowerShell
source .venv/bin/activate         # macOS/Linux
pip install -r requirements.txt
uvicorn Code.main:app --reload
```

- Web-UI: http://127.0.0.1:8000/
- API-Doku und Testeingabe: http://127.0.0.1:8000/docs
- Endpoint: `POST /check-login`

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Regeln

| Regel | Schweregrad | Gewicht |
|---|---|---|
| Impossible Travel (> 900 km/h) | critical | 0.70 |
| Land nicht erkennbar (Reiseprüfung nicht möglich) | medium | 0.20 |
| Unbekanntes Gerät (nur bei vorhandener Geräte-Historie) | medium | 0.20 |
| 3–4 Fehlversuche / ab 5 Fehlversuchen | medium / high | 0.15 / 0.30 |

Score ≥ 0.70 → `block_and_verify`, ≥ 0.20 → `require_mfa`, sonst `allow`.

## Bekannte Einschränkungen

- Ohne Koordinaten wird mit groben Länderschwerpunkten gerechnet (Mindestdistanz 1000 km, um Nachbarländer nicht fälschlich zu melden).
- VPN und Mobilfunk können Fehlalarme (False Positives) verursachen.
- Zeitstempel ohne Zeitzone werden als UTC interpretiert.
- Es werden keine Login-Daten gespeichert.
