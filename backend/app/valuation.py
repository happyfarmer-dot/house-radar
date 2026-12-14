import json
import math
import statistics
from datetime import datetime, timedelta
from typing import Any, Dict, List, Tuple
import sqlite3


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    if not (lat1 and lng1 and lat2 and lng2):
        return 999999.0
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_floor_adjustment(floor: int, total_floors: int, property_type: str) -> Tuple[float, str]:
    """
    Strict investor floor adjustment factor (%).
    Returns (adjustment_pct, explanation_text).
    """
    if property_type in ("別墅", "透天厝") or floor == 0:
        return 0.0, "透天／整棟無樓層折價 (0%)"
    if floor < 0:
        return -18.0, "地下室樓層折價 (-18%)"
    if property_type == "公寓":
        if floor == 1:
            return 8.0, "公寓 1 樓具商業／免爬樓梯優勢 (+8%)"
        if floor == 2:
            return 2.0, "公寓 2 樓黃金樓層 (+2%)"
        if floor == 3:
            return 0.0, "公寓 3 樓標準基準 (0%)"
        if floor == 4:
            return -5.0, "公寓 4 樓爬梯與數字折價 (-5%)"
        if floor >= 5:
            return -8.0, "公寓 5 樓以上高爬梯折價 (-8%)"
    # 電梯大樓 / 華廈
    if floor == 1:
        return -4.0, "大樓 1 樓隱私與採光折價 (-4%)"
    if floor == 2:
        return -5.0, "2 樓管線轉折層折價 (-5%)"
    if floor == 4:
        return -3.0, "4 樓忌諱樓層微幅折價 (-3%)"
    if total_floors >= 5 and floor == total_floors:
        return -4.0, "頂樓日曬與防水風險折價 (-4%)"
    if total_floors >= 10 and floor >= int(total_floors * 0.7):
        return 3.0, "中高樓層景觀採光加價 (+3%)"
    return 0.0, "標準中樓層無修正 (0%)"


def compute_decoration_adjustment(decoration: str, market_type: str) -> Tuple[float, str]:
    """
    Strict investor decoration adjustment in 萬/坪 relative to typical '簡易裝潢' baseline.
    """
    if market_type == "foreclosure":
        return -2.5, "法拍屋無法預先看屋，預估基本整修準備金 (-2.5萬/坪)"
    mapping = {
        "未提供": (0.0, "未提供裝潢資訊，不進行裝潢加減價 (0萬/坪)"),
        "尚未裝潢": (-2.0, "尚未裝潢／毛胚或老舊屋況，預扣基本裝修成本 (-2.0萬/坪)"),
        "簡易裝潢": (0.0, "簡易裝潢符合實登平均屋況基準 (0萬/坪)"),
        "中檔裝潢": (1.5, "中檔裝潢具免大幅整理價值 (+1.5萬/坪)"),
        "高檔裝潢": (3.2, "高檔設計裝潢折算殘值加價 (+3.2萬/坪)"),
    }
    return mapping.get(decoration, (0.0, "未提供裝潢資訊 (0萬/坪)"))


def compute_parking_deduction(
    total_price_wan: float,
    total_area_ping: float,
    parking_area_ping: float,
    parking_price_wan: float,
    has_parking: int,
    parking_type: str,
    city: str,
) -> Tuple[float, float, float, str]:
    """
    Deduct parking area and estimated/actual parking price to isolate pure house unit price.
    Returns (house_area_ping, house_unit_price_wan, used_parking_price_wan, note).
    """
    raw_unit = round(total_price_wan / max(total_area_ping, 1.0), 2)
    if not has_parking and parking_area_ping <= 0:
        return round(total_area_ping, 2), raw_unit, 0.0, "無車位，直接以建物總坪數計算單價"

    used_p_area = parking_area_ping
    if used_p_area <= 0 and has_parking:
        used_p_area = 9.0 if "平面" in parking_type else 5.5
        if total_area_ping <= used_p_area + 5:
            used_p_area = 0.0

    used_p_price = parking_price_wan
    if used_p_price <= 0 and used_p_area > 0:
        # City-aware standard parking price estimation (萬)
        base_flat = {
            "台北市": 280.0,
            "新北市": 210.0,
            "新竹市": 190.0,
            "新竹縣": 180.0,
            "台中市": 170.0,
            "桃園市": 175.0,
            "台南市": 145.0,
            "高雄市": 160.0,
        }.get(city, 150.0)
        if parking_type == "機械式":
            used_p_price = round(base_flat * 0.62, 1)
        elif parking_type == "平面+機械":
            used_p_price = round(base_flat * 1.55, 1)
        else:
            used_p_price = base_flat

    house_area = max(total_area_ping - used_p_area, 1.0)
    house_price = max(total_price_wan - used_p_price, 1.0)
    house_unit = round(house_price / house_area, 2)
    note = f"拆算車位（約 {used_p_area:.1f} 坪／{used_p_price:.0f} 萬）後，純房屋面積 {house_area:.1f} 坪"
    return round(house_area, 2), house_unit, round(used_p_price, 1), note


