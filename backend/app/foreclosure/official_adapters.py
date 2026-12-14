"""
Compliant official foreclosure & public auction adapters covering:
- 司法院法拍屋公告 (22 Taiwan District Courts)
- 法務部行政執行署拍賣公告 (13 Enforcement Branches)
- 國產署標售 / 公股銀行 AMC 銀拍屋

Note on CAPTCHA compliance:
Live query pages for Judicial Yuan & Administrative Enforcement Agency enforce CAPTCHA gates.
These adapters never bypass CAPTCHAs; they parse official open-data CSV/JSON feeds or
authorized exported payloads and persist them via UPSERT with full transcript risk parsing.
"""
from datetime import datetime
from typing import Any, Dict, List
import sqlite3

from ..importers import parse_roc_date
from ..repository import record_sync_run, upsert_listing
from .note_parser import parse_foreclosure_note

TAIWAN_DISTRICT_COURTS = [
    "臺灣臺北地方法院", "臺灣士林地方法院", "臺灣新北地方法院", "臺灣桃園地方法院",
    "臺灣新竹地方法院", "臺灣苗栗地方法院", "臺灣臺中地方法院", "臺灣南投地方法院",
    "臺灣彰化地方法院", "臺灣雲林地方法院", "臺灣嘉義地方法院", "臺灣臺南地方法院",
    "臺灣橋頭地方法院", "臺灣高雄地方法院", "臺灣屏東地方法院", "臺灣臺東地方法院",
    "臺灣花蓮地方法院", "臺灣宜蘭地方法院", "臺灣基隆地方法院", "臺灣澎湖地方法院",
    "福建金門地方法院", "福建連江地方法院",
]

ENFORCEMENT_BRANCHES = [
    "臺北分署", "士林分署", "新北分署", "桃園分署", "新竹分署",
    "臺中分署", "彰化分署", "嘉義分署", "臺南分署", "高雄分署",
    "屏東分署", "花蓮分署", "宜蘭分署",
]


def ingest_official_foreclosure_records(
    conn: sqlite3.Connection,
    records: List[Dict[str, Any]],
    source_platform: str,  # judicial | enforcement | amc_npa
) -> Dict[str, Any]:
    """
    Standardized ingestion for official foreclosure / enforcement / AMC auction records.
    Automatically runs `parse_foreclosure_note` on court transcripts and tracks next-round
    price drops & stopped auctions via persistent UPSERT.
    """
    started_at = datetime.now().isoformat()
    created = 0
    updated = 0
    price_drops = 0
    stopped = 0

    source_labels = {
        "judicial": "司法院法拍屋",
        "enforcement": "行政執行署拍賣",
        "amc_npa": "國產署/公股AMC銀拍",
    }
    source_name = source_labels.get(source_platform, source_platform)

    for rec in records:
        case_no = (rec.get("case_number") or rec.get("字號") or "").strip()
        city = (rec.get("city") or rec.get("縣市") or "").replace("臺", "台").strip()
        district = (rec.get("district") or rec.get("鄉鎮市區") or "").strip()
        if not case_no or not city or not district:
            continue

        note_text = (rec.get("note") or rec.get("使用情形") or rec.get("備註") or "").strip()
        rrange = (rec.get("rrange") or rec.get("權利範圍") or "").strip()
        handover_hint = (rec.get("handover_status") or rec.get("點交") or "").strip()
        parsed = parse_foreclosure_note(note_text, handover_hint=handover_hint, rrange=rrange)

        ext_id = f"{source_platform.upper()}-{case_no}"
        if parsed["is_stopped"]:
            cur = conn.execute(
                "UPDATE listings SET is_active = 0, updated_at = ? WHERE external_id = ? AND is_active = 1",
                (datetime.now().isoformat(), ext_id),
            )
            stopped += cur.rowcount
            continue

        total_price_wan = float(rec.get("total_price_wan") or 0)
        total_area_ping = float(rec.get("total_area_ping") or 0)
        if total_price_wan <= 0 or total_area_ping <= 0:
            continue

        a_round = int(rec.get("auction_round") or 1)
        deposit_wan = float(rec.get("deposit_wan") or round(total_price_wan * 0.2, 1))
        auction_date = parse_roc_date(str(rec.get("auction_date") or rec.get("拍賣日期") or ""))
        court = (rec.get("court_name") or rec.get("法院") or rec.get("分署") or source_name).strip()
        address = (rec.get("address") or rec.get("地址") or f"{city}{district}").strip()

        item = {
            "external_id": ext_id,
            "market_type": "foreclosure",
            "title": (rec.get("title") or f"{city}{district} {address}（{court} 第{a_round}拍）").strip(),
            "city": city,
            "district": district,
            "community_name": (rec.get("community_name") or "").strip(),
            "address": address,
            "property_type": rec.get("property_type") or "電梯大樓",
            "total_price_wan": total_price_wan,
            "original_price_wan": total_price_wan,
            "total_area_ping": total_area_ping,
            "rooms": int(rec.get("rooms") or 0),
            "bathrooms": int(rec.get("bathrooms") or 0),
            "floor": int(rec.get("floor") or 1),
            "total_floors": int(rec.get("total_floors") or 1),
            "floor_label": rec.get("floor_label") or "",
            "age_years": rec.get("age_years"),
            "decoration": "未提供",
            "source_role": court,
            "has_parking": 1 if rec.get("has_parking") else 0,
            "parking_type": rec.get("parking_type") or "無",
            "risk_flags": parsed["risk_flags"],
            "tags": [source_name, str(parsed["handover_status"])],
            "description": note_text or f"{court}公告法拍案件（案號：{case_no}）",
            "image_url": rec.get("image_url") or "",
            "source_url": rec.get("source_url") or "",
            "source_name": source_name,
            "auction_round": a_round,
            "handover_status": parsed["handover_status"],
            "is_fractional": 1 if parsed["is_fractional"] else 0,
            "court_name": court,
            "case_number": case_no,
            "deposit_wan": deposit_wan,
            "auction_date": auction_date,
        }

        _, action, _ = upsert_listing(conn, item, source_platform=source_platform)
        if action == "created":
            created += 1
        elif action in ("price_drop", "next_round"):
            price_drops += 1
        else:
            updated += 1

    record_sync_run(
        conn,
        source_platform=source_platform,
        sync_mode="incremental",
        status="success",
        fetched_count=len(records),
        created_count=created,
        updated_count=updated,
        price_drop_count=price_drops,
        deactivated_count=stopped,
        started_at=started_at,
    )
    return {
        "source_platform": source_platform,
        "fetched": len(records),
        "created": created,
        "updated": updated,
        "price_drops": price_drops,
        "stopped_deactivated": stopped,
    }
