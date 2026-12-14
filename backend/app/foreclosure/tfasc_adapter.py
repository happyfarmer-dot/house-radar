import re
import time
from datetime import datetime
from typing import Any, Dict, List
import sqlite3
import httpx

from ..config import CRAWLER_MIN_DELAY_SEC, CRAWLER_TIMEOUT_SEC
from ..importers import parse_roc_date
from ..repository import mark_stale_listings_inactive, record_sync_run, upsert_listing
from .note_parser import parse_foreclosure_note

TFASC_API_URL = "https://www.tfasc.com.tw/Product/BuzRealEstate/ReadDataThreeWinHouse"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Content-Type": "application/json",
}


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


def parse_tfasc_record(row: Dict[str, Any]) -> Dict[str, Any] | None:
    rid = row.get("Id") or row.get("BuzSaleMainId")
    city = _normalize_city(row.get("Hsimun") or "")
    district = (row.get("Ctmd") or "").strip()
    if not rid or not city or not district:
        return None

    min_price_ntd = float(row.get("MinPrice") or 0)
    total_price_wan = round(min_price_ntd / 10000.0, 1)
    total_area_ping = float(row.get("ping") or 0)
    if total_price_wan < 80 or total_area_ping < 5:
        return None

    s_prop = (row.get("sPropType") or row.get("sHouseType") or "").strip()
    if s_prop == "土地":
        return None

    title_raw = (row.get("Registeno") or row.get("BuzSaleAdd") or f"{city}{district}金拍屋").strip()
    address = (row.get("BuzSaleAdd") or row.get("MapAdd") or f"{city}{district}").strip()
    prop_type = _detect_prop_type(title_raw, address, s_prop)
    deposit_wan = round(float(row.get("Margin") or (min_price_ntd * 0.2)) / 10000.0, 1)
    auction_date = parse_roc_date(row.get("sSaleDate") or "")

    s_confirm = (row.get("sIsConfirm") or "").strip()
    handover_hint = "點交" if s_confirm == "是" else ("不點交" if s_confirm == "否" else "")
    rrange = (row.get("Rrange") or "").strip()
    is_stop_flag = bool(row.get("IsStopBulletin"))
    raw_note = f"{title_raw} {row.get('Remark') or ''} {'停拍' if is_stop_flag else ''}"
    parsed_note = parse_foreclosure_note(raw_note, handover_hint=handover_hint, rrange=rrange)

    if parsed_note["is_stopped"]:
        return None

    a_round = 1
    if "二拍" in title_raw or "第2拍" in title_raw:
        a_round = 2
    elif "三拍" in title_raw or "第3拍" in title_raw:
        a_round = 3
    elif "應買" in title_raw or "特拍" in title_raw:
        a_round = 4

    photo_top = (row.get("PhotoTop") or "").strip()
    image_url = f"https://tfasc.blob.core.windows.net/buztrdsalephoto/{photo_top}" if photo_top else ""
    source_url = f"https://www.tfasc.com.tw/Product/BuzRealEstate/Detail?id={rid}"
    case_no = (row.get("sCrmNo") or f"TFASC-{rid}").strip()

    m_floor = re.search(r"(\d+)樓", address)
    floor = int(m_floor.group(1)) if m_floor else (0 if prop_type in ("透天厝", "別墅") else 1)
    total_floors = max(floor, 1)
    floor_label = f"整棟" if floor == 0 else f"{floor}F"

    tags = ["台灣金服", str(parsed_note["handover_status"])]
    if row.get("CrmId"):
        tags.append(str(row.get("CrmId")))

    return {
        "external_id": f"TFASC-{rid}",
        "market_type": "foreclosure",
        "title": title_raw,
        "city": city,
        "district": district,
        "community_name": "",
        "address": address,
        "property_type": prop_type,
        "total_price_wan": total_price_wan,
        "original_price_wan": total_price_wan,
        "total_area_ping": total_area_ping,
        "parking_area_ping": 0.0,
        "parking_price_wan": 0.0,
        "rooms": 0,
        "living_rooms": 0,
        "bathrooms": 0,
        "floor": floor,
        "total_floors": total_floors,
        "floor_label": floor_label,
        "age_years": None,
        "decoration": "未提供",
        "source_role": "台灣金服",
        "has_parking": 1 if "車位" in title_raw else 0,
        "parking_type": "平面式" if "車位" in title_raw else "無",
        "has_balcony": 1,
        "risk_flags": parsed_note["risk_flags"],
        "tags": tags,
        "description": f"台灣金服拍賣公告（案號：{case_no}），持分：{rrange or '未標明'}，點交：{parsed_note['handover_status']}，保證金 {deposit_wan} 萬，開標日 {auction_date}。",
        "image_url": image_url,
        "source_url": source_url,
        "source_name": "台灣金服(金拍屋)",
        "auction_round": a_round,
        "handover_status": parsed_note["handover_status"],
        "is_fractional": 1 if parsed_note["is_fractional"] else 0,
        "court_name": "台灣金融資產服務公司",
        "case_number": case_no,
        "deposit_wan": deposit_wan,
        "auction_date": auction_date,
    }


