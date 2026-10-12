"""LoginGuard - Business-Logik (regelbasiert, ohne Web-Framework).

Prueft einen Login auf Auffaelligkeiten:
  * Impossible Travel (Distanz / Zeit zum vorherigen Login)
  * unbekanntes Geraet
  * nicht erkennbares Land (Reisepruefung nicht moeglich)
  * viele fehlgeschlagene Versuche

Die Funktion `bewerte_login` ist reine Python-Logik und wird von main.py
(FastAPI) und von den Tests direkt verwendet.
"""
from __future__ import annotations

from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Optional

# ---------------------------------------------------------------------------
# Konfiguration (bewusst als Konstanten, damit sie leicht anpassbar sind)
# ---------------------------------------------------------------------------
MAX_SPEED_KMH = 900.0            # schneller als ein Linienflugzeug = unmoeglich
MIN_DISTANCE_PRECISE_KM = 100.0  # Mindestdistanz bei exakten Koordinaten
MIN_DISTANCE_CENTROID_KM = 1000.0  # Laenderschwerpunkte sind grob -> hoehere Huerde
MIN_TRAVEL_HOURS = 1 / 60        # Zeitdifferenz nach unten begrenzen (1 Minute)

WEIGHTS = {
    "impossible_travel": 0.70,
    "unknown_device": 0.20,
    "unknown_country": 0.20,         # nicht pruefbar = nicht vertrauenswuerdig
    "many_failed_attempts_high": 0.30,
    "many_failed_attempts_medium": 0.15,
}
THRESHOLD_BLOCK = 0.70
THRESHOLD_MFA = 0.20

