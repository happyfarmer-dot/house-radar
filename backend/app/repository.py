import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import sqlite3

from .geocoder import geocode_address
from .valuation import evaluate_listing


def upsert_listing(
    conn: sqlite3.Connection,
    item: Dict[str, Any],
    source_platform: str,
    allow_external_geocode: bool = False,
) -> Tuple[int, str, float]:
    """
    Persistent UPSERT for any listing (secondhand / new_built / foreclosure).
    - Never deletes existing price_history.
    - Tracks `first_seen_at`, `last_seen_at`, `is_active = 1`.
    - Detects price drops (`price_drop`) & foreclosure next-round drops (`next_round`),
      appending to `price_history` and updating `price_changed_at`, `last_price_change_wan`, `price_drop_count`.
    Returns: (listing_id, action: 'created' | 'price_drop' | 'next_round' | 'updated', prev_price_wan)
    """
    now_iso = datetime.now().isoformat()
    ext_id = item.get("external_id") or f"{source_platform.upper()}-{int(datetime.now().timestamp() * 1000)}"

    # Enrich coordinates & transit distance from geocode_cache if not provided
    lat = item.get("lat")
    lng = item.get("lng")
    mrt_line = item.get("mrt_line") or ""
    mrt_station = item.get("mrt_station") or ""
    mrt_distance_m = item.get("mrt_distance_m")
    if lat is None or lng is None:
        geo = geocode_address(
            conn,
            address=item.get("address") or "",
            city=item.get("city") or "",
            district=item.get("district") or "",
            allow_external=allow_external_geocode,
        )
        lat = geo["lat"]
        lng = geo["lng"]
        if not mrt_station and geo["mrt_station"]:
            mrt_line = geo["mrt_line"]
            mrt_station = geo["mrt_station"]
            mrt_distance_m = geo["mrt_distance_m"]

    payload = dict(item)
    payload["lat"] = lat
    payload["lng"] = lng
    payload["mrt_line"] = mrt_line
    payload["mrt_station"] = mrt_station
    payload["mrt_distance_m"] = mrt_distance_m
    payload["decoration"] = item.get("decoration") or "未提供"

    risks = item.get("risk_flags") or []
    if isinstance(risks, str):
        try:
            risks = json.loads(risks)
        except Exception:
            risks = []
    tags = item.get("tags") or []
    if isinstance(tags, str):
        try:
            tags = json.loads(tags)
        except Exception:
            tags = []

    val = evaluate_listing(conn, payload)
    existing = conn.execute("SELECT * FROM listings WHERE external_id = ?", (ext_id,)).fetchone()

    if existing:
        lid = existing["id"]
        prev_price = float(existing["total_price_wan"])
        new_price = float(item["total_price_wan"])
        prev_round = int(existing["auction_round"] or 0)
        new_round = int(item.get("auction_round") or 0)

        action = "updated"
        price_changed_at = existing["price_changed_at"] or ""
        last_price_change_wan = float(existing["last_price_change_wan"] or 0)
        price_drop_count = int(existing["price_drop_count"] or 0)

        if item.get("market_type") == "foreclosure" and new_round > prev_round and new_price < prev_price:
            action = "next_round"
            price_changed_at = now_iso
            last_price_change_wan = round(new_price - prev_price, 1)
            price_drop_count += 1
        elif new_price < prev_price - 0.5:
            action = "price_drop"
            price_changed_at = now_iso
            last_price_change_wan = round(new_price - prev_price, 1)
            price_drop_count += 1
        elif new_price > prev_price + 0.5:
            price_changed_at = now_iso
            last_price_change_wan = round(new_price - prev_price, 1)

        conn.execute(
            """
            UPDATE listings SET
                source_platform = ?,
                title = ?,
                community_name = CASE WHEN ? != '' THEN ? ELSE community_name END,
                address = CASE WHEN ? != '' THEN ? ELSE address END,
                mrt_line = CASE WHEN ? != '' THEN ? ELSE mrt_line END,
                mrt_station = CASE WHEN ? != '' THEN ? ELSE mrt_station END,
                mrt_distance_m = COALESCE(?, mrt_distance_m),
                lat = COALESCE(?, lat),
                lng = COALESCE(?, lng),
                total_price_wan = ?,
                total_area_ping = ?,
                parking_area_ping = ?,
                parking_price_wan = ?,
                house_area_ping = ?,
                raw_unit_price_wan = ?,
                house_unit_price_wan = ?,
                decoration = ?,
                risk_flags = ?,
                tags = ?,
                image_url = CASE WHEN ? != '' THEN ? ELSE image_url END,
                source_url = CASE WHEN ? != '' THEN ? ELSE source_url END,
                auction_round = ?,
                handover_status = ?,
                deposit_wan = ?,
                auction_date = ?,
                market_unit_price_wan = ?,
                adjusted_market_unit_price_wan = ?,
                floor_adjustment_pct = ?,
                decoration_adjustment_wan = ?,
                below_market_wan = ?,
                below_market_pct = ?,
                potential_spread_wan = ?,
                investment_score = ?,
                valuation_confidence = ?,
                valuation_basis = ?,
                valuation_details_json = ?,
                last_seen_at = ?,
                price_changed_at = ?,
                last_price_change_wan = ?,
                price_drop_count = ?,
                updated_at = ?,
                is_active = 1
            WHERE id = ?
            """,
            (
                source_platform,
                item["title"],
                item.get("community_name") or "", item.get("community_name") or "",
                item.get("address") or "", item.get("address") or "",
                mrt_line, mrt_line,
                mrt_station, mrt_station,
                mrt_distance_m,
                lat,
                lng,
                new_price,
                float(item["total_area_ping"]),
                float(item.get("parking_area_ping") or 0),
                float(item.get("parking_price_wan") or 0),
                val["house_area_ping"],
                val["raw_unit_price_wan"],
                val["house_unit_price_wan"],
                payload["decoration"],
                json.dumps(risks, ensure_ascii=False),
                json.dumps(tags, ensure_ascii=False),
                item.get("image_url") or "", item.get("image_url") or "",
                item.get("source_url") or "", item.get("source_url") or "",
                new_round,
                item.get("handover_status") or "",
                float(item.get("deposit_wan") or 0),
                item.get("auction_date") or "",
                val["market_unit_price_wan"],
                val["adjusted_market_unit_price_wan"],
                val["floor_adjustment_pct"],
                val["decoration_adjustment_wan"],
                val["below_market_wan"],
                val["below_market_pct"],
                val["potential_spread_wan"],
                val["investment_score"],
                val["valuation_confidence"],
                val["valuation_basis"],
                val["valuation_details_json"],
                now_iso,
                price_changed_at,
                last_price_change_wan,
                price_drop_count,
                now_iso,
                lid,
            ),
        )

        if action == "next_round":
            diff = int(round(prev_price - new_price))
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (lid, new_price, val["house_unit_price_wan"], new_round, f"流標進入第{new_round}拍（降底價 -{diff}萬）", now_iso),
            )
        elif action == "price_drop":
            diff = int(round(prev_price - new_price))
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (lid, new_price, val["house_unit_price_wan"], new_round, f"開價下修 -{diff}萬", now_iso),
            )
        elif abs(new_price - prev_price) > 0.5:
            diff = int(round(new_price - prev_price))
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (lid, new_price, val["house_unit_price_wan"], new_round, f"開價調整 +{diff}萬", now_iso),
            )

        return lid, action, prev_price

    # Insert new listing
    orig_price = float(item.get("original_price_wan") or item["total_price_wan"])
    listed_at = item.get("listed_at") or now_iso
    cur = conn.execute(
        """
        INSERT INTO listings (
            external_id, source_platform, market_type, title, city, district, community_name, address,
            mrt_line, mrt_station, mrt_distance_m, lat, lng, property_type,
            total_price_wan, original_price_wan, total_area_ping, parking_area_ping,
            parking_price_wan, house_area_ping, raw_unit_price_wan, house_unit_price_wan,
            rooms, living_rooms, bathrooms, floor, total_floors, floor_label, age_years,
            decoration, source_role, has_parking, parking_type, has_balcony,
            risk_flags, tags, description, image_url, source_url, source_name,
            auction_round, handover_status, is_fractional, court_name, case_number,
            deposit_wan, auction_date,
            market_unit_price_wan, adjusted_market_unit_price_wan, floor_adjustment_pct,
            decoration_adjustment_wan, below_market_wan, below_market_pct,
            potential_spread_wan, investment_score, valuation_confidence, valuation_basis,
            valuation_details_json, first_seen_at, last_seen_at, price_changed_at,
            last_price_change_wan, price_drop_count, listed_at, updated_at, is_active
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', 0, 0, ?, ?, 1
        )
        """,
        (
            ext_id, source_platform, item["market_type"], item["title"],
            item["city"], item["district"], item.get("community_name") or "", item.get("address") or "",
            mrt_line, mrt_station, mrt_distance_m, lat, lng, item["property_type"],
            float(item["total_price_wan"]), orig_price, float(item["total_area_ping"]),
            float(item.get("parking_area_ping") or 0), float(item.get("parking_price_wan") or 0),
            val["house_area_ping"], val["raw_unit_price_wan"], val["house_unit_price_wan"],
            int(item.get("rooms") or 0), int(item.get("living_rooms") or 0), int(item.get("bathrooms") or 0),
            int(item.get("floor") or 0), int(item.get("total_floors") or 1), item.get("floor_label") or "",
            item.get("age_years"),
            payload["decoration"], item.get("source_role") or "仲介",
            1 if item.get("has_parking") else 0, item.get("parking_type") or "無",
            1 if item.get("has_balcony", True) else 0,
            json.dumps(risks, ensure_ascii=False), json.dumps(tags, ensure_ascii=False),
            item.get("description") or "", item.get("image_url") or "",
            item.get("source_url") or "", item.get("source_name") or source_platform,
            int(item.get("auction_round") or 0), item.get("handover_status") or "",
            1 if item.get("is_fractional") else 0, item.get("court_name") or "",
            item.get("case_number") or "", float(item.get("deposit_wan") or 0),
            item.get("auction_date") or "",
            val["market_unit_price_wan"], val["adjusted_market_unit_price_wan"],
            val["floor_adjustment_pct"], val["decoration_adjustment_wan"],
            val["below_market_wan"], val["below_market_pct"], val["potential_spread_wan"],
            val["investment_score"], val["valuation_confidence"], val["valuation_basis"],
            val["valuation_details_json"],
            now_iso, now_iso, listed_at, now_iso,
        ),
    )
    lid = cur.lastrowid
    conn.execute(
        "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
        (lid, float(item["total_price_wan"]), val["house_unit_price_wan"], int(item.get("auction_round") or 0), f"{item.get('source_name') or source_platform}首次收錄", now_iso),
    )
    return lid, "created", 0.0


