"""Sentinel-2 history of a land from Microsoft's Planetary Computer (public, no account or key).

The land is stored as a point and an area, so a square of that area around the point stands in for the field.
NDVI shows how dense and green the plants are, not why: it does not diagnose disease or nutrient lack.
The warning thresholds below are this project's own rule of thumb, not from an agronomy source.
"""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache
from urllib.parse import urlencode

import httpx

from agri import cache

API = "https://planetarycomputer.microsoft.com/api"
DAYS = 365  # reaches back over the last Boro, Aus and Aman
SATELLITE_TTL_S = 26 * 3600  # keyed by day; a little over a day so the key outlives the date it is for
DECIMAL_M2 = 40.4686
MIN_SIDE_M = 30  # three 10 m pixels across
MIN_CONTEXT_M = 400  # the pictures show the neighbourhood, so the farmer can find the field
# processing baseline 04.00 (2022) added 1000 to every stored band value
EXPRESSIONS = ("(B08-B04)/(B08+B04-2000)", "(B03-B08)/(B03+B08-2000)", "where((SCL==3)|((SCL>=8)&(SCL<=10)),1,0)")
MAX_CLOUD_ON_FIELD = 0.2
DROP = 0.15
BEHIND, AROUND_GROWING = 0.1, 0.35  # NDVI below the neighbourhood, and what counts as the neighbourhood growing
BARE, DENSE, TREND = 0.2, 0.55, 0.05  # NDVI limits of the plain-language states
MIN_PERIOD_DAYS = 15
RECENT_DAYS = 30
PLANTS = 0.3  # NDVI that means a crop or other plants were standing
FLOOD_LOOKBACK_DAYS, WATERLOG_DAYS, PEAK_DAYS = 45, 14, 40
RIPENING_DAYS = 35  # before harvest the leaves turn yellow and NDVI falls by itself


def side_m(area_decimal: float) -> int:
    return max(MIN_SIDE_M, round(math.sqrt(area_decimal * DECIMAL_M2)))


def _square(lat: float, lon: float, side: float) -> list[list[float]]:
    dy = side / 111_320 / 2
    dx = dy / math.cos(math.radians(lat))
    ring = [[lon - dx, lat - dy], [lon + dx, lat - dy], [lon + dx, lat + dy], [lon - dx, lat + dy], [lon - dx, lat - dy]]
    return ring


def field_square(lat: float, lon: float, area_decimal: float) -> dict:
    ring = _square(lat, lon, max(MIN_SIDE_M, math.sqrt(area_decimal * DECIMAL_M2)))
    return {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [ring]}}


def context_m(area_decimal: float) -> int:
    return max(MIN_CONTEXT_M, side_m(area_decimal) * 5)


def images(lat: float, lon: float, item: str, width_m: float) -> dict:
    """Public PNG links of one image around the land: true colour, and NDVI from red (bare) to green (dense)."""
    ring = _square(lat, lon, width_m)
    bbox = ",".join(f"{v:.6f}" for v in (*ring[0], *ring[2]))
    base = f"{API}/data/v1/item/bbox/{bbox}/512x512.png?"
    which = {"collection": "sentinel-2-l2a", "item": item}
    return {
        "image": base + urlencode({**which, "assets": "visual", "asset_bidx": "visual|1,2,3"}),
        "ndvi_image": base + urlencode({**which, "expression": EXPRESSIONS[0], "asset_as_band": "true",
                                        "rescale": "0,0.8", "colormap_name": "rdylgn"}),
    }


def observation(taken: str, stats: dict) -> dict | None:
    """One image's numbers, or None when cloud or shadow covers the field."""
    ndvi, ndwi, cloud = (s["mean"] for s in stats.values())
    if cloud is None or ndvi is None or ndwi is None or cloud > MAX_CLOUD_ON_FIELD:  # None: the tile ends before the field
        return None
    return {"date": taken[:10], "ndvi": round(ndvi, 3), "ndwi": round(ndwi, 3)}


