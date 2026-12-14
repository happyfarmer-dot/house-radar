import asyncio
import json
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import sqlite3

from .models import ListingFilterParams, WebhookListingItem
from .seed_data import COMMUNITIES, COURTS, HOUSE_IMAGES
from .importers import upsert_listing_from_adapter


class SSEEventBus:
    """In-memory async pub/sub bus for real-time in-app push notifications via SSE."""

    def __init__(self) -> None:
        self._subscribers: List[asyncio.Queue] = []

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        if q in self._subscribers:
            self._subscribers.remove(q)

    def publish_sync(self, event_name: str, payload: Dict[str, Any]) -> None:
        data = json.dumps({"event": event_name, "data": payload}, ensure_ascii=False)
        for q in list(self._subscribers):
            try:
                q.put_nowait(data)
            except asyncio.QueueFull:
                pass


event_bus = SSEEventBus()


def build_listing_where_clause(params: ListingFilterParams) -> Tuple[str, List[Any]]:
    clauses = ["is_active = 1"]
    args: List[Any] = []

    if params.tab == "foreclosure":
        clauses.append("market_type = 'foreclosure'")
    else:
        if params.market_subtype in ("secondhand", "new_built"):
            clauses.append("market_type = ?")
            args.append(params.market_subtype)
        else:
            clauses.append("market_type IN ('secondhand', 'new_built')")

    if params.keyword:
        kw = f"%{params.keyword.strip()}%"
        clauses.append("(title LIKE ? OR community_name LIKE ? OR address LIKE ? OR district LIKE ? OR case_number LIKE ?)")
        args.extend([kw, kw, kw, kw, kw])

    if params.city and params.city != "不限":
        clauses.append("city = ?")
        args.append(params.city)

    if params.districts:
        valid_d = [d for d in params.districts if d and d != "不限"]
        if valid_d:
            placeholders = ",".join(["?"] * len(valid_d))
            clauses.append(f"district IN ({placeholders})")
            args.extend(valid_d)

    if params.mrt_line:
        clauses.append("mrt_line = ?")
        args.append(params.mrt_line)

    if params.mrt_station:
        clauses.append("mrt_station = ?")
        args.append(params.mrt_station)

    if params.near_mrt_only:
        clauses.append("mrt_distance_m <= 800")

    if params.property_types:
        placeholders = ",".join(["?"] * len(params.property_types))
        clauses.append(f"property_type IN ({placeholders})")
        args.extend(params.property_types)

    if params.min_price_wan is not None:
        clauses.append("total_price_wan >= ?")
        args.append(params.min_price_wan)
    if params.max_price_wan is not None:
        clauses.append("total_price_wan <= ?")
        args.append(params.max_price_wan)

    if params.min_unit_price_wan is not None:
        clauses.append("house_unit_price_wan >= ?")
        args.append(params.min_unit_price_wan)
    if params.max_unit_price_wan is not None:
        clauses.append("house_unit_price_wan <= ?")
        args.append(params.max_unit_price_wan)

    if params.rooms:
        room_parts = []
        for r in params.rooms:
            if r >= 5:
                room_parts.append("rooms >= 5")
            else:
                room_parts.append("rooms = ?")
                args.append(r)
        if room_parts:
            clauses.append("(" + " OR ".join(room_parts) + ")")

    if params.bathrooms:
        bath_parts = []
        for b in params.bathrooms:
            if b >= 4:
                bath_parts.append("bathrooms >= 4")
            else:
                bath_parts.append("bathrooms = ?")
                args.append(b)
        if bath_parts:
            clauses.append("(" + " OR ".join(bath_parts) + ")")

    if params.min_area_ping is not None:
        clauses.append("total_area_ping >= ?")
        args.append(params.min_area_ping)
    if params.max_area_ping is not None:
        clauses.append("total_area_ping <= ?")
        args.append(params.max_area_ping)

    if params.min_floor is not None:
        clauses.append("floor >= ?")
        args.append(params.min_floor)
    if params.max_floor is not None:
        clauses.append("floor <= ?")
        args.append(params.max_floor)

    if params.floor_presets:
        fp_parts = []
        for fp in params.floor_presets:
            if fp == "1F":
                fp_parts.append("floor = 1")
            elif fp == "2-6F":
                fp_parts.append("(floor BETWEEN 2 AND 6)")
            elif fp == "6-12F":
                fp_parts.append("(floor BETWEEN 6 AND 12)")
            elif fp == "12F+":
                fp_parts.append("floor >= 12")
            elif fp == "basement":
                fp_parts.append("floor < 0")
            elif fp == "whole":
                fp_parts.append("floor = 0")
        if fp_parts:
            clauses.append("(" + " OR ".join(fp_parts) + ")")

    if params.age_ranges:
        age_parts = []
        for ar in params.age_ranges:
            if ar == "0-5":
                age_parts.append("age_years <= 5")
            elif ar == "5-10":
                age_parts.append("(age_years > 5 AND age_years <= 10)")
            elif ar == "10-20":
                age_parts.append("(age_years > 10 AND age_years <= 20)")
            elif ar == "20-30":
                age_parts.append("(age_years > 20 AND age_years <= 30)")
            elif ar == "30-40":
                age_parts.append("(age_years > 30 AND age_years <= 40)")
            elif ar == "40+":
                age_parts.append("age_years > 40")
        if age_parts:
            clauses.append("(" + " OR ".join(age_parts) + ")")

    if params.listed_within_days:
        cutoff = (datetime.now() - timedelta(days=params.listed_within_days)).isoformat()
        clauses.append("listed_at >= ?")
        args.append(cutoff)

    if params.decorations:
        placeholders = ",".join(["?"] * len(params.decorations))
        clauses.append(f"decoration IN ({placeholders})")
        args.extend(params.decorations)

    if params.source_roles:
        placeholders = ",".join(["?"] * len(params.source_roles))
        clauses.append(f"source_role IN ({placeholders})")
        args.extend(params.source_roles)

    if params.has_parking is True:
        clauses.append("has_parking = 1")
    if params.has_balcony is True:
        clauses.append("has_balcony = 1")

    if params.parking_types:
        placeholders = ",".join(["?"] * len(params.parking_types))
        clauses.append(f"parking_type IN ({placeholders})")
        args.extend(params.parking_types)

    # Below-market investor filter
    if params.bargain_mode == "pct":
        if params.min_below_market_pct is not None and params.min_below_market_pct > 0:
            clauses.append("below_market_pct >= ?")
            args.append(params.min_below_market_pct)
    else:
        if params.min_below_market_wan is not None and params.min_below_market_wan > 0:
            clauses.append("below_market_wan >= ?")
            args.append(params.min_below_market_wan)
        if params.max_below_market_wan is not None and params.max_below_market_wan > 0:
            clauses.append("below_market_wan <= ?")
            args.append(params.max_below_market_wan)

    if params.min_investment_score is not None and params.min_investment_score > 0:
        clauses.append("investment_score >= ?")
        args.append(params.min_investment_score)

    if params.exclude_special_risks:
        clauses.append("risk_flags = '[]'")

    if params.price_drop_only:
        clauses.append("price_drop_count > 0")

    if params.confidence_levels:
        placeholders = ",".join(["?"] * len(params.confidence_levels))
        clauses.append(f"valuation_confidence IN ({placeholders})")
        args.extend(params.confidence_levels)

    # Foreclosure-specific filters
    if params.tab == "foreclosure":
        if params.auction_rounds:
            placeholders = ",".join(["?"] * len(params.auction_rounds))
            clauses.append(f"auction_round IN ({placeholders})")
            args.extend(params.auction_rounds)
        if params.handover_statuses:
            placeholders = ",".join(["?"] * len(params.handover_statuses))
            clauses.append(f"handover_status IN ({placeholders})")
            args.extend(params.handover_statuses)
        if params.exclude_fractional:
            clauses.append("is_fractional = 0")
        if params.court_name:
            clauses.append("court_name = ?")
            args.append(params.court_name)
        if params.auction_date_from:
            clauses.append("auction_date >= ?")
            args.append(params.auction_date_from)
        if params.auction_date_to:
            clauses.append("auction_date <= ?")
            args.append(params.auction_date_to)

    return " AND ".join(clauses), args


