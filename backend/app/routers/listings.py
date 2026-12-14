import json
from datetime import datetime
from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException

from ..ai_advisor import analyze_listing_with_gemini
from ..database import db_session
from ..models import FavoriteToggleRequest, ListingFilterParams
from ..monitor import build_listing_where_clause

router = APIRouter(prefix="/api", tags=["listings"])


def serialize_listing(row: Any, fav_ids: set) -> Dict[str, Any]:
    d = dict(row)
    d["risk_flags"] = json.loads(d.get("risk_flags") or "[]")
    d["tags"] = json.loads(d.get("tags") or "[]")
    d["valuation_details"] = json.loads(d.get("valuation_details_json") or "{}")
    d.pop("valuation_details_json", None)
    d["has_parking"] = bool(d.get("has_parking"))
    d["has_balcony"] = bool(d.get("has_balcony"))
    d["is_fractional"] = bool(d.get("is_fractional"))
    d["is_favorite"] = d["id"] in fav_ids
    # Compute countdown days for foreclosure
    if d.get("auction_date"):
        try:
            ad = datetime.strptime(d["auction_date"], "%Y-%m-%d").date()
            d["days_until_auction"] = (ad - datetime.now().date()).days
        except Exception:
            d["days_until_auction"] = None
    else:
        d["days_until_auction"] = None
    return d


