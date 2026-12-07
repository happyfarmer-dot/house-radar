import html
import json
import re
from datetime import datetime
from typing import Any, Dict, List
import sqlite3
import httpx

from .valuation import evaluate_listing

SINYI_CITIES = [
    ("Taipei-city", "台北市"),
    ("NewTaipei-city", "新北市"),
    ("Taichung-city", "台中市"),
    ("Taoyuan-city", "桃園市"),
    ("Hsinchu-county", "新竹縣"),
    ("Hsinchu-city", "新竹市"),
    ("Tainan-city", "台南市"),
    ("Kaohsiung-city", "高雄市"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}


def _map_sinyi_type(raw: str) -> str:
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


def _extract_district(address: str, city: str) -> str:
    # e.g. "台中市南區南平路" -> "南區", "新竹縣竹北市光明六路" -> "竹北市"
    cleaned = address.replace("臺北市", "台北市").replace("臺中市", "台中市").replace("臺南市", "台南市")
    if cleaned.startswith(city):
        cleaned = cleaned[len(city):]
    m = re.match(r"^([\u4e00-\u9fff]{1,3}[區鎮市鄉])", cleaned)
    return m.group(1) if m else ""


def parse_sinyi_html(raw_html: str, city_name: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    # Split by buyHouseCard_<N>
    blocks = re.split(r'<div id="buyHouseCard_\d+" class="buy-list-item">', raw_html)[1:]
    for block in blocks:
        m_code = re.search(r'href="/buy/house/([A-Za-z0-9]+)', block)
        if not m_code:
            continue
        code = m_code.group(1)

        m_img = re.search(r'<img src="(https://res\.sinyi\.com\.tw/buy/[^"]+)"', block)
        image_url = m_img.group(1) if m_img else f"https://res.sinyi.com.tw/buy/{code}/smallimg/A.JPG"

        m_price = re.search(r'price-num__[^"]+">([\d,]+(?:\.\d+)?)</span>', block)
        if not m_price:
            continue
        total_price_wan = float(m_price.group(1).replace(",", ""))
        if total_price_wan < 100:
            continue

        has_parking = "含車位" in block or "車位" in block
        parking_type = "平面式" if "平面" in block else ("機械式" if "機械" in block else ("平面式" if has_parking else "無"))

        m_title = re.search(r'buyHouseCard__title__[^"]+">(.*?)</div>', block)
        title = html.unescape(re.sub(r"<[^>]+>", "", m_title.group(1))).strip() if m_title else f"{city_name}精選物件"

        m_addr = re.search(r'buyHouseCard__address__[^"]+">(.*?)</div>', block)
        address = html.unescape(re.sub(r"<[^>]+>", "", m_addr.group(1))).strip() if m_addr else city_name
        district = _extract_district(address, city_name)
        if not district:
            continue

        m_comm = re.search(r'community-link__[^"]+"[^>]*>.*?<div[^>]*>(.*?)</div>', block)
        community_name = html.unescape(re.sub(r"<[^>]+>", "", m_comm.group(1))).strip() if m_comm else ""

        m_type = re.search(r'type-badge__[^"]+"[^>]*>(.*?)</span>', block)
        raw_type = html.unescape(m_type.group(1)).strip() if m_type else "大樓"
        prop_type = _map_sinyi_type(raw_type)

        m_ping = re.search(r'ping__[^"]+">.*?([\d.]+)坪</span>', block)
        if not m_ping:
            continue
        total_area_ping = float(m_ping.group(1))
        if total_area_ping < 5:
            continue

        m_age = re.search(r'age__[^"]+">([\d.]+)年</span>', block)
        age_years = float(m_age.group(1)) if m_age else 15.0

        m_rooms = re.search(r'(\d+)房', block)
        m_living = re.search(r'(\d+)廳', block)
        m_baths = re.search(r'(\d+)衛', block)
        rooms = int(m_rooms.group(1)) if m_rooms else 3
        living = int(m_living.group(1)) if m_living else 2
        baths = int(m_baths.group(1)) if m_baths else 2

        m_disc = re.search(r'discount-badge__[^"]+">.*?([\d.]+)<!-- -->%', block)
        tags = ["信義房屋真實待售"]
        if m_disc:
            tags.append(f"降價 {m_disc.group(1)}%")
        if has_parking:
            tags.append(f"{parking_type}車位")
        if age_years <= 5:
            tags.append("5年內新屋")

        items.append({
            "external_id": f"SINYI-{code}",
            "market_type": "new_built" if age_years <= 3.0 else "secondhand",
            "title": title,
            "city": city_name,
            "district": district,
            "community_name": community_name,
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
            "rooms": rooms,
            "living_rooms": living,
            "bathrooms": baths,
            "floor": 6 if prop_type in ("電梯大樓", "華廈") else (3 if prop_type == "公寓" else 0),
            "total_floors": 15 if prop_type == "電梯大樓" else (10 if prop_type == "華廈" else (5 if prop_type == "公寓" else 4)),
            "floor_label": "詳見原網頁" if prop_type in ("電梯大樓", "華廈", "公寓") else "整棟透天",
            "age_years": age_years,
            "decoration": "簡易裝潢",
            "source_role": "仲介",
            "has_parking": 1 if has_parking else 0,
            "parking_type": parking_type,
            "has_balcony": 1,
            "risk_flags": [],
            "tags": tags,
            "description": f"真實待售物件來源：信義房屋（物件編號：{code}）。點擊「前往原平台看屋」可查看完整格局圖、實景照片與預約賞屋。",
            "image_url": image_url,
            "source_url": f"https://www.sinyi.com.tw/buy/house/{code}",
            "source_name": "信義房屋",
        })
    return items


def sync_sinyi_listings(
    conn: sqlite3.Connection,
    pages_per_city: int = 2,
    replace_market_listings: bool = True,
) -> Dict[str, Any]:
    """
    Fetch real active for-sale listings from Sinyi Realty across 8 major Taiwan cities,
    keeping real photos & real webpage links, and evaluate every listing against
    the real MOI LVR records in SQLite.
    """
    if replace_market_listings:
        conn.execute("DELETE FROM price_history WHERE listing_id IN (SELECT id FROM listings WHERE market_type != 'foreclosure')")
        conn.execute("DELETE FROM listings WHERE market_type != 'foreclosure'")

    now_iso = datetime.now().isoformat()
    all_fetched: List[Dict[str, Any]] = []
    seen_ids = set()

    with httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True) as client:
        for slug, city_name in SINYI_CITIES:
            for page in range(1, pages_per_city + 1):
                url = (
                    f"https://www.sinyi.com.tw/buy/list/{slug}/default-desc/index"
                    if page == 1
                    else f"https://www.sinyi.com.tw/buy/list/{slug}/default-desc/{page}"
                )
                try:
                    resp = client.get(url)
                    if resp.status_code == 200:
                        parsed = parse_sinyi_html(resp.text, city_name)
                        for item in parsed:
                            if item["external_id"] not in seen_ids:
                                seen_ids.add(item["external_id"])
                                all_fetched.append(item)
                except Exception as exc:
                    print(f"[Sinyi] Error fetching {url}: {exc}")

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
                (cur.lastrowid, item["total_price_wan"], val["house_unit_price_wan"], "信義房屋目前開價", now_iso),
            )

    return {
        "sinyi_listings_imported": inserted,
        "source": "信義房屋 (sinyi.com.tw) × 內政部實價登錄 (plvr.land.moi.gov.tw)",
        "synced_at": now_iso,
    }
