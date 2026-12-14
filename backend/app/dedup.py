import re
from datetime import datetime
from typing import Any, Dict, List
import sqlite3


def _normalize_road_or_community(city: str, district: str, community: str, address: str) -> str:
    if community and community.strip():
        return re.sub(r"\s+", "", community.strip())
    addr = (address or "").replace("臺", "台").strip()
    if addr.startswith(city):
        addr = addr[len(city):]
    if addr.startswith(district):
        addr = addr[len(district):]
    # Extract road/street name (e.g. 崇德六路, 敦化南路二段)
    m = re.match(r"^([\u4e00-\u9fff]{2,8}(?:路|街|大道)(?:[一二三四五六七八九十\d]+段)?)", addr)
    return m.group(1) if m else addr[:8]


def compute_property_fingerprint(listing: Dict[str, Any]) -> str:
    """
    Build a cross-platform property fingerprint:
    `city|district|normalized_community_or_road|area_bucket(1.0 ping)|floor|rooms`
    Area is rounded to nearest integer ping (captures +-0.5 ping variance across agencies).
    """
    city = (listing.get("city") or "").replace("臺", "台").strip()
    district = (listing.get("district") or "").strip()
    loc_key = _normalize_road_or_community(
        city,
        district,
        listing.get("community_name") or "",
        listing.get("address") or "",
    )
    area_bucket = int(round(float(listing.get("total_area_ping") or 0)))
    floor = int(listing.get("floor") or 0)
    rooms = int(listing.get("rooms") or 0)
    return f"{city}|{district}|{loc_key}|{area_bucket}|{floor}|{rooms}"


def rebuild_property_groups(conn: sqlite3.Connection) -> Dict[str, int]:
    """
    Group active listings across platforms by fingerprint, identify the lowest-price
    source per group, and update `property_groups` & `listings.property_group_id`.
    """
    now_iso = datetime.now().isoformat()
    rows = conn.execute(
        "SELECT id, city, district, community_name, address, title, total_area_ping, floor, rooms, total_price_wan, source_platform FROM listings WHERE is_active = 1"
    ).fetchall()

    buckets: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        d = dict(r)
        fp = compute_property_fingerprint(d)
        buckets.setdefault(fp, []).append(d)

    groups_created = 0
    multi_platform_groups = 0

    for fp, items in buckets.items():
        items.sort(key=lambda x: float(x["total_price_wan"]))
        lowest = items[0]
        platforms = {x["source_platform"] for x in items}
        platform_count = len(platforms)
        if platform_count >= 2:
            multi_platform_groups += 1

        conn.execute(
            """
            INSERT INTO property_groups (
                fingerprint, city, district, canonical_title,
                lowest_price_wan, lowest_listing_id, platform_count, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(fingerprint) DO UPDATE SET
                canonical_title = excluded.canonical_title,
                lowest_price_wan = excluded.lowest_price_wan,
                lowest_listing_id = excluded.lowest_listing_id,
                platform_count = excluded.platform_count,
                updated_at = excluded.updated_at
            """,
            (
                fp, lowest["city"], lowest["district"], lowest["title"],
                float(lowest["total_price_wan"]), lowest["id"], platform_count, now_iso,
            ),
        )
        gid = conn.execute("SELECT id FROM property_groups WHERE fingerprint = ?", (fp,)).fetchone()["id"]
        groups_created += 1

        ids = [x["id"] for x in items]
        placeholders = ",".join(["?"] * len(ids))
        conn.execute(f"UPDATE listings SET property_group_id = ? WHERE id IN ({placeholders})", [gid, *ids])

    return {
        "total_groups": groups_created,
        "multi_platform_groups": multi_platform_groups,
    }