@router.post("/listings/search")
def search_listings(params: ListingFilterParams):
    where_sql, args = build_listing_where_clause(params)

    sort_map = {
        "below_market_desc": "below_market_wan DESC, investment_score DESC",
        "below_pct_desc": "below_market_pct DESC, below_market_wan DESC",
        "spread_desc": "potential_spread_wan DESC",
        "score_desc": "investment_score DESC, below_market_wan DESC",
        "price_drop_desc": "price_drop_count DESC, price_changed_at DESC, below_market_wan DESC",
        "price_asc": "total_price_wan ASC",
        "price_desc": "total_price_wan DESC",
        "unit_price_asc": "house_unit_price_wan ASC",
        "newest": "listed_at DESC",
        "auction_date_asc": "CASE WHEN auction_date = '' THEN '9999-12-31' ELSE auction_date END ASC",
    }
    order_sql = sort_map.get(params.sort_by, sort_map["below_market_desc"])

    offset = max(0, (params.page - 1) * params.page_size)
    with db_session() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM listings WHERE {where_sql}", args).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM listings WHERE {where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?",
            [*args, params.page_size, offset],
        ).fetchall()
        fav_rows = conn.execute("SELECT listing_id FROM favorites").fetchall()
        fav_ids = {r["listing_id"] for r in fav_rows}

        agg = conn.execute(
            f"""
            SELECT
                COUNT(CASE WHEN below_market_wan >= 5 THEN 1 END) AS bargain_5w_count,
                COUNT(CASE WHEN below_market_wan >= 10 THEN 1 END) AS bargain_10w_count,
                MAX(below_market_wan) AS max_below_wan,
                MAX(potential_spread_wan) AS max_spread_wan
            FROM listings WHERE {where_sql}
            """,
            args,
        ).fetchone()

        total_pages = max(1, (total + params.page_size - 1) // params.page_size)
        return {
            "total": total,
            "page": params.page,
            "page_size": params.page_size,
            "total_pages": total_pages,
            "has_next": params.page < total_pages,
            "summary": {
                "bargain_5w_count": agg["bargain_5w_count"] or 0,
                "bargain_10w_count": agg["bargain_10w_count"] or 0,
                "max_below_wan": round(agg["max_below_wan"] or 0, 1),
                "max_spread_wan": round(agg["max_spread_wan"] or 0, 1),
            },
            "items": [serialize_listing(r, fav_ids) for r in rows],
        }


@router.get("/listings/{listing_id}")
def get_listing_detail(listing_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到該物件")
        fav_rows = conn.execute("SELECT listing_id, note, saved_price_wan FROM favorites WHERE listing_id = ?", (listing_id,)).fetchall()
        fav_ids = {r["listing_id"] for r in fav_rows}
        item = serialize_listing(row, fav_ids)
        if fav_rows:
            item["favorite_note"] = fav_rows[0]["note"]
            item["saved_price_wan"] = fav_rows[0]["saved_price_wan"]

        # Load comps from valuation details
        comp_ids = item.get("valuation_details", {}).get("comp_ids") or []
        comps: List[Dict[str, Any]] = []
        if comp_ids:
            placeholders = ",".join(["?"] * len(comp_ids))
            c_rows = conn.execute(
                f"SELECT * FROM lvr_records WHERE id IN ({placeholders}) ORDER BY transaction_date DESC",
                comp_ids,
            ).fetchall()
            comps = [dict(c) for c in c_rows]

        # Also fetch any excluded special trades in same community so user can see anti-false-positive protection in action
        excluded_special: List[Dict[str, Any]] = []
        if item.get("community_name"):
            sp_rows = conn.execute(
                """
                SELECT * FROM lvr_records
                WHERE city = ? AND district = ? AND community_name = ? AND is_special_trade = 1
                ORDER BY transaction_date DESC LIMIT 5
                """,
                (item["city"], item["district"], item["community_name"]),
            ).fetchall()
            excluded_special = [dict(s) for s in sp_rows]

        # Price history
        hist_rows = conn.execute(
            "SELECT * FROM price_history WHERE listing_id = ? ORDER BY recorded_at DESC",
            (listing_id,),
        ).fetchall()

        return {
            "listing": item,
            "comps": comps,
            "excluded_special_trades": excluded_special,
            "price_history": [dict(h) for h in hist_rows],
        }


@router.post("/listings/{listing_id}/ai-analyze")
def ai_analyze_listing(listing_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到該物件")
        item = serialize_listing(row, set())
        return analyze_listing_with_gemini(item)


@router.get("/favorites")
def list_favorites():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT l.*, f.note AS favorite_note, f.saved_price_wan, f.created_at AS favorited_at
            FROM favorites f
            JOIN listings l ON l.id = f.listing_id
            ORDER BY f.created_at DESC
            """
        ).fetchall()
        fav_ids = {r["id"] for r in rows}
        items = []
        for r in rows:
            item = serialize_listing(r, fav_ids)
            item["favorite_note"] = r["favorite_note"]
            item["saved_price_wan"] = r["saved_price_wan"]
            item["favorited_at"] = r["favorited_at"]
            item["price_diff_since_saved"] = round(float(r["total_price_wan"]) - float(r["saved_price_wan"]), 1)
            items.append(item)
        return {"items": items, "total": len(items)}


@router.post("/favorites/{listing_id}")
def add_favorite(listing_id: int, body: FavoriteToggleRequest = FavoriteToggleRequest()):
    with db_session() as conn:
        row = conn.execute("SELECT total_price_wan FROM listings WHERE id = ?", (listing_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到該物件")
        conn.execute(
            """
            INSERT INTO favorites (listing_id, note, saved_price_wan, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(listing_id) DO UPDATE SET note = excluded.note
            """,
            (listing_id, body.note or "", row["total_price_wan"], datetime.now().isoformat()),
        )
        return {"ok": True, "listing_id": listing_id}


@router.delete("/favorites/{listing_id}")
def remove_favorite(listing_id: int):
    with db_session() as conn:
        conn.execute("DELETE FROM favorites WHERE listing_id = ?", (listing_id,))
        return {"ok": True, "listing_id": listing_id}


@router.get("/stats")
def get_system_stats():
    with db_session() as conn:
        market_count = conn.execute("SELECT COUNT(*) FROM listings WHERE market_type != 'foreclosure' AND is_active = 1").fetchone()[0]
        fcl_count = conn.execute("SELECT COUNT(*) FROM listings WHERE market_type = 'foreclosure' AND is_active = 1").fetchone()[0]
        lvr_count = conn.execute("SELECT COUNT(*) FROM lvr_records").fetchone()[0]
        fav_count = conn.execute("SELECT COUNT(*) FROM favorites").fetchone()[0]
        rule_count = conn.execute("SELECT COUNT(*) FROM watch_rules WHERE is_enabled = 1").fetchone()[0]
        unread_count = conn.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0").fetchone()[0]
        return {
            "market_count": market_count,
            "foreclosure_count": fcl_count,
            "lvr_count": lvr_count,
            "favorites_count": fav_count,
            "active_rules_count": rule_count,
            "unread_notifications_count": unread_count,
        }


@router.get("/sync/health")
def get_sync_health():
    from ..repository import get_sync_health_summary
    with db_session() as conn:
        return {"platforms": get_sync_health_summary(conn)}