def mark_stale_listings_inactive(conn: sqlite3.Connection, source_platform: str, seen_before_iso: str) -> int:
    """Mark listings from `source_platform` that were not seen in the latest full sync as inactive."""
    cur = conn.execute(
        """
        UPDATE listings
        SET is_active = 0, updated_at = ?
        WHERE source_platform = ? AND is_active = 1 AND last_seen_at < ?
        """,
        (datetime.now().isoformat(), source_platform, seen_before_iso),
    )
    return cur.rowcount


def record_sync_run(
    conn: sqlite3.Connection,
    source_platform: str,
    sync_mode: str,
    status: str,
    fetched_count: int = 0,
    created_count: int = 0,
    updated_count: int = 0,
    price_drop_count: int = 0,
    deactivated_count: int = 0,
    error_message: str = "",
    started_at: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Record a sync run in `sync_runs` and automatically flag `warning` if
    fetched_count dropped by > 80% compared to the previous successful run.
    """
    now_iso = datetime.now().isoformat()
    start_ts = started_at or now_iso

    if status == "success":
        prev = conn.execute(
            """
            SELECT fetched_count FROM sync_runs
            WHERE source_platform = ? AND sync_mode = ? AND status IN ('success', 'warning')
            ORDER BY started_at DESC LIMIT 1
            """,
            (source_platform, sync_mode),
        ).fetchone()
        if prev and prev["fetched_count"] >= 10 and fetched_count < prev["fetched_count"] * 0.2:
            status = "warning"
            error_message = (
                f"筆數驟降警示：本次 {fetched_count} 筆，較上次 {prev['fetched_count']} 筆下降超過 80%"
            )

    cur = conn.execute(
        """
        INSERT INTO sync_runs (
            source_platform, sync_mode, status, fetched_count, created_count,
            updated_count, price_drop_count, deactivated_count, error_message,
            started_at, finished_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            source_platform, sync_mode, status, fetched_count, created_count,
            updated_count, price_drop_count, deactivated_count, error_message,
            start_ts, now_iso,
        ),
    )
    return {"id": cur.lastrowid, "source_platform": source_platform, "status": status, "error_message": error_message}


def get_sync_health_summary(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT s.*
        FROM sync_runs s
        INNER JOIN (
            SELECT source_platform, MAX(id) AS max_id
            FROM sync_runs
            GROUP BY source_platform
        ) latest ON s.id = latest.max_id
        ORDER BY s.source_platform ASC
        """
    ).fetchall()
    return [dict(r) for r in rows]
