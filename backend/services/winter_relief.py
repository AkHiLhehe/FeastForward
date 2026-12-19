"""Read-only winter prioritisation; no changes to food eligibility or claims."""
from dataclasses import asdict
from datetime import datetime, date, timedelta, timezone
from functools import lru_cache
from math import isfinite
import json
import time
from urllib.parse import urlencode
from urllib.request import urlopen

from models.donation import DonationStatus
from services.matching import matching_service

IST = timezone(timedelta(hours=5, minutes=30))
COLD_THRESHOLD_C = 18.0  # Hackathon prioritisation setting, not a health warning.
WEIGHT = 0.15


@lru_cache(maxsize=128)
def _weather(lat, lon, bucket):
    params = urlencode({"latitude": lat, "longitude": lon,
                        "current": "temperature_2m,apparent_temperature",
                        "daily": "temperature_2m_min", "forecast_days": 1,
                        "timezone": "Asia/Kolkata"})
    try:
        with urlopen("https://api.open-meteo.com/v1/forecast?" + params, timeout=4) as response:
            data = json.loads(response.read(65536))
        current = data["current"]
        temp = float(current["temperature_2m"])
        feels = float(current["apparent_temperature"])
        minimum = float(data["daily"]["temperature_2m_min"][0])
        if not all(isfinite(v) and -90 <= v <= 65 for v in (temp, feels, minimum)):
            raise ValueError("Invalid temperature")
        return {"source": "live", "temperature_c": temp, "apparent_c": feels,
                "minimum_c": minimum, "observed_at_local": current["time"],
                "cold": minimum < COLD_THRESHOLD_C}
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return {"source": "unavailable", "temperature_c": None, "apparent_c": None,
                "minimum_c": None, "observed_at_local": None, "cold": False}


def weather_for(lat, lon, scenario="live"):
    if scenario == "demo":
        return {"source": "demo", "temperature_c": 13, "apparent_c": 11,
                "minimum_c": 10, "observed_at_local": None, "cold": True}
    # Send only an approximate location, not address, identity, or food details.
    return dict(_weather(round(lat, 1), round(lon, 1), int(time.time() // 600)))


def rank_winter(donation, organisations, weather, now=None):
    matches = matching_service.find_eligible_ngos(donation, organisations, now=now)
    by_id = {o.organisation_id: o for o in organisations}
    cold = weather.get("source") in {"live", "demo"} and weather.get("cold") is True
    rows = []
    for match in matches:
        opted = by_id[match.organisation_id].winter_relief
        boost = cold and opted
        score = (1-WEIGHT)*match.total_score + WEIGHT*int(opted) if cold else match.total_score
        rows.append({**asdict(match), "baseline_score": match.total_score,
                     "total_score": round(score, 4), "winter_relief": opted,
                     "winter_priority_applied": boost})
    return sorted(rows, key=lambda row: (-row["total_score"], str(row["organisation_id"])))


def season_bounds(today):
    year = today.year if today.month == 12 else today.year - 1
    return date(year, 12, 1), date(year+1, 3, 1)


def impact(records, today):
    start, end = season_bounds(today)
    # Measure outcomes of listings created in the season, not distribution timestamps.
    rows = [d for d in records if start <= d.created_at.astimezone(IST).date() < end]
    completed = [d for d in rows if d.status == DonationStatus.DISTRIBUTED]
    return {"season_start": start.isoformat(), "season_end_exclusive": end.isoformat(),
            "listings": len(rows), "distributed_servings": sum(d.distributed_servings for d in completed),
            "completed_donations": len(completed),
            "receiving_organisations": len({d.claimed_by for d in completed if d.claimed_by})}


def upcoming_events(today):
    # Calendar reminders, not learned demand forecasts or guaranteed event dates.
    events = []
    for year in (today.year, today.year+1):
        for month, day, title in ((12,25,"Christmas"),(1,1,"New Year"),(1,14,"Pongal planning window")):
            event = date(year, month, day)
            if today <= event <= today+timedelta(days=45):
                events.append({"date": event.isoformat(), "name": title})
    return sorted(events, key=lambda item: item["date"])