def scan_watch_rules(conn: sqlite3.Connection, target_listing_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    Evaluate all active watch rules against listings.
    - Anti-spam: never notify same (rule_id, listing_id) twice unless price dropped or auction round advanced.
    - Publishes new notifications immediately to SSE event_bus.
    """
    rules = conn.execute("SELECT * FROM watch_rules WHERE is_enabled = 1").fetchall()
    created_notifications: List[Dict[str, Any]] = []
    now_iso = datetime.now().isoformat()

    for rule in rules:
        rule_id = rule["id"]
        rule_name = rule["name"]
        try:
            fdict = json.loads(rule["filters_json"])
        except Exception:
            fdict = {}
        fdict["tab"] = rule["tab"]
        params = ListingFilterParams(**{k: v for k, v in fdict.items() if k in ListingFilterParams.model_fields})
        where_sql, args = build_listing_where_clause(params)
        if target_listing_id is not None:
            where_sql += " AND id = ?"
            args.append(target_listing_id)

        matched = conn.execute(f"SELECT * FROM listings WHERE {where_sql}", args).fetchall()
        for lst in matched:
            lid = lst["id"]
            cur_price = float(lst["total_price_wan"])
            cur_round = int(lst["auction_round"] or 0)

            prev = conn.execute(
                "SELECT * FROM rule_notified_listings WHERE rule_id = ? AND listing_id = ?",
                (rule_id, lid),
            ).fetchone()

            event_type = None
            prev_price = 0.0
            if prev is None:
                event_type = "new_bargain"
            else:
                last_price = float(prev["last_notified_price_wan"])
                last_round = int(prev["last_notified_round"] or 0)
                if lst["market_type"] == "foreclosure" and cur_round > last_round and cur_price < last_price:
                    event_type = "next_round"
                    prev_price = last_price
                elif cur_price < last_price - 0.5:
                    event_type = "price_drop"
                    prev_price = last_price

            if not event_type:
                continue

            if event_type == "price_drop":
                drop_amt = int(round(prev_price - cur_price))
                title = f"📉 降價再通知（-{drop_amt}萬）：{lst['city']}{lst['district']} {lst['community_name'] or lst['title'][:12]}"
                msg = f"最新售價 {int(cur_price)}萬（原 {int(prev_price)}萬），拆算純屋 {lst['house_unit_price_wan']}萬/坪，低於行情 {lst['below_market_wan']}萬/坪（-{lst['below_market_pct']}%）！"
            elif event_type == "next_round":
                drop_amt = int(round(prev_price - cur_price))
                round_map = {1: "一拍", 2: "二拍", 3: "三拍", 4: "應買"}
                r_txt = round_map.get(cur_round, f"第{cur_round}拍")
                title = f"⚖️ 法拍進入{r_txt}（降底價 -{drop_amt}萬）：{lst['city']}{lst['district']} {lst['community_name']}"
                msg = f"新底價 {int(cur_price)}萬（{lst['handover_status']}），低於實登 {lst['below_market_wan']}萬/坪（-{lst['below_market_pct']}%），預估價差 {lst['potential_spread_wan']}萬！"
            else:
                icon = "⚖️" if lst["market_type"] == "foreclosure" else "🔥"
                title = f"{icon} 破盤新房釋出：{lst['city']}{lst['district']} {lst['community_name'] or lst['title'][:12]}"
                msg = f"開價 {int(cur_price)}萬（{lst['house_unit_price_wan']}萬/坪），低於修正行情 {lst['below_market_wan']}萬/坪（-{lst['below_market_pct']}%），預估價差 {lst['potential_spread_wan']}萬，評分 {lst['investment_score']}！"

            cur = conn.execute(
                """
                INSERT INTO notifications (
                    rule_id, rule_name, listing_id, event_type, title, message,
                    price_wan, prev_price_wan, below_market_wan, below_market_pct,
                    potential_spread_wan, investment_score, is_read, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    rule_id, rule_name, lid, event_type, title, msg,
                    cur_price, prev_price, lst["below_market_wan"], lst["below_market_pct"],
                    lst["potential_spread_wan"], lst["investment_score"], now_iso,
                ),
            )
            notif_id = cur.lastrowid

            conn.execute(
                """
                INSERT INTO rule_notified_listings (rule_id, listing_id, last_notified_price_wan, last_notified_round, notified_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(rule_id, listing_id) DO UPDATE SET
                    last_notified_price_wan = excluded.last_notified_price_wan,
                    last_notified_round = excluded.last_notified_round,
                    notified_at = excluded.notified_at
                """,
                (rule_id, lid, cur_price, cur_round, now_iso),
            )
            conn.execute(
                "UPDATE watch_rules SET last_triggered_at = ?, trigger_count = trigger_count + 1 WHERE id = ?",
                (now_iso, rule_id),
            )

            notif_payload = {
                "id": notif_id,
                "rule_id": rule_id,
                "rule_name": rule_name,
                "listing_id": lid,
                "event_type": event_type,
                "title": title,
                "message": msg,
                "price_wan": cur_price,
                "prev_price_wan": prev_price,
                "below_market_wan": lst["below_market_wan"],
                "below_market_pct": lst["below_market_pct"],
                "potential_spread_wan": lst["potential_spread_wan"],
                "investment_score": lst["investment_score"],
                "sound_enabled": bool(rule["sound_enabled"]),
                "browser_notify": bool(rule["browser_notify"]),
                "is_read": False,
                "created_at": now_iso,
            }
            notif_payload["source_url"] = lst["source_url"] or ""
            created_notifications.append(notif_payload)
            event_bus.publish_sync("notification", notif_payload)
            try:
                from .notifier import dispatch_external_notifications
                dispatch_external_notifications(notif_payload)
            except Exception:
                pass

    return created_notifications