def evaluate_listing(conn: sqlite3.Connection, listing: Dict[str, Any]) -> Dict[str, Any]:
    """
    Strict Investor Valuation Engine:
    1. Tiered LVR median (excludes special/relative trades):
       - Tier 1 (high): Same community within 12 months (>= 3 comps)
       - Tier 2 (medium): Nearby 500m same property_type & similar age (+-10 yrs) within 12 months (>= 3 comps)
       - Tier 3 (low): Same district & same property_type within 18 months
    2. Deduct parking area & price for pure house unit price
    3. Apply floor adjustment factor (%) + decoration adjustment (萬/坪)
    4. Calculate below_market_wan, below_market_pct, potential_spread_wan, investment_score (0-100)
    """
    cutoff_12m = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    cutoff_18m = (datetime.now() - timedelta(days=545)).strftime("%Y-%m-%d")

    city = listing["city"]
    district = listing["district"]
    community = (listing.get("community_name") or "").strip()
    prop_type = listing["property_type"]
    age_years = float(listing.get("age_years") or 0)
    lat = float(listing.get("lat") or 0)
    lng = float(listing.get("lng") or 0)

    comps: List[Dict[str, Any]] = []
    confidence = "low"
    basis = ""

    # Tier 1: Same community within 12 months
    if community:
        rows = conn.execute(
            """
            SELECT * FROM lvr_records
            WHERE city = ? AND district = ? AND community_name = ?
              AND is_special_trade = 0 AND transaction_date >= ?
            ORDER BY transaction_date DESC
            """,
            (city, district, community, cutoff_12m),
        ).fetchall()
        if len(rows) >= 3:
            comps = [dict(r) for r in rows]
            confidence = "high"
            basis = f"同社區「{community}」近12個月實登中位數（{len(comps)}筆）"

    # Tier 2: Nearby 500m same type & similar age within 12 months
    if not comps and lat and lng:
        rows = conn.execute(
            """
            SELECT * FROM lvr_records
            WHERE city = ? AND property_type = ?
              AND is_special_trade = 0 AND transaction_date >= ?
            ORDER BY transaction_date DESC
            """,
            (city, prop_type, cutoff_12m),
        ).fetchall()
        nearby = []
        for r in rows:
            rd = dict(r)
            dist = haversine_m(lat, lng, rd["lat"], rd["lng"])
            if dist <= 650 and abs((rd["age_years"] or 0) - age_years) <= 12:
                rd["distance_m"] = round(dist)
                nearby.append(rd)
        if len(nearby) >= 3:
            comps = nearby[:20]
            confidence = "medium"
            basis = f"周邊 500m 同型態相近屋齡近12個月實登中位數（{len(comps)}筆）"

    # Tier 3: Same district & same type
    if not comps:
        rows = conn.execute(
            """
            SELECT * FROM lvr_records
            WHERE city = ? AND district = ? AND property_type = ?
              AND is_special_trade = 0 AND transaction_date >= ?
            ORDER BY transaction_date DESC
            LIMIT 25
            """,
            (city, district, prop_type, cutoff_18m),
        ).fetchall()
        if rows:
            comps = [dict(r) for r in rows]
            confidence = "low" if len(comps) < 5 else "medium"
            basis = f"{city}{district} 同型態實登中位數（{len(comps)}筆）"

    # Fallback: Same city
    if not comps:
        rows = conn.execute(
            """
            SELECT * FROM lvr_records
            WHERE city = ? AND is_special_trade = 0
            ORDER BY transaction_date DESC
            LIMIT 20
            """,
            (city,),
        ).fetchall()
        comps = [dict(r) for r in rows]
        confidence = "low"
        basis = f"{city}區域參考實登中位數（{len(comps)}筆）" if comps else "尚無對應實登樣本"

    house_area_ping, house_unit_price_wan, used_parking_price_wan, parking_note = compute_parking_deduction(
        total_price_wan=float(listing["total_price_wan"]),
        total_area_ping=float(listing["total_area_ping"]),
        parking_area_ping=float(listing.get("parking_area_ping") or 0),
        parking_price_wan=float(listing.get("parking_price_wan") or 0),
        has_parking=int(listing.get("has_parking") or 0),
        parking_type=listing.get("parking_type") or "無",
        city=city,
    )
    raw_unit_price_wan = round(float(listing["total_price_wan"]) / max(float(listing["total_area_ping"]), 1.0), 2)

    if comps:
        unit_prices = [float(c["unit_price_wan"]) for c in comps]
        market_unit_price = round(statistics.median(unit_prices), 2)
    else:
        market_unit_price = house_unit_price_wan

    floor_adj_pct, floor_note = compute_floor_adjustment(
        int(listing.get("floor") or 1),
        int(listing.get("total_floors") or 1),
        prop_type,
    )
    deco_adj_wan, deco_note = compute_decoration_adjustment(
        listing.get("decoration") or "簡易裝潢",
        listing.get("market_type") or "secondhand",
    )

    adjusted_market_unit = round(market_unit_price * (1.0 + floor_adj_pct / 100.0) + deco_adj_wan, 2)
    adjusted_market_unit = max(adjusted_market_unit, 1.0)

    below_market_wan = round(adjusted_market_unit - house_unit_price_wan, 2)
    below_market_pct = round((below_market_wan / adjusted_market_unit) * 100.0, 1) if adjusted_market_unit > 0 else 0.0
    potential_spread_wan = round(below_market_wan * house_area_ping, 1)

    # Risk flags penalty
    risk_flags = listing.get("risk_flags") or []
    if isinstance(risk_flags, str):
        try:
            risk_flags = json.loads(risk_flags)
        except Exception:
            risk_flags = []

    # Investment Score (0 ~ 100)
    # 1) Discount depth (up to 55 pts): 25%+ discount => full 55 pts
    discount_pts = max(0.0, min(55.0, (below_market_pct / 25.0) * 55.0)) if below_market_pct > 0 else 0.0
    # 2) Unit price spread (up to 20 pts): 15萬/坪+ => full 20 pts
    spread_pts = max(0.0, min(20.0, (below_market_wan / 15.0) * 20.0)) if below_market_wan > 0 else 0.0
    # 3) Confidence bonus (up to 15 pts)
    conf_pts = {"high": 15.0, "medium": 10.0, "low": 4.0}.get(confidence, 4.0)
    # 4) Liquidity / fundamentals (up to 10 pts)
    liq_pts = 0.0
    if int(listing.get("mrt_distance_m") or 9999) <= 800:
        liq_pts += 4.0
    if int(listing.get("has_parking") or 0) == 1:
        liq_pts += 3.0
    if float(listing.get("age_years") or 30) <= 20:
        liq_pts += 3.0

    # Risk penalties
    risk_penalty = 0.0
    for rf in risk_flags:
        if rf in ("凶宅", "海砂/輻射屋"):
            risk_penalty += 30.0
        elif rf in ("持分", "不點交"):
            risk_penalty += 22.0
        elif rf in ("地上權", "頂加"):
            risk_penalty += 12.0
        else:
            risk_penalty += 8.0

    raw_score = discount_pts + spread_pts + conf_pts + liq_pts - risk_penalty
    investment_score = int(max(5, min(99, round(raw_score))))

    details = {
        "parking_note": parking_note,
        "used_parking_price_wan": used_parking_price_wan,
        "floor_note": floor_note,
        "decoration_note": deco_note,
        "comp_count": len(comps),
        "comp_ids": [c["id"] for c in comps[:12]],
        "score_breakdown": {
            "discount_pts": round(discount_pts, 1),
            "spread_pts": round(spread_pts, 1),
            "confidence_pts": round(conf_pts, 1),
            "liquidity_pts": round(liq_pts, 1),
            "risk_penalty": round(risk_penalty, 1),
        },
        "risk_flags": risk_flags,
    }

    return {
        "house_area_ping": house_area_ping,
        "raw_unit_price_wan": raw_unit_price_wan,
        "house_unit_price_wan": house_unit_price_wan,
        "market_unit_price_wan": market_unit_price,
        "adjusted_market_unit_price_wan": adjusted_market_unit,
        "floor_adjustment_pct": floor_adj_pct,
        "decoration_adjustment_wan": deco_adj_wan,
        "below_market_wan": below_market_wan,
        "below_market_pct": below_market_pct,
        "potential_spread_wan": potential_spread_wan,
        "investment_score": investment_score,
        "valuation_confidence": confidence,
        "valuation_basis": basis,
        "valuation_details_json": json.dumps(details, ensure_ascii=False),
    }


def recalculate_all_listings(conn: sqlite3.Connection) -> int:
    rows = conn.execute("SELECT * FROM listings WHERE is_active = 1").fetchall()
    updated = 0
    for r in rows:
        ld = dict(r)
        val = evaluate_listing(conn, ld)
        conn.execute(
            """
            UPDATE listings SET
                house_area_ping = ?,
                raw_unit_price_wan = ?,
                house_unit_price_wan = ?,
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
                valuation_details_json = ?
            WHERE id = ?
            """,
            (
                val["house_area_ping"],
                val["raw_unit_price_wan"],
                val["house_unit_price_wan"],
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
                ld["id"],
            ),
        )
        updated += 1
    return updated
