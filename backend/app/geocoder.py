import re
from datetime import datetime
from typing import Any, Dict, Optional, Tuple
import sqlite3
import httpx

from .config import GEOCODER_PROVIDER
from .valuation import haversine_m

# Major Taiwan MRT / TRA transit stations (lat, lng, line, name)
MAJOR_STATIONS = [
    # Taipei / New Taipei MRT
    (25.0478, 121.5170, "板南線/淡水信義線", "台北車站"),
    (25.0416, 121.5437, "板南線/文湖線", "忠孝復興站"),
    (25.0415, 121.5511, "板南線", "忠孝敦化站"),
    (25.0330, 121.5649, "淡水信義線", "台北101/世貿站"),
    (25.0329, 121.5700, "淡水信義線", "象山站"),
    (25.0522, 121.5335, "中和新蘆線/松山新店線", "松江南京站"),
    (25.0519, 121.5440, "文湖線/松山新店線", "南京復興站"),
    (25.0801, 121.5750, "文湖線", "港墘站"),
    (25.0144, 121.4637, "板南線/環狀線", "板橋站"),
    (25.0237, 121.4684, "板南線", "新埔站"),
    (24.9731, 121.5432, "松山新店線", "七張站"),
    (24.9939, 121.5050, "中和新蘆線/環狀線", "景安站"),
    (25.0706, 121.3614, "機場捷運", "林口站"),
    (25.0604, 121.4882, "中和新蘆線", "三重國小站"),
    # Taoyuan
    (25.0131, 121.2149, "機場捷運/高鐵", "高鐵桃園站"),
    (24.9891, 121.3135, "台鐵", "桃園車站"),
    (24.9537, 121.2256, "台鐵/機捷", "中壢車站"),
    # Hsinchu
    (24.8084, 121.0402, "高鐵/台鐵", "高鐵新竹站"),
    (24.8016, 120.9716, "台鐵", "新竹車站"),
    # Taichung MRT & TRA
    (24.1368, 120.6850, "台鐵", "台中車站"),
    (24.1621, 120.6497, "台中綠線", "市政府站"),
    (24.1722, 120.6848, "台中綠線", "文心崇德站"),
    (24.1477, 120.6470, "台中綠線", "南屯站"),
    (24.1121, 120.6157, "台中綠線/高鐵", "高鐵台中站"),
    # Tainan
    (22.9971, 120.2129, "台鐵", "台南車站"),
    (22.9249, 120.2856, "高鐵/台鐵", "高鐵台南站"),
    # Kaohsiung MRT & TRA
    (22.6874, 120.3075, "高雄紅線/高鐵", "左營站"),
    (22.6665, 120.3030, "高雄紅線", "巨蛋站"),
    (22.6540, 120.2906, "高雄輕軌", "美術館站"),
    (22.6314, 120.3019, "高雄紅線/橘線", "美麗島站"),
]


def normalize_address(address: str, city: str = "", district: str = "") -> str:
    """Normalize full-width digits/chars and strip floor/unit suffixes for cache lookup."""
    s = (address or "").strip()
    # Full-width digits to half-width
    trans = str.maketrans("０１２３４５６７８９臺", "0123456789台")
    s = s.translate(trans)
    s = re.sub(r"\s+", "", s)
    # Strip floor/room details (e.g. 6樓之3, 12F, 地下二層)
    s = re.sub(r"(地下[一二三四五六七八九十\d]+[樓層]|[一二三四五六七八九十\d]+[樓Ff](?:之[\d一二三四五六七八九十]+)?).*$", "", s)
    if city and not s.startswith(city.replace("臺", "台")):
        prefix = f"{city.replace('臺', '台')}{district}"
        if not s.startswith(district):
            s = f"{prefix}{s}"
        else:
            s = f"{city.replace('臺', '台')}{s}"
    return s


def find_nearest_station(lat: Optional[float], lng: Optional[float]) -> Tuple[str, str, Optional[int]]:
    if lat is None or lng is None:
        return "", "", None
    best_dist = 9999999.0
    best_line = ""
    best_name = ""
    for s_lat, s_lng, s_line, s_name in MAJOR_STATIONS:
        d = haversine_m(lat, lng, s_lat, s_lng)
        if d < best_dist:
            best_dist = d
            best_line = s_line
            best_name = s_name
    return best_line, best_name, int(round(best_dist))


def geocode_address(
    conn: sqlite3.Connection,
    address: str,
    city: str,
    district: str,
    allow_external: bool = False,
) -> Dict[str, Any]:
    """
    Lookup address coordinates & nearest transit station via persistent `geocode_cache`.
    If not cached and `allow_external=True` with GEOCODER_PROVIDER='nominatim', queries Nominatim.
    Never fabricates fake coordinates.
    """
    key = normalize_address(address, city, district)
    if not key:
        return {"lat": None, "lng": None, "mrt_line": "", "mrt_station": "", "mrt_distance_m": None}

    cached = conn.execute("SELECT * FROM geocode_cache WHERE address_key = ?", (key,)).fetchone()
    if cached:
        return {
            "lat": cached["lat"],
            "lng": cached["lng"],
            "mrt_line": cached["nearest_station_line"] or "",
            "mrt_station": cached["nearest_station_name"] or "",
            "mrt_distance_m": cached["nearest_station_m"],
        }

    lat: Optional[float] = None
    lng: Optional[float] = None
    provider = "none"
    status = "not_found"

    if allow_external and GEOCODER_PROVIDER == "nominatim":
        try:
            resp = httpx.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": key, "format": "json", "limit": 1, "countrycodes": "tw"},
                headers={"User-Agent": "HouseRadarTW/1.0 (personal-real-estate-research)"},
                timeout=8.0,
            )
            if resp.status_code == 200:
                arr = resp.json()
                if arr:
                    lat = round(float(arr[0]["lat"]), 6)
                    lng = round(float(arr[0]["lon"]), 6)
                    provider = "nominatim"
                    status = "ok"
        except Exception:
            pass

    line, station, dist_m = find_nearest_station(lat, lng)
    if allow_external:
        conn.execute(
            """
            INSERT OR REPLACE INTO geocode_cache (
                address_key, city, district, lat, lng,
                nearest_station_name, nearest_station_line, nearest_station_m,
                provider, status, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (key, city, district, lat, lng, station, line, dist_m, provider, status, datetime.now().isoformat()),
        )

    return {
        "lat": lat,
        "lng": lng,
        "mrt_line": line,
        "mrt_station": station,
        "mrt_distance_m": dist_m,
    }


def seed_geocode_cache_entry(
    conn: sqlite3.Connection,
    address: str,
    city: str,
    district: str,
    lat: float,
    lng: float,
    provider: str = "manual",
) -> Dict[str, Any]:
    key = normalize_address(address, city, district)
    line, station, dist_m = find_nearest_station(lat, lng)
    conn.execute(
        """
        INSERT OR REPLACE INTO geocode_cache (
            address_key, city, district, lat, lng,
            nearest_station_name, nearest_station_line, nearest_station_m,
            provider, status, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ok', ?)
        """,
        (key, city, district, lat, lng, station, line, dist_m, provider, datetime.now().isoformat()),
    )
    return {"address_key": key, "lat": lat, "lng": lng, "mrt_line": line, "mrt_station": station, "mrt_distance_m": dist_m}
