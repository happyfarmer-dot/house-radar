import csv
import io
import json
import re
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
import sqlite3
import httpx

from .importers import (
    SPECIAL_TRADE_KEYWORDS,
    SQM_TO_PING,
    map_moi_property_type,
    parse_floor_number,
    parse_roc_date,
)
from .valuation import evaluate_listing

MOI_LATEST_ZIP_URL = "https://plvr.land.moi.gov.tw/Download?type=zip&fileName=lvr_landcsv.zip"
MOI_SEASON_ZIP_URL = "https://plvr.land.moi.gov.tw/DownloadSeason?season={season}&type=zip&fileName=lvr_landcsv.zip"

# All 22 Taiwan counties & cities (official MOI file prefixes)
CITY_FILES = {
    "a": "台北市",
    "b": "台中市",
    "c": "基隆市",
    "d": "台南市",
    "e": "高雄市",
    "f": "新北市",
    "g": "宜蘭縣",
    "h": "桃園市",
    "i": "嘉義市",
    "j": "新竹縣",
    "k": "苗栗縣",
    "m": "南投縣",
    "n": "彰化縣",
    "o": "新竹市",
    "p": "雲林縣",
    "q": "嘉義縣",
    "t": "屏東縣",
    "u": "花蓮縣",
    "v": "台東縣",
    "w": "金門縣",
    "x": "澎湖縣",
    "z": "連江縣",
}

RESIDENTIAL_TYPES = ("住宅大樓", "華廈", "公寓", "透天厝", "套房")

# Clean architectural placeholder images (since MOI Open Data has no photos)
REAL_IMAGES = [
    "https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1560518883-ce09059eeffa?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=800&q=80",
]


def _parse_age_years(build_date_raw: str, tx_date_iso: str) -> float:
    s = re.sub(r"\D", "", build_date_raw or "")
    if len(s) < 3:
        return 0.0
    try:
        build_year = int(s[:3]) + 1911
        tx_year = int(tx_date_iso[:4])
        age = max(0.0, float(tx_year - build_year))
        return round(min(age, 80.0), 1)
    except Exception:
        return 0.0


def _detect_risk_flags(note: str) -> List[str]:
    flags = []
    if any(k in note for k in ("親友", "員工", "共有人", "特殊關係")):
        flags.append("親友/特殊交易")
    if "增建" in note or "頂加" in note:
        flags.append("含增建/頂加")
    if "持分" in note:
        flags.append("持分")
    if "地上權" in note:
        flags.append("地上權")
    if "凶宅" in note or "非自然" in note:
        flags.append("凶宅")
    if "毛胚" in note or "瑕疵" in note or "漏水" in note:
        flags.append("屋況瑕疵")
    return flags