def simulate_market_event(
    conn: sqlite3.Connection,
    event_type: str = "new_bargain",
    city: Optional[str] = None,
    target_below_wan: Optional[float] = None,
    listing_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Simulate a live market event so the user can immediately verify
    the valuation engine + anti-spam watch rules + real-time SSE push notifications.
    """
    now = datetime.now()
    rng = random.Random()

    if event_type == "price_drop":
        if listing_id:
            row = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        else:
            q = "SELECT * FROM listings WHERE market_type IN ('secondhand', 'new_built') AND is_active = 1"
            args: List[Any] = []
            if city:
                q += " AND city = ?"
                args.append(city)
            q += " ORDER BY RANDOM() LIMIT 1"
            row = conn.execute(q, args).fetchone()
        if not row:
            raise ValueError("找不到可模擬降價的中古／新成屋物件")

        drop_wan = round(max(80.0, float(row["total_price_wan"]) * rng.uniform(0.08, 0.14)), 0)
        new_price = max(300.0, round(float(row["total_price_wan"]) - drop_wan, 0))
        item = WebhookListingItem(
            external_id=row["external_id"],
            market_type=row["market_type"],
            title=row["title"],
            city=row["city"],
            district=row["district"],
            community_name=row["community_name"],
            address=row["address"],
            mrt_line=row["mrt_line"],
            mrt_station=row["mrt_station"],
            mrt_distance_m=row["mrt_distance_m"],
            lat=row["lat"],
            lng=row["lng"],
            property_type=row["property_type"],
            total_price_wan=new_price,
            original_price_wan=row["original_price_wan"],
            total_area_ping=row["total_area_ping"],
            parking_area_ping=row["parking_area_ping"],
            parking_price_wan=row["parking_price_wan"],
            rooms=row["rooms"],
            living_rooms=row["living_rooms"],
            bathrooms=row["bathrooms"],
            floor=row["floor"],
            total_floors=row["total_floors"],
            floor_label=row["floor_label"],
            age_years=row["age_years"],
            decoration=row["decoration"],
            source_role=row["source_role"],
            has_parking=bool(row["has_parking"]),
            parking_type=row["parking_type"],
            has_balcony=bool(row["has_balcony"]),
            risk_flags=json.loads(row["risk_flags"] or "[]"),
            tags=json.loads(row["tags"] or "[]"),
            description=row["description"],
            image_url=row["image_url"],
            source_url=row["source_url"],
            source_name=row["source_name"],
        )
        lid, action, prev_p = upsert_listing_from_adapter(conn, item)
        notifs = scan_watch_rules(conn, target_listing_id=lid)
        return {"listing_id": lid, "action": action, "prev_price_wan": prev_p, "new_price_wan": new_price, "notifications_triggered": len(notifs), "notifications": notifs}

    if event_type == "next_round":
        if listing_id:
            row = conn.execute("SELECT * FROM listings WHERE id = ? AND market_type = 'foreclosure'", (listing_id,)).fetchone()
        else:
            q = "SELECT * FROM listings WHERE market_type = 'foreclosure' AND auction_round < 4 AND is_active = 1"
            args = []
            if city:
                q += " AND city = ?"
                args.append(city)
            q += " ORDER BY auction_round ASC, RANDOM() LIMIT 1"
            row = conn.execute(q, args).fetchone()
        if not row:
            raise ValueError("找不到可進入下一拍的法拍物件")

        next_r = min(4, int(row["auction_round"]) + 1)
        new_price = round(float(row["total_price_wan"]) * 0.8, 0)
        new_deposit = round(new_price * 0.2, 0)
        new_date = (now + timedelta(days=rng.randint(7, 21))).strftime("%Y-%m-%d")
        round_map = {1: "一拍", 2: "二拍", 3: "三拍", 4: "應買"}
        item = WebhookListingItem(
            external_id=row["external_id"],
            market_type="foreclosure",
            title=f"【最新進入{round_map[next_r]}】{row['city']}{row['district']} {row['community_name']} {row['handover_status']}降底價！",
            city=row["city"],
            district=row["district"],
            community_name=row["community_name"],
            address=row["address"],
            mrt_line=row["mrt_line"],
            mrt_station=row["mrt_station"],
            mrt_distance_m=row["mrt_distance_m"],
            lat=row["lat"],
            lng=row["lng"],
            property_type=row["property_type"],
            total_price_wan=new_price,
            original_price_wan=row["original_price_wan"],
            total_area_ping=row["total_area_ping"],
            parking_area_ping=row["parking_area_ping"],
            parking_price_wan=row["parking_price_wan"],
            rooms=row["rooms"],
            living_rooms=row["living_rooms"],
            bathrooms=row["bathrooms"],
            floor=row["floor"],
            total_floors=row["total_floors"],
            floor_label=row["floor_label"],
            age_years=row["age_years"],
            decoration="尚未裝潢",
            source_role="法院",
            has_parking=bool(row["has_parking"]),
            parking_type=row["parking_type"],
            has_balcony=True,
            risk_flags=json.loads(row["risk_flags"] or "[]"),
            tags=json.loads(row["tags"] or "[]"),
            description=row["description"],
            image_url=row["image_url"],
            source_url=row["source_url"],
            source_name=row["source_name"],
            auction_round=next_r,
            handover_status=row["handover_status"],
            is_fractional=bool(row["is_fractional"]),
            court_name=row["court_name"],
            case_number=row["case_number"],
            deposit_wan=new_deposit,
            auction_date=new_date,
        )
        lid, action, prev_p = upsert_listing_from_adapter(conn, item)
        notifs = scan_watch_rules(conn, target_listing_id=lid)
        return {"listing_id": lid, "action": action, "prev_price_wan": prev_p, "new_price_wan": new_price, "auction_round": next_r, "notifications_triggered": len(notifs), "notifications": notifs}

    # New bargain (secondhand/new_built or new_foreclosure)
    pool = [c for c in COMMUNITIES if (not city or c["city"] == city)] or COMMUNITIES
    comm = rng.choice(pool)
    below_target = float(target_below_wan) if target_below_wan else rng.uniform(10.0, 22.0)
    target_unit = max(12.0, round(comm["base_unit"] - below_target, 1))
    h_area = round(rng.uniform(28.0, 44.0), 1)
    has_p = comm["type"] in ("電梯大樓", "華廈")
    p_area = 9.0 if has_p else 0.0
    p_price = round(comm["base_unit"] * 3.0, 0) if has_p else 0.0
    total_price = round(target_unit * h_area + p_price, 0)
    floor = rng.randint(5, max(5, comm["total_floors"] - 2)) if comm["total_floors"] > 5 else 3

    is_fcl = event_type == "new_foreclosure"
    a_round = rng.choice([2, 3]) if is_fcl else 0
    round_map = {2: "二拍", 3: "三拍"}
    ts_code = int(now.timestamp())

    item = WebhookListingItem(
        external_id=f"SIM-{ts_code}-{rng.randint(100,999)}",
        market_type="foreclosure" if is_fcl else rng.choice(["secondhand", "new_built"]),
        title=(
            f"【即時法拍釋出】{comm['city']}{comm['district']} {comm['name']} {round_map[a_round]}點交破盤底價"
            if is_fcl
            else f"【剛上架急售】{comm['city']}{comm['district']} {comm['name']} 低於實登{int(below_target)}萬/坪！"
        ),
        city=comm["city"],
        district=comm["district"],
        community_name=comm["name"],
        address=f"{comm['addr']}{rng.randint(10, 250)}號",
        mrt_line=comm["mrt_line"],
        mrt_station=comm["mrt_station"],
        mrt_distance_m=comm["mrt_dist"],
        lat=comm["lat"],
        lng=comm["lng"],
        property_type=comm["type"],
        total_price_wan=total_price,
        original_price_wan=round(total_price * 1.15, 0),
        total_area_ping=round(h_area + p_area, 1),
        parking_area_ping=p_area,
        parking_price_wan=p_price,
        rooms=3,
        living_rooms=2,
        bathrooms=2,
        floor=floor,
        total_floors=comm["total_floors"],
        age_years=comm["age"],
        decoration="尚未裝潢" if is_fcl else "中檔裝潢",
        source_role="法院" if is_fcl else "屋主",
        has_parking=has_p,
        parking_type="平面式" if has_p else "無",
        has_balcony=True,
        risk_flags=[],
        tags=["即時釋出", "遠低行情", "點交" if is_fcl else "屋主急售"],
        description="由系統即時監控管線偵測之最新低於行情釋出物件，已完成嚴格投資客實登拆算與樓層／裝潢修正。",
        image_url=rng.choice(HOUSE_IMAGES),
        source_name="司法院法拍即時監控" if is_fcl else "即時市場監控管線",
        auction_round=a_round,
        handover_status="點交" if is_fcl else "",
        is_fractional=False,
        court_name=COURTS.get(comm["city"], "臺灣地方法院") if is_fcl else "",
        case_number=f"115年度司執字第{rng.randint(50000, 99999)}號" if is_fcl else "",
        deposit_wan=round(total_price * 0.2, 0) if is_fcl else 0.0,
        auction_date=(now + timedelta(days=rng.randint(8, 20))).strftime("%Y-%m-%d") if is_fcl else "",
    )
    lid, action, prev_p = upsert_listing_from_adapter(conn, item)
    notifs = scan_watch_rules(conn, target_listing_id=lid)
    return {"listing_id": lid, "action": action, "new_price_wan": total_price, "notifications_triggered": len(notifs), "notifications": notifs}