# Alle Laender mit grobem Schwerpunkt: ISO-Code | englischer Name | Breite | Laenge
_COUNTRY_DATA = """
AF|Afghanistan|33.9|67.7
AL|Albania|41.2|20.2
DZ|Algeria|28.0|1.7
AD|Andorra|42.5|1.5
AO|Angola|-11.2|17.9
AG|Antigua and Barbuda|17.1|-61.8
AR|Argentina|-38.4|-63.6
AM|Armenia|40.1|45.0
AU|Australia|-25.3|133.8
AT|Austria|47.5|14.6
AZ|Azerbaijan|40.1|47.6
BS|Bahamas|25.0|-77.4
BH|Bahrain|26.0|50.6
BD|Bangladesh|23.7|90.4
BB|Barbados|13.2|-59.5
BY|Belarus|53.7|27.9
BE|Belgium|50.6|4.7
BZ|Belize|17.2|-88.5
BJ|Benin|9.3|2.3
BT|Bhutan|27.5|90.4
BO|Bolivia|-16.3|-63.6
BA|Bosnia and Herzegovina|43.9|17.7
BW|Botswana|-22.3|24.7
BR|Brazil|-14.2|-51.9
BN|Brunei|4.5|114.7
BG|Bulgaria|42.7|25.5
BF|Burkina Faso|12.2|-1.6
BI|Burundi|-3.4|29.9
CV|Cabo Verde|16.0|-24.0
KH|Cambodia|12.6|104.9
CM|Cameroon|7.4|12.4
CA|Canada|56.1|-106.3
CF|Central African Republic|6.6|20.9
TD|Chad|15.5|18.7
CL|Chile|-35.7|-71.5
CN|China|35.9|104.2
CO|Colombia|4.6|-74.3
KM|Comoros|-11.9|43.9
CG|Congo|-0.2|15.8
CD|Democratic Republic of the Congo|-4.0|21.8
CR|Costa Rica|9.7|-83.8
CI|Cote d'Ivoire|7.5|-5.5
HR|Croatia|45.1|15.2
CU|Cuba|21.5|-77.8
CY|Cyprus|35.1|33.4
CZ|Czechia|49.8|15.5
DK|Denmark|56.3|9.5
DJ|Djibouti|11.8|42.6
DM|Dominica|15.4|-61.4
DO|Dominican Republic|18.7|-70.2
EC|Ecuador|-1.8|-78.2
EG|Egypt|26.8|30.8
SV|El Salvador|13.8|-88.9
GQ|Equatorial Guinea|1.7|10.3
ER|Eritrea|15.2|39.8
EE|Estonia|58.6|25.0
SZ|Eswatini|-26.5|31.5
ET|Ethiopia|9.1|40.5
FJ|Fiji|-17.7|178.1
FI|Finland|61.9|25.7
FR|France|46.6|2.2
GA|Gabon|-0.8|11.6
GM|Gambia|13.4|-15.3
GE|Georgia|42.3|43.4
DE|Germany|51.2|10.4
GH|Ghana|7.9|-1.0
GR|Greece|39.1|21.8
GD|Grenada|12.1|-61.7
GT|Guatemala|15.8|-90.2
GN|Guinea|9.9|-9.7
GW|Guinea-Bissau|11.8|-15.2
GY|Guyana|4.9|-58.9
HT|Haiti|19.0|-72.3
HN|Honduras|15.2|-86.2
HK|Hong Kong|22.3|114.2
HU|Hungary|47.2|19.5
IS|Iceland|64.9|-19.0
IN|India|20.6|78.9
ID|Indonesia|-0.8|113.9
IR|Iran|32.4|53.7
IQ|Iraq|33.2|43.7
IE|Ireland|53.4|-8.2
IL|Israel|31.0|34.9
IT|Italy|41.9|12.6
JM|Jamaica|18.1|-77.3
JP|Japan|36.2|138.3
JO|Jordan|30.6|36.2
KZ|Kazakhstan|48.0|66.9
KE|Kenya|0.0|37.9
KI|Kiribati|1.9|-157.4
XK|Kosovo|42.6|20.9
KW|Kuwait|29.3|47.5
KG|Kyrgyzstan|41.2|74.8
LA|Laos|19.9|102.5
LV|Latvia|56.9|24.6
LB|Lebanon|33.9|35.9
LS|Lesotho|-29.6|28.2
LR|Liberia|6.4|-9.4
LY|Libya|26.3|17.2
LI|Liechtenstein|47.2|9.6
LT|Lithuania|55.2|23.9
LU|Luxembourg|49.8|6.1
MG|Madagascar|-18.8|46.9
MW|Malawi|-13.3|34.3
MY|Malaysia|4.2|102.0
MV|Maldives|3.2|73.2
ML|Mali|17.6|-4.0
MT|Malta|35.9|14.4
MH|Marshall Islands|7.1|171.2
MR|Mauritania|21.0|-10.9
MU|Mauritius|-20.3|57.6
MX|Mexico|23.6|-102.6
FM|Micronesia|7.4|150.6
MD|Moldova|47.4|28.4
MC|Monaco|43.7|7.4
MN|Mongolia|46.9|103.8
ME|Montenegro|42.7|19.4
MA|Morocco|31.8|-7.1
MZ|Mozambique|-18.7|35.5
MM|Myanmar|21.9|96.0
NA|Namibia|-23.0|18.5
NR|Nauru|-0.5|166.9
NP|Nepal|28.4|84.1
NL|Netherlands|52.1|5.3
NZ|New Zealand|-40.9|174.9
NI|Nicaragua|12.9|-85.2
NE|Niger|17.6|8.1
NG|Nigeria|9.1|8.7
KP|North Korea|40.3|127.5
MK|North Macedonia|41.6|21.7
NO|Norway|60.5|8.5
OM|Oman|21.5|55.9
PK|Pakistan|30.4|69.3
PW|Palau|7.5|134.6
PS|Palestine|31.95|35.2
PA|Panama|8.5|-80.8
PG|Papua New Guinea|-6.3|144.0
PY|Paraguay|-23.4|-58.4
PE|Peru|-9.2|-75.0
PH|Philippines|12.9|121.8
PL|Poland|51.9|19.1
PT|Portugal|39.4|-8.2
QA|Qatar|25.4|51.2
RO|Romania|45.9|25.0
RU|Russia|61.5|105.3
RW|Rwanda|-1.9|29.9
KN|Saint Kitts and Nevis|17.4|-62.8
LC|Saint Lucia|13.9|-61.0
VC|Saint Vincent and the Grenadines|13.0|-61.3
WS|Samoa|-13.8|-172.1
SM|San Marino|43.9|12.5
ST|Sao Tome and Principe|0.2|6.6
SA|Saudi Arabia|23.9|45.1
SN|Senegal|14.5|-14.5
RS|Serbia|44.0|21.0
SC|Seychelles|-4.7|55.5
SL|Sierra Leone|8.5|-11.8
SG|Singapore|1.35|103.8
SK|Slovakia|48.7|19.7
SI|Slovenia|46.2|15.0
SB|Solomon Islands|-9.6|160.2
SO|Somalia|5.2|46.2
ZA|South Africa|-30.6|22.9
KR|South Korea|35.9|127.8
SS|South Sudan|6.9|31.3
ES|Spain|40.4|-3.7
LK|Sri Lanka|7.9|80.8
SD|Sudan|12.9|30.2
SR|Suriname|3.9|-56.0
SE|Sweden|60.1|18.6
CH|Switzerland|46.8|8.2
SY|Syria|34.8|39.0
TW|Taiwan|23.7|121.0
TJ|Tajikistan|38.9|71.3
TZ|Tanzania|-6.4|34.9
TH|Thailand|15.9|101.0
TL|Timor-Leste|-8.9|125.7
TG|Togo|8.6|0.8
TO|Tonga|-21.2|-175.2
TT|Trinidad and Tobago|10.7|-61.2
TN|Tunisia|33.9|9.5
TR|Turkey|39.0|35.2
TM|Turkmenistan|39.0|59.6
TV|Tuvalu|-7.1|177.6
UG|Uganda|1.4|32.3
UA|Ukraine|48.4|31.2
AE|United Arab Emirates|23.4|53.8
GB|United Kingdom|54.0|-2.0
US|United States|39.8|-98.6
UY|Uruguay|-32.5|-55.8
UZ|Uzbekistan|41.4|64.6
VU|Vanuatu|-15.4|167.0
VA|Vatican City|41.9|12.45
VE|Venezuela|6.4|-66.6
VN|Vietnam|14.1|108.3
YE|Yemen|15.6|48.5
ZM|Zambia|-13.1|27.8
ZW|Zimbabwe|-19.0|29.2
"""
_COUNTRIES = [(c, n, float(la), float(lo))
              for c, n, la, lo in (row.split("|") for row in _COUNTRY_DATA.strip().splitlines())]