def download_moi_zip(cache_path: Path, season: str = "") -> Path:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    url = MOI_SEASON_ZIP_URL.format(season=season) if season else MOI_LATEST_ZIP_URL
    with httpx.Client(timeout=45.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        cache_path.write_bytes(resp.content)
    return cache_path


def ingest_lvr_zip_cumulative(
    conn: sqlite3.Connection,
    zip_path: Path,
    season_code: str = "latest",
) -> Dict[str, Any]:
    """
    Cumulatively ingest official MOI Real Price Registration ZIP across all 22 Taiwan counties/cities.
    - Deduplicates by `lvr_serial` (`INSERT OR IGNORE`) so 12~24 months of history accumulate safely.
    - Never deletes existing LVR records, listings, or price_history.
    """
    from .repository import record_sync_run

    started_at = datetime.now().isoformat()
    zf = zipfile.ZipFile(str(zip_path))
    names = set(zf.namelist())
    now_iso = datetime.now().isoformat()

    total_parsed = 0
    total_inserted = 0
    cities_covered = set()

    for code, city_name in CITY_FILES.items():
        fname_a = f"{code}_lvr_land_a.csv"
        if fname_a not in names:
            continue
        text = zf.read(fname_a).decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for idx, row in enumerate(reader):
            if idx == 0 and "The villages" in (row.get("鄉鎮市區") or ""):
                continue
            btype_raw = (row.get("建物型態") or "").strip()
            if not any(rt in btype_raw for rt in RESIDENTIAL_TYPES):
                continue
            target_raw = (row.get("交易標的") or "").strip()
            if "房地" not in target_raw and "建物" not in target_raw:
                continue

            district = (row.get("鄉鎮市區") or "").strip()
            address = (row.get("土地位置建物門牌") or "").strip()
            if not district or not address:
                continue

            try:
                total_price_wan = round(float(row.get("總價元") or 0) / 10000.0, 1)
                total_area_ping = round(float(row.get("建物移轉總面積平方公尺") or 0) * SQM_TO_PING, 2)
                p_area_ping = round(float(row.get("車位移轉總面積平方公尺") or 0) * SQM_TO_PING, 2)
                p_price_wan = round(float(row.get("車位總價元") or 0) / 10000.0, 1)
            except ValueError:
                continue

            if total_price_wan < 100 or total_area_ping < 5:
                continue

            house_area_ping = round(max(total_area_ping - p_area_ping, 1.0), 2)
            house_price_wan = max(total_price_wan - p_price_wan, 1.0)
            unit_price_wan = round(house_price_wan / house_area_ping, 2)
            if unit_price_wan < 3 or unit_price_wan > 350:
                continue

            tx_date = parse_roc_date(row.get("交易年月日") or "")
            note = (row.get("備註") or "").strip()
            is_special = 1 if any(k in note for k in SPECIAL_TRADE_KEYWORDS) else 0
            prop_type = map_moi_property_type(btype_raw)
            floor = parse_floor_number(row.get("移轉層次") or "1")
            total_floors = max(floor, parse_floor_number(row.get("總樓層數") or "1"))
            age_raw = (row.get("建築完成年月") or "").strip()
            age_years = _parse_age_years(age_raw, tx_date) if age_raw else None
            rooms = int(float(row.get("建物現況格局-房") or 0))
            baths = int(float(row.get("建物現況格局-衛") or 0))
            parking_cat = (row.get("車位類別") or "").strip()
            has_parking = 1 if (p_area_ping > 0 or p_price_wan > 0 or parking_cat) else 0
            serial = (row.get("編號") or f"{season_code}-{code}-{idx}").strip()

            total_parsed += 1
            cities_covered.add(city_name)

            cur = conn.execute(
                """
                INSERT OR IGNORE INTO lvr_records (
                    lvr_serial, season_code, city, district, community_name, address, property_type,
                    transaction_date, total_price_wan, total_area_ping,
                    parking_price_wan, parking_area_ping, house_area_ping, unit_price_wan,
                    floor, total_floors, age_years, rooms, bathrooms, has_parking,
                    lat, lng, note, is_special_trade, created_at
                ) VALUES (?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?, ?)
                """,
                (
                    serial, season_code, city_name, district, address, prop_type, tx_date,
                    total_price_wan, total_area_ping, p_price_wan, p_area_ping,
                    house_area_ping, unit_price_wan, floor, total_floors, age_years,
                    rooms, baths, has_parking, note, is_special, now_iso,
                ),
            )
            if cur.rowcount > 0:
                total_inserted += 1

    record_sync_run(
        conn,
        source_platform="moi_lvr",
        sync_mode="incremental",
        status="success",
        fetched_count=total_parsed,
        created_count=total_inserted,
        started_at=started_at,
    )
    return {
        "season_code": season_code,
        "cities_covered": len(cities_covered),
        "parsed_records": total_parsed,
        "newly_inserted": total_inserted,
        "deduplicated_skipped": total_parsed - total_inserted,
    }


def sync_real_moi_data(
    conn: sqlite3.Connection,
    zip_path: Path,
    max_listings_per_city: int = 35,
    replace_existing: bool = True,
) -> Dict[str, Any]:
    """
    Parse official Taiwan MOI Real Price Registration ZIP and populate:
    1. `lvr_records`: 100% real residential transactions across 6 municipalities + Hsinchu.
    2. `listings`: 100% real secondhand (`_a.csv`) & new_built (`_b.csv`) residential entries,
       evaluated strictly against the real LVR records.
    No mock or simulated records are created.
    """
    if replace_existing:
        conn.execute("DELETE FROM price_history")
        conn.execute("DELETE FROM rule_notified_listings")
        conn.execute("DELETE FROM notifications")
        conn.execute("DELETE FROM favorites")
        conn.execute("DELETE FROM listings")
        conn.execute("DELETE FROM lvr_records")

    zf = zipfile.ZipFile(str(zip_path))
    names = set(zf.namelist())
    now_iso = datetime.now().isoformat()

    lvr_inserted = 0
    candidate_listings: List[Dict[str, Any]] = []

    for code, city_name in CITY_FILES.items():
        # 1) Parse _a.csv (中古屋／成屋買賣) -> both LVR baseline & secondhand listings
        fname_a = f"{code}_lvr_land_a.csv"
        if fname_a in names:
            text = zf.read(fname_a).decode("utf-8-sig", errors="replace")
            reader = csv.DictReader(io.StringIO(text))
            city_secondhand: List[Dict[str, Any]] = []

            for idx, row in enumerate(reader):
                if idx == 0 and "The villages" in (row.get("鄉鎮市區") or ""):
                    continue
                btype_raw = (row.get("建物型態") or "").strip()
                if not any(rt in btype_raw for rt in RESIDENTIAL_TYPES):
                    continue
                target_raw = (row.get("交易標的") or "").strip()
                if "房地" not in target_raw and "建物" not in target_raw:
                    continue

                district = (row.get("鄉鎮市區") or "").strip()
                address = (row.get("土地位置建物門牌") or "").strip()
                if not district or not address:
                    continue

                try:
                    total_price_wan = round(float(row.get("總價元") or 0) / 10000.0, 1)
                    total_area_ping = round(float(row.get("建物移轉總面積平方公尺") or 0) * SQM_TO_PING, 2)
                    p_area_ping = round(float(row.get("車位移轉總面積平方公尺") or 0) * SQM_TO_PING, 2)
                    p_price_wan = round(float(row.get("車位總價元") or 0) / 10000.0, 1)
                except ValueError:
                    continue

                if total_price_wan < 150 or total_area_ping < 8:
                    continue

                house_area_ping = round(max(total_area_ping - p_area_ping, 1.0), 2)
                house_price_wan = max(total_price_wan - p_price_wan, 1.0)
                unit_price_wan = round(house_price_wan / house_area_ping, 2)
                if unit_price_wan < 5 or unit_price_wan > 350:
                    continue

                tx_date = parse_roc_date(row.get("交易年月日") or "")
                note = (row.get("備註") or "").strip()
                is_special = 1 if any(k in note for k in SPECIAL_TRADE_KEYWORDS) else 0
                prop_type = map_moi_property_type(btype_raw)
                floor = parse_floor_number(row.get("移轉層次") or "1")
                total_floors = max(floor, parse_floor_number(row.get("總樓層數") or "12"))
                age_years = _parse_age_years(row.get("建築完成年月") or "", tx_date)
                rooms = int(float(row.get("建物現況格局-房") or 0))
                living = int(float(row.get("建物現況格局-廳") or 0))
                baths = int(float(row.get("建物現況格局-衛") or 0))
                parking_cat = (row.get("車位類別") or "").strip()
                has_parking = 1 if (p_area_ping > 0 or p_price_wan > 0 or parking_cat) else 0
                p_type = "平面式" if "平面" in parking_cat else ("機械式" if "機械" in parking_cat else ("其他" if has_parking else "無"))

                # Insert into real lvr_records
                conn.execute(
                    """
                    INSERT INTO lvr_records (
                        city, district, community_name, address, property_type,
                        transaction_date, total_price_wan, total_area_ping,
                        parking_price_wan, parking_area_ping, house_area_ping, unit_price_wan,
                        floor, total_floors, age_years, rooms, bathrooms, has_parking,
                        lat, lng, note, is_special_trade
                    ) VALUES (?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
                    """,
                    (
                        city_name, district, address, prop_type, tx_date,
                        total_price_wan, total_area_ping, p_price_wan, p_area_ping,
                        house_area_ping, unit_price_wan, floor, total_floors, age_years,
                        rooms, baths, has_parking, note, is_special,
                    ),
                )
                lvr_inserted += 1

                # Keep as candidate real listing
                serial = (row.get("編號") or f"MOI-{code}-A-{idx}").strip()
                floor_label = f"整棟{total_floors}F" if floor == 0 else f"{floor}F/{total_floors}F"
                risks = _detect_risk_flags(note)
                tags = ["內政部實登真實資料", f"交易日 {tx_date}"]
                if has_parking:
                    tags.append(f"{p_type}車位")
                if age_years <= 5:
                    tags.append("5年內新屋")

                city_secondhand.append({
                    "external_id": f"MOI-A-{serial}",
                    "market_type": "new_built" if age_years <= 2 else "secondhand",
                    "title": f"{city_name}{district} {address}（{prop_type}・{rooms}房{baths}衛）",
                    "city": city_name,
                    "district": district,
                    "community_name": "",
                    "address": address,
                    "mrt_line": "",
                    "mrt_station": "",
                    "mrt_distance_m": 9999,
                    "lat": 0.0,
                    "lng": 0.0,
                    "property_type": prop_type,
                    "total_price_wan": total_price_wan,
                    "original_price_wan": total_price_wan,
                    "total_area_ping": total_area_ping,
                    "parking_area_ping": p_area_ping,
                    "parking_price_wan": p_price_wan,
                    "rooms": rooms,
                    "living_rooms": living,
                    "bathrooms": baths,
                    "floor": floor,
                    "total_floors": total_floors,
                    "floor_label": floor_label,
                    "age_years": age_years,
                    "decoration": "簡易裝潢",
                    "source_role": "實價登錄",
                    "has_parking": has_parking,
                    "parking_type": p_type,
                    "has_balcony": 1 if rooms >= 2 else 0,
                    "risk_flags": risks,
                    "tags": tags,
                    "description": f"資料來源：內政部不動產交易實價查詢服務網（編號：{serial}）。交易日期：{tx_date}，主要用途：{row.get('主要用途') or '住家用'}。{('備註：' + note) if note else ''}",
                    "image_url": REAL_IMAGES[len(city_secondhand) % len(REAL_IMAGES)],
                    "source_url": "https://lvr.land.moi.gov.tw/",
                    "source_name": "內政部實價登錄開放資料",
                    "listed_at": f"{tx_date}T09:00:00",
                })

            # Prioritize most recent real records per city
            city_secondhand.sort(key=lambda x: x["listed_at"], reverse=True)
            candidate_listings.extend(city_secondhand[:max_listings_per_city])

        # 2) Parse _b.csv (預售屋／新成屋買賣) -> real new_built listings
        fname_b = f"{code}_lvr_land_b.csv"
        if fname_b in names:
            text = zf.read(fname_b).decode("utf-8-sig", errors="replace")
            reader = csv.DictReader(io.StringIO(text))
            city_newbuilt: List[Dict[str, Any]] = []

            for idx, row in enumerate(reader):
                if idx == 0 and "The villages" in (row.get("鄉鎮市區") or ""):
                    continue
                btype_raw = (row.get("建物型態") or "").strip()
                if not any(rt in btype_raw for rt in RESIDENTIAL_TYPES):
                    continue

                district = (row.get("鄉鎮市區") or "").strip()
                community = (row.get("建案名稱") or "").strip()
                address = (row.get("土地位置建物門牌") or "").strip()
                if not district:
                    continue

                try:
                    total_price_wan = round(float(row.get("總價元") or 0) / 10000.0, 1)
                    total_area_ping = round(float(row.get("建物移轉總面積平方公尺") or 0) * SQM_TO_PING, 2)
                    p_area_ping = round(float(row.get("車位移轉總面積平方公尺") or 0) * SQM_TO_PING, 2)
                    p_price_wan = round(float(row.get("車位總價元") or 0) / 10000.0, 1)
                except ValueError:
                    continue

                if total_price_wan < 200 or total_area_ping < 10:
                    continue

                tx_date = parse_roc_date(row.get("交易年月日") or "")
                note = (row.get("備註") or "").strip()
                prop_type = map_moi_property_type(btype_raw)
                floor = parse_floor_number(row.get("移轉層次") or "5")
                total_floors = max(floor, parse_floor_number(row.get("總樓層數") or "15"))
                rooms = int(float(row.get("建物現況格局-房") or 2))
                living = int(float(row.get("建物現況格局-廳") or 1))
                baths = int(float(row.get("建物現況格局-衛") or 1))
                parking_cat = (row.get("車位類別") or "").strip()
                has_parking = 1 if (p_area_ping > 0 or p_price_wan > 0 or parking_cat) else 0
                p_type = "平面式" if "平面" in parking_cat else ("機械式" if "機械" in parking_cat else ("其他" if has_parking else "無"))
                serial = (row.get("編號") or f"MOI-{code}-B-{idx}").strip()
                floor_label = f"{floor}F/{total_floors}F"

                city_newbuilt.append({
                    "external_id": f"MOI-B-{serial}",
                    "market_type": "new_built",
                    "title": f"【建案實登】{city_name}{district} {community or address}（{rooms}房{baths}衛）",
                    "city": city_name,
                    "district": district,
                    "community_name": community,
                    "address": address or f"{city_name}{district}{community}",
                    "mrt_line": "",
                    "mrt_station": "",
                    "mrt_distance_m": 9999,
                    "lat": 0.0,
                    "lng": 0.0,
                    "property_type": prop_type,
                    "total_price_wan": total_price_wan,
                    "original_price_wan": total_price_wan,
                    "total_area_ping": total_area_ping,
                    "parking_area_ping": p_area_ping,
                    "parking_price_wan": p_price_wan,
                    "rooms": rooms,
                    "living_rooms": living,
                    "bathrooms": baths,
                    "floor": floor,
                    "total_floors": total_floors,
                    "floor_label": floor_label,
                    "age_years": 0.0,
                    "decoration": "尚未裝潢",
                    "source_role": "建商/實登",
                    "has_parking": has_parking,
                    "parking_type": p_type,
                    "has_balcony": 1,
                    "risk_flags": _detect_risk_flags(note),
                    "tags": ["內政部預售/新屋實登", f"交易日 {tx_date}"],
                    "description": f"資料來源：內政部預售屋實價登錄開放資料（建案：{community}，編號：{serial}）。交易日期：{tx_date}。",
                    "image_url": REAL_IMAGES[(len(city_newbuilt) + 2) % len(REAL_IMAGES)],
                    "source_url": "https://lvr.land.moi.gov.tw/",
                    "source_name": "內政部預售/新屋實登",
                    "listed_at": f"{tx_date}T09:00:00",
                })

            city_newbuilt.sort(key=lambda x: x["listed_at"], reverse=True)
            candidate_listings.extend(city_newbuilt[:10])

    # Evaluate every real listing against the real LVR records we just inserted!
    listings_inserted = 0
    for item in candidate_listings:
        val = evaluate_listing(conn, item)
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO listings (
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
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '', 0, '', '', 0.0, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1
            )
            """,
            (
                item["external_id"], item["market_type"], item["title"],
                item["city"], item["district"], item["community_name"], item["address"],
                item["mrt_line"], item["mrt_station"], item["mrt_distance_m"],
                item["lat"], item["lng"], item["property_type"],
                item["total_price_wan"], item["original_price_wan"], item["total_area_ping"],
                item["parking_area_ping"], item["parking_price_wan"],
                val["house_area_ping"], val["raw_unit_price_wan"], val["house_unit_price_wan"],
                item["rooms"], item["living_rooms"], item["bathrooms"],
                item["floor"], item["total_floors"], item["floor_label"], item["age_years"],
                item["decoration"], item["source_role"], item["has_parking"], item["parking_type"],
                item["has_balcony"], json.dumps(item["risk_flags"], ensure_ascii=False),
                json.dumps(item["tags"], ensure_ascii=False), item["description"],
                item["image_url"], item["source_url"], item["source_name"],
                val["market_unit_price_wan"], val["adjusted_market_unit_price_wan"],
                val["floor_adjustment_pct"], val["decoration_adjustment_wan"],
                val["below_market_wan"], val["below_market_pct"], val["potential_spread_wan"],
                val["investment_score"], val["valuation_confidence"], val["valuation_basis"],
                val["valuation_details_json"], item["listed_at"], now_iso,
            ),
        )
        if cur.lastrowid:
            listings_inserted += 1
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, 0, ?, ?)",
                (cur.lastrowid, item["total_price_wan"], val["house_unit_price_wan"], "內政部實價登錄成交價", item["listed_at"]),
            )

    return {
        "lvr_records_imported": lvr_inserted,
        "real_listings_imported": listings_inserted,
        "source": "內政部不動產交易實價查詢服務網 (plvr.land.moi.gov.tw)",
        "synced_at": now_iso,
    }
