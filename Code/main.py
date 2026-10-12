from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress

from Code.loginguard import bewerte_login

STATIC_DIR = Path(__file__).parent / "static"

# ---------------------------------------------------------------------------
# Eingabe-Schema
# ---------------------------------------------------------------------------
class PreviousLogin(BaseModel):
    login_time: datetime                                  # Zeitpunkt des vorherigen Logins
    country: str                                          # Land (ISO-Code oder englischer Name)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)


class LoginRequest(BaseModel):
    user_id: str = Field(min_length=1)                    # Benutzer-ID
    login_time: datetime                                  # Zeitpunkt des Logins (ISO 8601)
    ip_address: IPvAnyAddress                             # IPv4 oder IPv6, wird validiert
    country: str                                          # Land des Logins (ISO-Code oder englischer Name)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    device: str = Field(min_length=1)                     # Geraete-ID des Logins
    known_devices: list[str] = []                         # bekannte Geraete des Benutzers
    failed_attempts: int = Field(0, ge=0)                 # fehlgeschlagene Versuche vor diesem Login
    previous_login: Optional[PreviousLogin] = None        # vorheriger Login (falls vorhanden)

    model_config = ConfigDict(json_schema_extra={"examples": [{
        "user_id": "U-4521",
        "login_time": "2026-09-15T14:32:00Z",
        "ip_address": "185.23.44.12",
        "country": "Singapore",
        "device": "device-88a2",
        "known_devices": ["device-11c4", "device-77f0"],
        "failed_attempts": 0,
        "previous_login": {"login_time": "2026-09-15T14:22:00Z", "country": "Switzerland"},
    }]})


# ---------------------------------------------------------------------------
# Ausgabe-Schema
# ---------------------------------------------------------------------------
class Reason(BaseModel):
    type: str
    severity: str                                         # low | medium | high | critical
    detail: str


class Metrics(BaseModel):
    distance_km: Optional[int] = None
    minutes_since_previous: Optional[float] = None
    speed_kmh: Optional[int] = None


class LoginResponse(BaseModel):
    anomaly_detected: bool
    reasons: list[Reason]
    risk_score: float                                     # 0.0 - 1.0
    recommended_action: str                               # allow | require_mfa | block_and_verify
    metrics: Metrics


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="LoginGuard API",
    description="Erkennt verdaechtige Logins (z. B. Impossible Travel) und liefert Risikoscore und Empfehlung.",
    version="1.0.0",
)


@app.get("/", include_in_schema=False)
async def ui():
    """Einfache Web-Oberflaeche, die die API per fetch() aufruft."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/check-login", response_model=LoginResponse)
async def check_login(req: LoginRequest):
    prev = req.previous_login
    try:
        result = bewerte_login(
            login_time=req.login_time,
            country=req.country,
            device=req.device,
            latitude=req.latitude,
            longitude=req.longitude,
            known_devices=req.known_devices,
            failed_attempts=req.failed_attempts,
            prev_time=prev.login_time if prev else None,
            prev_country=prev.country if prev else None,
            prev_latitude=prev.latitude if prev else None,
            prev_longitude=prev.longitude if prev else None,
        )
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err))
    return LoginResponse(**result)
