import csv
import io
import json
import re
from datetime import datetime
from typing import Any, Dict, List, Tuple
import sqlite3

from .models import WebhookListingItem
from .valuation import evaluate_listing, recalculate_all_listings

SQM_TO_PING = 0.3025
SPECIAL_TRADE_KEYWORDS = ["親友", "員工", "共有人", "特殊關係", "含增建", "瑕疵", "凶宅", "急買急賣", "建商與地主合建"]


def parse_roc_date(raw: str) -> str:
    """Convert ROC date (e.g. 1150815 or 115/08/15) or ISO date to YYYY-MM-DD."""
    s = (raw or "").strip()
    if not s:
        return datetime.now().strftime("%Y-%m-%d")
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return s
    digits = re.sub(r"\D", "", s)
    if len(digits) == 7:
        year = int(digits[:3]) + 1911
        return f"{year:04d}-{digits[3:5]}-{digits[5:7]}"
    if len(digits) == 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    return datetime.now().strftime("%Y-%m-%d")


def map_moi_property_type(raw: str) -> str:
    s = (raw or "").strip()
    if "別墅" in s:
        return "別墅"
    if "透天" in s:
        return "透天厝"
    if "公寓" in s:
        return "公寓"
    if "華廈" in s:
        return "華廈"
    return "電梯大樓"


def parse_floor_number(raw: str) -> int:
    s = (raw or "").strip()
    if not s:
        return 1
    if "地下" in s:
        return -1
    if "全" in s or "整棟" in s:
        return 0
    m = re.search(r"(\d+)", s)
    if m:
        return int(m.group(1))
    cn_map = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    total = 0
    for ch in s:
        if ch in cn_map:
            total += cn_map[ch]
    return total if total > 0 else 1


def import_moi_lvr_csv(conn: sqlite3.Connection, csv_bytes: bytes, default_city: str = "台中市") -> Dict[str, Any]:
    """
    Import Taiwan MOI Real Price Registration CSV (內政部實價登錄開放資料 CSV)
    Supports both official MOI headers and simplified custom CSV headers.
    """
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp950", "big5"):
        try:
            text = csv_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("無法解析 CSV 編碼，請使用 UTF-8 或 Big5 格式。")

    reader = csv.DictReader(io.StringIO(text))
    imported = 0
    skipped = 0

    for row in reader:
        # Skip MOI second English header row if present
        first_val = next(iter(row.values()), "") or ""
        if "The villages" in first_val or "district" in first_val.lower():
            continue

        district = (row.get("鄉鎮市區") or row.get("district") or "").strip()
        city = (row.get("縣市") or row.get("city") or default_city).strip()
        address = (row.get("土地位置建物門牌") or row.get("address") or "").strip()
        community = (row.get("社區名稱") or row.get("community_name") or "").strip()
        prop_type = map_moi_property_type(row.get("建物型態") or row.get("property_type") or "電梯大樓")
        tx_date = parse_roc_date(row.get("交易年月日") or row.get("transaction_date") or "")
        note = (row.get("備註") or row.get("note") or "").strip()
        is_special = 1 if any(k in note for k in SPECIAL_TRADE_KEYWORDS) else 0

        try:
            if "總價元" in row and row["總價元"]:
                total_price_wan = round(float(row["總價元"]) / 10000.0, 2)
            else:
                total_price_wan = float(row.get("total_price_wan") or 0)

            if "建物移轉總面積平方公尺" in row and row["建物移轉總面積平方公尺"]:
                total_area_ping = round(float(row["建物移轉總面積平方公尺"]) * SQM_TO_PING, 2)
            else:
                total_area_ping = float(row.get("total_area_ping") or 0)

            if "車位移轉總面積平方公尺" in row and row["車位移轉總面積平方公尺"]:
                parking_area_ping = round(float(row["車位移轉總面積平方公尺"]) * SQM_TO_PING, 2)
            else:
                parking_area_ping = float(row.get("parking_area_ping") or 0)

            if "車位總價元" in row and row["車位總價元"]:
                parking_price_wan = round(float(row["車位總價元"]) / 10000.0, 2)
            else:
                parking_price_wan = float(row.get("parking_price_wan") or 0)
        except (ValueError, TypeError):
            skipped += 1
            continue

        if total_price_wan <= 0 or total_area_ping <= 0 or not district:
            skipped += 1
            continue

        house_area_ping = max(total_area_ping - parking_area_ping, 1.0)
        house_price_wan = max(total_price_wan - parking_price_wan, 1.0)
        unit_price_wan = round(house_price_wan / house_area_ping, 2)

        floor = parse_floor_number(row.get("移轉層次") or row.get("floor") or "1")
        total_floors = parse_floor_number(row.get("總樓層數") or row.get("total_floors") or "12")
        age_years = float(row.get("屋齡") or row.get("age_years") or 10)
        rooms = int(float(row.get("建物現況格局-房") or row.get("rooms") or 3))
        baths = int(float(row.get("建物現況格局-衛") or row.get("bathrooms") or 2))
        has_parking = 1 if (parking_area_ping > 0 or parking_price_wan > 0 or (row.get("車位類別") or "").strip()) else 0

        conn.execute(
            """
            INSERT INTO lvr_records (
                city, district, community_name, address, property_type,
                transaction_date, total_price_wan, total_area_ping,
                parking_price_wan, parking_area_ping, house_area_ping, unit_price_wan,
                floor, total_floors, age_years, rooms, bathrooms, has_parking,
                lat, lng, note, is_special_trade
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
            """,
            (
                city, district, community, address, prop_type,
                tx_date, total_price_wan, total_area_ping,
                parking_price_wan, parking_area_ping, round(house_area_ping, 2), unit_price_wan,
                floor, total_floors, age_years, rooms, baths, has_parking, note, is_special,
            ),
        )
        imported += 1

    recalculated = recalculate_all_listings(conn) if imported > 0 else 0
    return {
        "imported_records": imported,
        "skipped_records": skipped,
        "recalculated_listings": recalculated,
    }