_BY_CODE = {c[0]: (c[2], c[3]) for c in _COUNTRIES}
_NAME_TO_CODE = {c[1].lower(): c[0] for c in _COUNTRIES}
# haeufige Alternativnamen (deutsch und umgangssprachlich)
_NAME_TO_CODE.update({
    "schweiz": "CH", "deutschland": "DE", "oesterreich": "AT", "österreich": "AT",
    "frankreich": "FR", "italien": "IT", "spanien": "ES", "usa": "US",
    "vereinigte staaten": "US", "uk": "GB", "grossbritannien": "GB", "großbritannien": "GB",
    "vereinigtes königreich": "GB", "singapur": "SG", "russland": "RU", "türkei": "TR",
    "niederlande": "NL", "indien": "IN", "brasilien": "BR", "ägypten": "EG", "tschechien": "CZ",
    "south korea": "KR", "korea": "KR", "ivory coast": "CI", "cote d’ivoire": "CI",
})


def country_code(country: str) -> Optional[str]:
    """Wandelt 'CH' oder 'Switzerland' in den ISO-Code um (None = unbekannt)."""
    value = country.strip()
    if value.upper() in _BY_CODE:
        return value.upper()
    return _NAME_TO_CODE.get(value.lower())


def _as_utc(dt: datetime) -> datetime:
    """Zeitstempel ohne Zeitzone werden als UTC interpretiert."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Grosskreis-Distanz zwischen zwei Koordinaten in km."""
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(a))