def _smooth(values: list[float]) -> list[float]:
    """Median of each value and its neighbours, so one hazy image does not look like a change."""
    n = len(values)
    return [sorted(values[max(0, min(i - 1, n - 3)):][:3])[min(1, n - 1)] for i in range(n)]


def with_states(points: list[dict]) -> list[dict]:
    """Adds `state`: water, bare, dense, growing, falling or some (little change). A rule of thumb, not a classifier."""
    ndvi = _smooth([p["ndvi"] for p in points])
    ndwi = _smooth([p["ndwi"] for p in points])
    out = []
    for i, p in enumerate(points):
        change = ndvi[min(i + 2, len(points) - 1)] - ndvi[max(i - 2, 0)]
        if ndwi[i] > 0:
            state = "water"
        elif ndvi[i] >= DENSE:
            state = "dense"
        elif ndvi[i] < BARE:
            state = "bare"
        else:
            state = "growing" if change > TREND else "falling" if change < -TREND else "some"
        out.append({**p, "state": state})
    return out


def periods(points: list[dict]) -> list[dict]:
    """The year as stretches of one state. A stretch of a few days joins the one before it; the latest always shows."""
    out: list[dict] = []
    for run in _runs([{"state": p["state"], "from": p["date"], "to": p["date"]} for p in points]):
        if out and (date.fromisoformat(run["from"]) - date.fromisoformat(out[-1]["from"])).days < MIN_PERIOD_DAYS:
            out[-1] = {**run, "from": out[-1]["from"]}  # the one before was the short one
        else:
            out.append(run)
    return _runs(out)


def _runs(stretches: list[dict]) -> list[dict]:
    """Neighbours of the same state made one."""
    out: list[dict] = []
    for s in stretches:
        if out and out[-1]["state"] == s["state"]:
            out[-1] = {**out[-1], "to": s["to"]}
        else:
            out.append(s)
    return out


def with_risks(points: list[dict], harvest: date | None) -> list[dict]:
    """Adds `risks` to each image, using only that image and earlier ones: what would have been said that day.

    flood: water where there were plants within FLOOD_LOOKBACK_DAYS. waterlogging: water in every clear image for
    WATERLOG_DAYS. decline: the last two images both well below the recent peak, and harvest is not near.
    """
    days = [date.fromisoformat(p["date"]) for p in points]
    wet = [p["ndwi"] > 0 for p in points]
    out, wet_since = [], None
    for i, p in enumerate(points):
        wet_since = (wet_since or days[i]) if wet[i] else None
        risks = []
        if wet[i]:
            if any(not wet[j] and points[j]["ndvi"] >= PLANTS and (days[i] - days[j]).days <= FLOOD_LOOKBACK_DAYS for j in range(i)):
                risks.append("flood")
            if (days[i] - wet_since).days >= WATERLOG_DAYS:
                risks.append("waterlogging")
        elif i >= 2 and not wet[i - 1]:
            peak = max((points[j]["ndvi"] for j in range(i - 1) if (days[i - 1] - days[j]).days <= PEAK_DAYS), default=None)
            ripening = harvest is not None and -10 <= (harvest - days[i]).days <= RIPENING_DAYS
            if peak is not None and peak - max(p["ndvi"], points[i - 1]["ndvi"]) >= DROP and not ripening:
                risks.append("decline")
        out.append({**p, "risks": risks})
    return out


def freshness(points: list[dict], today: date) -> str:
    if not points:
        return "no_data"
    return "old" if (today - date.fromisoformat(points[-1]["date"])).days > RECENT_DAYS else "ok"


def is_behind(point: dict, around: float | None) -> bool | None:
    """Thinner than the neighbourhood on the same day. No rice growth curve is assumed: the neighbours may grow
    something else or have planted earlier."""
    if around is None:
        return None
    return around >= AROUND_GROWING and point["ndwi"] <= 0 and around - point["ndvi"] >= BEHIND