def _post_with_retry(client: httpx.Client, payload: Dict[str, Any], max_retries: int = 3) -> Dict[str, Any]:
    for attempt in range(max_retries):
        try:
            r = client.post(TFASC_API_URL, json=payload)
            if r.status_code == 200:
                return r.json()
        except Exception:
            if attempt == max_retries - 1:
                raise
        time.sleep((2 ** attempt) * 0.8)
    return {}


def sync_tfasc_full(conn: sqlite3.Connection, max_pages: int = 10, page_size: int = 50) -> Dict[str, Any]:
    """
    Full paginated TFASC sync using persistent UPSERT (never deletes price_history).
    Automatically deactivates stopped/withdrawn listings no longer present in the live feed.
    """
    started_at = datetime.now().isoformat()
    seen_ids = set()
    created = 0
    updated = 0
    price_drops = 0
    fetched = 0
    error_msg = ""

    try:
        with httpx.Client(headers=HEADERS, timeout=CRAWLER_TIMEOUT_SEC, follow_redirects=True) as client:
            for req_type in ("ImpartialThird", "1"):
                for page in range(1, max_pages + 1):
                    body = _post_with_retry(client, {"type": req_type, "page": page, "pageSize": page_size})
                    rows = body.get("Data") or []
                    if not rows:
                        break
                    new_on_page = 0
                    for row in rows:
                        rid = row.get("Id") or row.get("BuzSaleMainId")
                        if not rid or rid in seen_ids:
                            continue
                        seen_ids.add(rid)
                        new_on_page += 1
                        item = parse_tfasc_record(row)
                        if not item:
                            continue
                        fetched += 1
                        _, action, _ = upsert_listing(conn, item, source_platform="tfasc")
                        if action == "created":
                            created += 1
                        elif action in ("price_drop", "next_round"):
                            price_drops += 1
                        else:
                            updated += 1
                    if len(rows) < page_size or new_on_page == 0:
                        break
                    time.sleep(CRAWLER_MIN_DELAY_SEC)

        deactivated = mark_stale_listings_inactive(conn, "tfasc", started_at)
        health = record_sync_run(
            conn,
            source_platform="tfasc",
            sync_mode="full",
            status="success",
            fetched_count=fetched,
            created_count=created,
            updated_count=updated,
            price_drop_count=price_drops,
            deactivated_count=deactivated,
            started_at=started_at,
        )
        return {
            "source_platform": "tfasc",
            "status": health["status"],
            "fetched": fetched,
            "created": created,
            "updated": updated,
            "price_drops": price_drops,
            "deactivated": deactivated,
        }
    except Exception as exc:
        error_msg = str(exc)
        record_sync_run(
            conn,
            source_platform="tfasc",
            sync_mode="full",
            status="failed",
            fetched_count=fetched,
            error_message=error_msg,
            started_at=started_at,
        )
        return {"source_platform": "tfasc", "status": "failed", "error": error_msg}