def _position(country: str, lat: Optional[float], lon: Optional[float]):
    """Liefert (lat, lon, exakt) oder None, wenn keine Position bestimmbar ist."""
    if lat is not None and lon is not None:
        return lat, lon, True
    code = country_code(country)
    if code:
        return (*_BY_CODE[code], False)
    return None


def bewerte_login(
    *,
    login_time: datetime,
    country: str,
    device: str,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    known_devices: Optional[list[str]] = None,
    failed_attempts: int = 0,
    prev_time: Optional[datetime] = None,
    prev_country: Optional[str] = None,
    prev_latitude: Optional[float] = None,
    prev_longitude: Optional[float] = None,
) -> dict:
    """Bewertet einen Login und gibt reasons, risk_score und Empfehlung zurueck."""
    reasons: list[dict] = []
    score = 0.0
    metrics: dict = {"distance_km": None, "minutes_since_previous": None, "speed_kmh": None}

    cur = _position(country, latitude, longitude)
    has_prev = prev_time is not None and prev_country is not None
    prev = _position(prev_country, prev_latitude, prev_longitude) if has_prev else None

    # 1) Impossible Travel -------------------------------------------------
    if has_prev:
        hours = (_as_utc(login_time) - _as_utc(prev_time)).total_seconds() / 3600
        if hours < 0:
            raise ValueError("login_time liegt vor dem vorherigen Login (previous_login.login_time).")
        metrics["minutes_since_previous"] = round(hours * 60, 1)

        if cur and prev:
            km = haversine_km(cur[0], cur[1], prev[0], prev[1])
            speed = km / max(hours, MIN_TRAVEL_HOURS)
            metrics["distance_km"] = round(km)
            metrics["speed_kmh"] = round(speed)
            precise = cur[2] and prev[2]
            min_km = MIN_DISTANCE_PRECISE_KM if precise else MIN_DISTANCE_CENTROID_KM
            if km >= min_km and speed > MAX_SPEED_KMH:
                reasons.append({
                    "type": "impossible_travel",
                    "severity": "critical",
                    "detail": f"{round(km)} km in {round(hours * 60)} min "
                              f"({prev_country} -> {country}), ca. {round(speed)} km/h",
                })
                score += WEIGHTS["impossible_travel"]

    # 1b) Land nicht erkennbar: Reisepruefung unmoeglich -> lieber vorsichtig sein
    unknown = []
    if cur is None:
        unknown.append(country)
    if has_prev and prev is None:
        unknown.append(prev_country)
    if unknown:
        reasons.append({
            "type": "unknown_country",
            "severity": "medium",
            "detail": "Land nicht erkannt: " + ", ".join(unknown) + " (Reisepruefung nicht moeglich)",
        })
        score += WEIGHTS["unknown_country"]

    # 2) Unbekanntes Geraet (nur sinnvoll, wenn es eine Geraete-Historie gibt) -
    if known_devices and device not in known_devices:
        reasons.append({
            "type": "unknown_device",
            "severity": "medium",
            "detail": "Geraet ist fuer diesen Benutzer noch nicht bekannt",
        })
        score += WEIGHTS["unknown_device"]

    # 3) Viele fehlgeschlagene Versuche -----------------------------------------
    if failed_attempts >= 5:
        reasons.append({"type": "many_failed_attempts", "severity": "high",
                        "detail": f"{failed_attempts} fehlgeschlagene Versuche vor dem Login"})
        score += WEIGHTS["many_failed_attempts_high"]
    elif failed_attempts >= 3:
        reasons.append({"type": "many_failed_attempts", "severity": "medium",
                        "detail": f"{failed_attempts} fehlgeschlagene Versuche vor dem Login"})
        score += WEIGHTS["many_failed_attempts_medium"]

    score = min(round(score, 2), 1.0)
    if score >= THRESHOLD_BLOCK:
        action = "block_and_verify"
    elif score >= THRESHOLD_MFA:
        action = "require_mfa"
    else:
        action = "allow"

    return {
        "anomaly_detected": bool(reasons),
        "reasons": reasons,
        "risk_score": score,
        "recommended_action": action,
        "metrics": metrics,
    }
