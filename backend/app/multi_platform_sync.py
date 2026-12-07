import html
import json
import re
from datetime import datetime
from typing import Any, Dict, List
import sqlite3
from urllib.parse import quote
import httpx

from .sinyi_sync import HEADERS, SINYI_CITIES, _extract_district, _map_sinyi_type, parse_sinyi_html
from .valuation import evaluate_listing

TW_CITIES = [
    "台北市",
    "新北市",
    "台中市",
    "桃園市",
    "新竹縣",
    "新竹市",
    "台南市",
    "高雄市",
]


def parse_hb_group_html(raw_html: str, city_name: str, base_url: str, source_name: str, prefix: str) -> List[Dict[str, Any]]:
    """
    Parse SSR listing cards from 住商不動產 (hbhousing.com.tw) or 大家房屋 (great-home.com.tw).
    Both share the same Nuxt 3 SSR card markup.
    """
    items: List[Dict[str, Any]] = []
    clean = re.sub(r'data:image/svg\+xml[^"]+', "", raw_html)
    sections = re.split(r'<section class="@container"[^>]*>', clean)[1:]

    for sec in sections:
        m_sn = re.search(r'href="/detail\?sn=([A-Za-z0-9]+)"', sec)
        if not m_sn:
            continue
        sn = m_sn.group(1)

        m_img = re.search(r'<img src="(https://img\.[^"]+\.(?:jpg|jpeg|webp)[^"]*)"', sec, re.I)
        if not m_img:
            continue
        image_url = m_img.group(1)

        m_title = re.search(r'href="/detail\?sn=' + re.escape(sn) + r'"[^>]*>(.*?)</a>', sec)
        title = html.unescape(re.sub(r"<[^>]+>", "", m_title.group(1))).strip() if m_title else f"{city_name}精選物件"

        m_addr = re.search(r'i-carbon-location-filled[^>]*></i><span[^>]*>(.*?)</span>', sec)
        address = html.unescape(re.sub(r"<[^>]+>", "", m_addr.group(1))).replace("\u200b", "").strip() if m_addr else city_name
        district = _extract_district(address, city_name)
        if not district:
            continue

        # Specs: e.g. 公寓 | 3房(室)2廳2衛 | 45年 | 4樓/5樓 | 建坪 | 31.64坪
        m_spec = re.search(r'i-ph-house-fill[^>]*></i><span[^>]*>(.*?)</span>', sec)
        spec_text = html.unescape(re.sub(r"<[^>]+>", "", m_spec.group(1))).strip() if m_spec else ""

        m_ping = re.search(r'([\d.]+)\s*坪', spec_text)
        if not m_ping:
            continue
        total_area_ping = float(m_ping.group(1))
        if total_area_ping < 5:
            continue

        prop_type = _map_sinyi_type(spec_text.split("|")[0] if "|" in spec_text else "電梯大樓")
        m_age = re.search(r'([\d.]+)\s*年', spec_text)
        age_years = float(m_age.group(1)) if m_age else 18.0

        m_rooms = re.search(r'(\d+)\s*房', spec_text)
        m_living = re.search(r'(\d+)\s*廳', spec_text)
        m_baths = re.search(r'(\d+)\s*衛', spec_text)
        rooms = int(m_rooms.group(1)) if m_rooms else 3
        living = int(m_living.group(1)) if m_living else 2
        baths = int(m_baths.group(1)) if m_baths else 2

        m_floor = re.search(r'(\d+)樓/(\d+)樓', spec_text)
        if m_floor:
            floor = int(m_floor.group(1))
            total_floors = max(floor, int(m_floor.group(2)))
            floor_label = f"{floor}F/{total_floors}F"
        else:
            floor = 0 if prop_type in ("透天厝", "別墅") else 5
            total_floors = 4 if prop_type in ("透天厝", "別墅") else 12
            floor_label = f"整棟{total_floors}F" if floor == 0 else "詳見原網頁"

        # Current price & optional original price
        m_price = re.search(r'text-error[^>]*><span[^>]*>([\d,]+(?:\.\d+)?)</span>\s*萬', sec)
        if not m_price:
            continue
        total_price_wan = float(m_price.group(1).replace(",", ""))
        if total_price_wan < 100:
            continue

        m_orig = re.search(r'line-through[^>]*>([\d,]+(?:\.\d+)?)萬', sec)
        orig_price_wan = float(m_orig.group(1).replace(",", "")) if m_orig else total_price_wan

        has_parking = "車位" in title or "車位" in spec_text or "平車" in title
        parking_type = "平面式" if ("平面" in title or "平車" in title) else ("機械式" if "機械" in title else ("平面式" if has_parking else "無"))

        raw_tags = re.findall(r'<div class="tag"[^>]*>(.*?)</div>', sec)
        tags = [f"{source_name}真實待售"] + [html.unescape(t).strip() for t in raw_tags[:3] if t.strip()]

        items.append({
            "external_id": f"{prefix}-{sn}",
            "market_type": "new_built" if age_years <= 3.0 else "secondhand",
            "title": title,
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
            "original_price_wan": orig_price_wan,
            "total_area_ping": total_area_ping,
            "parking_area_ping": 0.0,
            "parking_price_wan": 0.0,
            "rooms": rooms,
            "living_rooms": living,
            "bathrooms": baths,
            "floor": floor,
            "total_floors": total_floors,
            "floor_label": floor_label,
            "age_years": age_years,
            "decoration": "簡易裝潢",
            "source_role": "仲介",
            "has_parking": 1 if has_parking else 0,
            "parking_type": parking_type,
            "has_balcony": 1,
            "risk_flags": [],
            "tags": tags,
            "description": f"真實待售物件來源：{source_name}（物件編號：{sn}）。{spec_text}。點擊「前往{source_name}看屋」可查看完整實景照片與預約賞屋。",
            "image_url": image_url,
            "source_url": f"{base_url}/detail?sn={sn}",
            "source_name": source_name,
        })
    return items