def upsert_listing_from_adapter(conn: sqlite3.Connection, item: WebhookListingItem) -> Tuple[int, str, float]:
    """
    Standardized Adapter for secondhand / new_built / foreclosure listings.
    Returns (listing_id, action: 'created' | 'price_drop' | 'next_round' | 'updated', prev_price_wan).
    """
    now_iso = datetime.now().isoformat()
    ext_id = item.external_id or f"EXT-{int(datetime.now().timestamp() * 1000)}"
    existing = conn.execute("SELECT * FROM listings WHERE external_id = ?", (ext_id,)).fetchone()

    floor_label = item.floor_label or (
        f"整棟{item.total_floors}F" if item.floor == 0 else (f"地下樓/{item.total_floors}F" if item.floor < 0 else f"{item.floor}F/{item.total_floors}F")
    )
    risks = list(item.risk_flags)
    if item.market_type == "foreclosure":
        if item.handover_status == "不點交" and "不點交" not in risks:
            risks.append("不點交")
        if item.is_fractional and "持分" not in risks:
            risks.append("持分")

    payload = item.model_dump()
    payload["risk_flags"] = risks
    payload["has_parking"] = 1 if (item.has_parking or item.parking_area_ping > 0 or item.parking_type != "無") else 0
    val = evaluate_listing(conn, payload)

    if existing:
        prev_price = float(existing["total_price_wan"])
        prev_round = int(existing["auction_round"] or 0)
        action = "updated"
        if item.market_type == "foreclosure" and item.auction_round > prev_round and item.total_price_wan < prev_price:
            action = "next_round"
        elif item.total_price_wan < prev_price:
            action = "price_drop"

        conn.execute(
            """
            UPDATE listings SET
                title = ?, total_price_wan = ?, total_area_ping = ?,
                parking_area_ping = ?, parking_price_wan = ?,
                house_area_ping = ?, raw_unit_price_wan = ?, house_unit_price_wan = ?,
                auction_round = ?, handover_status = ?, deposit_wan = ?, auction_date = ?,
                market_unit_price_wan = ?, adjusted_market_unit_price_wan = ?,
                floor_adjustment_pct = ?, decoration_adjustment_wan = ?,
                below_market_wan = ?, below_market_pct = ?, potential_spread_wan = ?,
                investment_score = ?, valuation_confidence = ?, valuation_basis = ?,
                valuation_details_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                item.title, item.total_price_wan, item.total_area_ping,
                item.parking_area_ping, item.parking_price_wan,
                val["house_area_ping"], val["raw_unit_price_wan"], val["house_unit_price_wan"],
                item.auction_round, item.handover_status, item.deposit_wan, item.auction_date,
                val["market_unit_price_wan"], val["adjusted_market_unit_price_wan"],
                val["floor_adjustment_pct"], val["decoration_adjustment_wan"],
                val["below_market_wan"], val["below_market_pct"], val["potential_spread_wan"],
                val["investment_score"], val["valuation_confidence"], val["valuation_basis"],
                val["valuation_details_json"], now_iso, existing["id"],
            ),
        )
        if action in ("price_drop", "next_round"):
            diff = int(round(prev_price - item.total_price_wan))
            label = f"進入第{item.auction_round}拍（降底價 -{diff}萬）" if action == "next_round" else f"降價 -{diff}萬"
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (existing["id"], item.total_price_wan, val["house_unit_price_wan"], item.auction_round, label, now_iso),
            )
        return existing["id"], action, prev_price

    orig_price = item.original_price_wan if item.original_price_wan is not None else item.total_price_wan
    cur = conn.execute(
        """
        INSERT INTO listings (
            external_id, market_type, title, city, district, community_name, address,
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
            valuation_details_json, listed_at, updated_at, is_active
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1
        )
        """,
        (
            ext_id, item.market_type, item.title, item.city, item.district,
            item.community_name, item.address, item.mrt_line, item.mrt_station,
            item.mrt_distance_m, item.lat, item.lng, item.property_type,
            item.total_price_wan, orig_price, item.total_area_ping,
            item.parking_area_ping, item.parking_price_wan,
            val["house_area_ping"], val["raw_unit_price_wan"], val["house_unit_price_wan"],
            item.rooms, item.living_rooms, item.bathrooms,
            item.floor, item.total_floors, floor_label, item.age_years,
            item.decoration, item.source_role, payload["has_parking"], item.parking_type,
            1 if item.has_balcony else 0,
            json.dumps(risks, ensure_ascii=False), json.dumps(item.tags, ensure_ascii=False),
            item.description, item.image_url or "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=800&q=80",
            item.source_url, item.source_name,
            item.auction_round, item.handover_status, 1 if item.is_fractional else 0,
            item.court_name, item.case_number, item.deposit_wan, item.auction_date,
            val["market_unit_price_wan"], val["adjusted_market_unit_price_wan"],
            val["floor_adjustment_pct"], val["decoration_adjustment_wan"],
            val["below_market_wan"], val["below_market_pct"], val["potential_spread_wan"],
            val["investment_score"], val["valuation_confidence"], val["valuation_basis"],
            val["valuation_details_json"], now_iso, now_iso,
        ),
    )
    lid = cur.lastrowid
    conn.execute(
        "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
        (lid, item.total_price_wan, val["house_unit_price_wan"], item.auction_round, "新上架釋出", now_iso),
    )
    return lid, "created", 0.0