@lru_cache(maxsize=64)
def neighbour_ndvi(lat: float, lon: float, width_m: int, item: str) -> float | None:
    """Median NDVI of the square around the land in one image; None when it cannot be read."""
    ring = _square(lat, lon, width_m)
    around = {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [ring]}}
    try:
        r = httpx.post(f"{API}/data/v1/item/statistics", json=around, timeout=60, params={
            "collection": "sentinel-2-l2a", "item": item, "expression": EXPRESSIONS[0], "asset_as_band": "true"})
        r.raise_for_status()
        return round(next(iter(r.json()["properties"]["statistics"].values()))["median"], 3)
    except (httpx.HTTPError, KeyError, TypeError, StopIteration):
        return None


def _one(client: httpx.Client, item: dict, field: dict) -> dict | None:
    r = client.post(f"{API}/data/v1/item/statistics", json=field, params={
        "collection": "sentinel-2-l2a", "item": item["id"], "expression": ";".join(EXPRESSIONS), "asset_as_band": "true"})
    if r.status_code != 200:  # one unreadable image must not lose the whole history
        return None
    seen = observation(item["properties"]["datetime"], r.json()["properties"]["statistics"])
    return seen and {**seen, "item": item["id"]}


@lru_cache(maxsize=64)  # `today` in the key: a new day fetches again
def fetch_points(lat: float, lon: float, area_decimal: float, today: date) -> tuple[dict, ...]:
    key = f"sat:{lat:.5f}:{lon:.5f}:{area_decimal}:{today.isoformat()}"
    shared = cache.get_json(key)  # survives a restart, unlike the lru_cache
    if isinstance(shared, list):
        return tuple(shared)
    points = _fetch_points(lat, lon, area_decimal, today)
    cache.put_json(key, list(points), SATELLITE_TTL_S)
    return points


def _fetch_points(lat: float, lon: float, area_decimal: float, today: date) -> tuple[dict, ...]:
    field = field_square(lat, lon, area_decimal)
    with httpx.Client(timeout=60) as client:
        r = client.post(f"{API}/stac/v1/search", json={
            "collections": ["sentinel-2-l2a"], "intersects": field["geometry"],
            "datetime": f"{today - timedelta(days=DAYS)}T00:00:00Z/{today}T23:59:59Z",
            "query": {"eo:cloud_cover": {"lt": 60}}, "limit": 250,
            "sortby": [{"field": "datetime", "direction": "asc"}]})
        r.raise_for_status()
        clearest: dict[str, dict] = {}  # neighbouring tiles repeat a day
        for item in r.json()["features"]:
            day = item["properties"]["datetime"][:10]
            if day not in clearest or item["properties"]["eo:cloud_cover"] < clearest[day]["properties"]["eo:cloud_cover"]:
                clearest[day] = item
        with ThreadPoolExecutor(max_workers=12) as pool:
            found = pool.map(lambda item: _one(client, item, field), clearest.values())
            return tuple(p for p in found if p)


def land_observation(conn, land: dict, today: date) -> dict:
    """Raises httpx.HTTPError when the satellite service cannot be reached."""
    from agri.domain.calendar import harvest_date

    area, lat, lon = float(land["area_decimal"]), float(land["latitude"]), float(land["longitude"])
    width = context_m(area)
    points = [{**p, **images(lat, lon, p["item"], width)} if "item" in p else p for p in fetch_points(lat, lon, area, today)]
    cyc = conn.execute(
        "select c.expected_harvest_date, c.sowing_date, v.maturity_days from crop_cycles c "
        "left join varieties v on v.variety_id=c.variety_id where c.land_id=%s and c.status='active'", (land["id"],)).fetchone()
    harvest = harvest_date(cyc["expected_harvest_date"], cyc["sowing_date"], cyc["maturity_days"]) if cyc else None
    status = freshness(points, today)
    points = with_risks(with_states(points), harvest)
    risks = points[-1]["risks"] if status == "ok" else []
    around = neighbour_ndvi(lat, lon, width, points[-1]["item"]) if status == "ok" and "item" in points[-1] else None
    behind = is_behind(points[-1], around)
    inspect = bool(risks or behind) if status == "ok" else None
    return {"land_id": str(land["id"]), "side_m": side_m(area), "context_m": width, "status": status, "risks": risks, "behind": behind, "neighbour_ndvi": around,
            "inspect": inspect, "points": points,
            "periods": periods(points)}