def sync_all_platforms(conn: sqlite3.Connection, replace_market_listings: bool = True) -> Dict[str, Any]:
    """
    Aggregate real active for-sale listings from multiple major Taiwan real estate platforms:
    1. 信義房屋 (sinyi.com.tw)
    2. 住商不動產 (hbhousing.com.tw)
    3. 大家房屋 (great-home.com.tw)
    Evaluate all listings against official MOI Real Price Registration (實價登錄) records.
    """
    if replace_market_listings:
        conn.execute("DELETE FROM price_history WHERE listing_id IN (SELECT id FROM listings WHERE market_type != 'foreclosure')")
        conn.execute("DELETE FROM listings WHERE market_type != 'foreclosure'")

    now_iso = datetime.now().isoformat()
    all_fetched: List[Dict[str, Any]] = []
    seen_ids = set()
    counts = {"信義房屋": 0, "住商不動產": 0, "大家房屋": 0}

    with httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True) as client:
        # 1. 信義房屋 (8 cities x 1 page)
        for slug, city_name in SINYI_CITIES:
            try:
                r = client.get(f"https://www.sinyi.com.tw/buy/list/{slug}/default-desc/index")
                if r.status_code == 200:
                    for item in parse_sinyi_html(r.text, city_name):
                        if item["external_id"] not in seen_ids:
                            seen_ids.add(item["external_id"])
                            all_fetched.append(item)
                            counts["信義房屋"] += 1
            except Exception as e:
                print(f"[Sinyi] {city_name} err: {e}")

        # 2. 住商不動產 (8 cities)
        for city_name in TW_CITIES:
            try:
                r = client.get(f"https://www.hbhousing.com.tw/BuyHouse/{quote(city_name)}/")
                if r.status_code == 200:
                    for item in parse_hb_group_html(r.text, city_name, "https://www.hbhousing.com.tw", "住商不動產", "HB"):
                        if item["external_id"] not in seen_ids:
                            seen_ids.add(item["external_id"])
                            all_fetched.append(item)
                            counts["住商不動產"] += 1
            except Exception as e:
                print(f"[HBHousing] {city_name} err: {e}")

        # 3. 大家房屋 (8 cities)
        for city_name in TW_CITIES:
            try:
                r = client.get(f"https://www.great-home.com.tw/BuyHouse/{quote(city_name)}/")
                if r.status_code == 200:
                    for item in parse_hb_group_html(r.text, city_name, "https://www.great-home.com.tw", "大家房屋", "GH"):
                        if item["external_id"] not in seen_ids:
                            seen_ids.add(item["external_id"])
                            all_fetched.append(item)
                            counts["大家房屋"] += 1
            except Exception as e:
                print(f"[GreatHome] {city_name} err: {e}")

    inserted = 0
    for item in all_fetched:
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
                val["valuation_details_json"], now_iso, now_iso,
            ),
        )
        if cur.lastrowid:
            inserted += 1
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, 0, ?, ?)",
                (cur.lastrowid, item["total_price_wan"], val["house_unit_price_wan"], f"{item['source_name']}目前開價", now_iso),
            )

    return {
        "total_imported": inserted,
        "by_platform": counts,
        "synced_at": now_iso,
    }
