import json
import re
from datetime import datetime
from typing import Any, Dict, List
import sqlite3
import httpx

from .importers import parse_roc_date
from .valuation import evaluate_listing

TFASC_API_URL = "https://www.tfasc.com.tw/Product/BuzRealEstate/ReadDataThreeWinHouse"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Content-Type": "application/json",
}

FALLBACK_IMAGE = "https://images.unsplash.com/photo-1560518883-ce09059eeffa?auto=format&fit=crop&w=800&q=80"


def _normalize_city(raw: str) -> str:
    return (raw or "").replace("臺", "台").strip()


def _detect_prop_type(title: str, address: str, house_type: str) -> str:
    text = f"{title} {address} {house_type}"
    if "別墅" in text:
        return "別墅"
    if "透天" in text:
        return "透天厝"
    if "公寓" in text:
        return "公寓"
    if "華廈" in text:
        return "華廈"
    return "電梯大樓"


def sync_tfasc_foreclosures(conn: sqlite3.Connection, replace_foreclosures: bool = True) -> Dict[str, Any]:
    """
    Fetch real foreclosure / gold-auction (金拍屋・公正第三人拍賣) listings from
    台灣金融資產服務股份有限公司 (tfasc.com.tw) with real photos & webpage links,
    and evaluate every listing against real MOI LVR records.
    """
    if replace_foreclosures:
        conn.execute("DELETE FROM price_history WHERE listing_id IN (SELECT id FROM listings WHERE market_type = 'foreclosure')")
        conn.execute("DELETE FROM listings WHERE market_type = 'foreclosure'")

    now_iso = datetime.now().isoformat()
    raw_items: List[Dict[str, Any]] = []
    seen_ids = set()

    with httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True) as client:
        for req_type in ("ImpartialThird", "1"):
            try:
                r = client.post(TFASC_API_URL, json={"type": req_type, "page": 1, "pageSize": 50})
                if r.status_code == 200:
                    data = r.json().get("Data") or []
                    for row in data:
                        rid = row.get("Id") or row.get("BuzSaleMainId")
                        if not rid or rid in seen_ids:
                            continue
                        seen_ids.add(rid)
                        raw_items.append(row)
            except Exception as exc:
                print(f"[TFASC] Error fetching type={req_type}: {exc}")

    inserted = 0
    for row in raw_items:
        rid = row.get("Id") or row.get("BuzSaleMainId")
        city = _normalize_city(row.get("Hsimun") or "")
        district = (row.get("Ctmd") or "").strip()
        if not city or not district:
            continue

        min_price_ntd = float(row.get("MinPrice") or 0)
        total_price_wan = round(min_price_ntd / 10000.0, 1)
        total_area_ping = float(row.get("ping") or 0)
        if total_price_wan < 80 or total_area_ping < 5:
            continue

        # Skip pure land parcels
        s_prop = (row.get("sPropType") or row.get("sHouseType") or "").strip()
        if s_prop == "土地":
            continue

        title_raw = (row.get("Registeno") or row.get("BuzSaleAdd") or f"{city}{district}金拍屋").strip()
        address = (row.get("BuzSaleAdd") or row.get("MapAdd") or f"{city}{district}").strip()
        prop_type = _detect_prop_type(title_raw, address, s_prop)

        deposit_wan = round(float(row.get("Margin") or (min_price_ntd * 0.2)) / 10000.0, 1)
        auction_date = parse_roc_date(row.get("sSaleDate") or "")

        # Handover & fractional check
        s_confirm = (row.get("sIsConfirm") or "").strip()
        handover = "點交" if s_confirm == "是" else ("不點交" if s_confirm == "否" else "部分點交")
        rrange = (row.get("Rrange") or "1分之1").strip()
        is_fractional = 0 if ("1分之1" in rrange or "全部" in rrange or rrange == "") else 1

        # Auction round heuristic from title or default 2
        a_round = 1
        if "二拍" in title_raw or "第2拍" in title_raw:
            a_round = 2
        elif "三拍" in title_raw or "第3拍" in title_raw:
            a_round = 3
        elif "應買" in title_raw or "特拍" in title_raw:
            a_round = 4

        risks: List[str] = []
        if handover == "不點交":
            risks.append("不點交")
        if is_fractional:
            risks.append("持分")

        photo_top = (row.get("PhotoTop") or "").strip()
        image_url = (
            f"https://tfasc.blob.core.windows.net/buztrdsalephoto/{photo_top}"
            if photo_top
            else FALLBACK_IMAGE
        )
        source_url = f"https://www.tfasc.com.tw/Product/BuzRealEstate/Detail?id={rid}"
        case_no = (row.get("sCrmNo") or f"TFASC-{rid}").strip()

        m_floor = re.search(r"(\d+)樓", address)
        floor = int(m_floor.group(1)) if m_floor else (0 if prop_type in ("透天厝", "別墅") else 5)
        total_floors = max(floor, 12 if prop_type == "電梯大樓" else 5)
        floor_label = f"整棟{total_floors}F" if floor == 0 else f"{floor}F"

        tags = ["台灣金服真實拍賣", handover]
        if row.get("CrmId"):
            tags.append(str(row.get("CrmId")))

        item = {
            "external_id": f"TFASC-{rid}",
            "market_type": "foreclosure",
            "title": title_raw,
            "city": city,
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
            "parking_area_ping": 0.0,
            "parking_price_wan": 0.0,
            "rooms": 3,
            "living_rooms": 2,
            "bathrooms": 2,
            "floor": floor,
            "total_floors": total_floors,
            "floor_label": floor_label,
            "age_years": 20.0,
            "decoration": "尚未裝潢",
            "source_role": "台灣金服",
            "has_parking": 1 if "車位" in title_raw else 0,
            "parking_type": "平面式" if "車位" in title_raw else "無",
            "has_balcony": 1,
            "risk_flags": risks,
            "tags": tags,
            "description": f"真實拍賣公告來源：台灣金融資產服務股份有限公司（案號：{case_no}），持分範圍：{rrange}，點交狀態：{handover}，保證金 {deposit_wan} 萬，開標日 {auction_date}。",
            "image_url": image_url,
            "source_url": source_url,
            "source_name": "台灣金服(金拍屋)",
            "auction_round": a_round,
            "handover_status": handover,
            "is_fractional": is_fractional,
            "court_name": "台灣金融資產服務公司",
            "case_number": case_no,
            "deposit_wan": deposit_wan,
            "auction_date": auction_date,
        }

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
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1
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
                item["has_balcony"], json.dumps(risks, ensure_ascii=False),
                json.dumps(tags, ensure_ascii=False), item["description"],
                item["image_url"], item["source_url"], item["source_name"],
                a_round, handover, is_fractional, item["court_name"], case_no,
                deposit_wan, auction_date,
                val["market_unit_price_wan"], val["adjusted_market_unit_price_wan"],
                val["floor_adjustment_pct"], val["decoration_adjustment_wan"],
                val["below_market_wan"], val["below_market_pct"], val["potential_spread_wan"],
                val["investment_score"], val["valuation_confidence"], val["valuation_basis"],
                val["valuation_details_json"], now_iso, now_iso,
            ),
        )
        if cur.lastrowid:
            inserted += 1
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (cur.lastrowid, total_price_wan, val["house_unit_price_wan"], a_round, "台灣金服公告底價", now_iso),
            )

    return {
        "tfasc_foreclosures_imported": inserted,
        "source": "台灣金服 (tfasc.com.tw)",
        "synced_at": now_iso,
    }
