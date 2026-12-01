"""RBA Login Data Set (8 GB) -> Stundenwerte fuer Azure ML AutoML (Forecasting).

Aufruf (im Projektordner LoginGuard, venv aktiv):
    python azure/prepare_logins.py data/rba-dataset.csv --peek      # nur Spalten + erste Zeilen ansehen
    python azure/prepare_logins.py data/rba-dataset.csv             # komplette Aufbereitung (dauert einige Minuten)

Ergebnis:
    data/logins_hourly.csv   eine Zeile pro Stunde und Zeitreihe (login_type)
    login_type: successful | failed | attack_ip
"""
import argparse
import sys
import time

import pandas as pd

p = argparse.ArgumentParser()
p.add_argument("csv")
p.add_argument("--peek", action="store_true", help="Nur Spalten und 5 Zeilen zeigen")
p.add_argument("--out", default="data/logins_hourly.csv")
a = p.parse_args()

head = pd.read_csv(a.csv, nrows=5)
if a.peek:
    print("Spalten:")
    for c in head.columns:
        print(f"  - {c}")
    with pd.option_context("display.max_columns", None, "display.width", 220, "display.max_colwidth", 22):
        print("\nErste Zeilen:\n", head.to_string())
    sys.exit()


def finde(*woerter):
    for c in head.columns:
        if all(w in c.lower() for w in woerter):
            return c
    sys.exit(f"Spalte mit {woerter} nicht gefunden. Vorhanden: {list(head.columns)}")


col_time = finde("timestamp")
col_ok = finde("success")
col_attack = finde("attack")
print(f"Spalten: Zeit='{col_time}', Erfolg='{col_ok}', Angreifer-IP='{col_attack}'")


def ist_wahr(s):
    return s.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def zur_stunde(s):
    if pd.api.types.is_numeric_dtype(s):                     # Unix-Zeit in ms oder s
        unit = "ms" if s.dropna().median() > 1e11 else "s"
        return pd.to_datetime(s, unit=unit, errors="coerce").dt.floor("h")
    return pd.to_datetime(s.astype(str).str[:13], format="%Y-%m-%d %H", errors="coerce")  # "2020-02-03 12" -> schnell


teile, n, t0 = [], 0, time.time()
for chunk in pd.read_csv(a.csv, usecols=[col_time, col_ok, col_attack], chunksize=2_000_000):
    h = zur_stunde(chunk[col_time])
    ok = ist_wahr(chunk[col_ok])
    att = ist_wahr(chunk[col_attack])
    df = pd.DataFrame({"hour": h, "successful": ok.astype(int), "failed": (~ok).astype(int), "attack_ip": att.astype(int)})
    teile.append(df.dropna(subset=["hour"]).groupby("hour").sum())
    n += len(chunk)
    print(f"  {n:,} Zeilen gelesen ({time.time() - t0:.0f} s)", end="\r")
print()

agg = pd.concat(teile).groupby(level=0).sum().sort_index()
stunden = pd.date_range(agg.index.min(), agg.index.max(), freq="h")
agg = agg.reindex(stunden, fill_value=0)
agg.index.name = "timestamp"
fehlend = (agg.sum(axis=1) == 0).sum()

# Norwegische Feiertage Feb 2020 - Feb 2021 (Datensatz stammt von einem norwegischen Dienst)
FEIERTAGE_NO = pd.to_datetime([
    "2020-04-09", "2020-04-10", "2020-04-12", "2020-04-13", "2020-05-01", "2020-05-17", "2020-05-21",
    "2020-05-31", "2020-06-01", "2020-12-25", "2020-12-26", "2021-01-01",
])

lang = agg.reset_index().melt(id_vars="timestamp", var_name="login_type", value_name="logins")
ts = lang["timestamp"]
lang["hour_of_day"] = ts.dt.hour
lang["weekday"] = ts.dt.dayofweek               # 0 = Montag
lang["is_weekend"] = (lang["weekday"] >= 5).astype(int)
lang["is_holiday"] = ts.dt.normalize().isin(FEIERTAGE_NO).astype(int)
lang["is_night"] = ts.dt.hour.isin([0, 1, 2, 3, 4, 5]).astype(int)
lang = lang.sort_values(["login_type", "timestamp"])
lang.to_csv(a.out, index=False, date_format="%Y-%m-%d %H:%M:%S")

print(f"\nGespeichert: {a.out}  ({len(lang):,} Zeilen = {len(stunden):,} Stunden x 3 Zeitreihen)")
print(f"Zeitraum: {stunden.min()} bis {stunden.max()}   Stunden ganz ohne Logins: {fehlend}")
print("\nSumme pro Zeitreihe:")
print(agg.sum().to_string())
print("\nMittel pro Stunde:")
print(agg.mean().round(1).to_string())

print("\nBaseline (Wert von vor 1 Woche = 168 Std.), letzte 7 Tage:")
for c in agg.columns:
    y = agg[c]
    t, pr = y.iloc[-168:], y.shift(168).iloc[-168:]
    mae = (t - pr).abs().mean()
    mape = ((t - pr).abs() / t.replace(0, pd.NA)).mean() * 100
    print(f"  {c:11s} MAE={mae:9.1f}  MAPE={mape:6.1f}%")
