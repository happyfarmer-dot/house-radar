import re
from pathlib import Path
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from ..database import db_session
from ..importers import import_moi_lvr_csv, upsert_listing_from_adapter
from ..models import SimulateEventRequest, WebhookIngestRequest, WebhookListingItem
from ..monitor import scan_watch_rules, simulate_market_event
from ..real_sync import download_moi_zip, sync_real_moi_data

router = APIRouter(prefix="/api", tags=["pipeline"])


@router.post("/sync/moi")
def sync_official_moi_data():
    """Download and sync latest official Taiwan MOI Real Price Registration Open Data."""
    cache_zip = Path(__file__).resolve().parent.parent.parent / "data_cache" / "lvr_landcsv.zip"
    try:
        download_moi_zip(cache_zip)
        with db_session() as conn:
            res = sync_real_moi_data(conn, cache_zip, max_listings_per_city=35, replace_existing=True)
            notifs = scan_watch_rules(conn)
            res["notifications_triggered"] = len(notifs)
            return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"同步內政部實價登錄失敗：{e}")


@router.post("/import/lvr-csv")
async def upload_lvr_csv(
    file: UploadFile = File(...),
    default_city: str = Form("台中市"),
):
    content = await file.read()
    try:
        with db_session() as conn:
            result = import_moi_lvr_csv(conn, content, default_city=default_city)
            notifs = scan_watch_rules(conn)
            result["notifications_triggered"] = len(notifs)
            return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/import/sample-lvr-csv")
def download_sample_lvr_csv():
    sample = (
        "縣市,鄉鎮市區,社區名稱,土地位置建物門牌,建物型態,交易年月日,總價元,建物移轉總面積平方公尺,車位移轉總面積平方公尺,車位總價元,移轉層次,總樓層數,屋齡,建物現況格局-房,建物現況格局-衛,備註\n"
        "台中市,北屯區,昂峰惟美,台中市北屯區崇德六路188號,電梯大樓,1150920,18500000,120.5,29.7,1750000,10,15,3.5,3,2,\n"
        "台中市,西屯區,達麗創世紀,台中市西屯區中平路220號,電梯大樓,1151015,17200000,104.2,29.1,1800000,11,15,2.0,2,1,\n"
        "台中市,北屯區,昂峰惟美,台中市北屯區崇德六路188號,電梯大樓,1151001,12500000,118.0,29.7,1700000,8,15,3.5,3,2,親友、員工、共有人或其他特殊關係間之交易\n"
    )
    return PlainTextResponse(
        content=sample,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=sample_moi_lvr.csv"},
    )


@router.post("/import/webhook")
def ingest_webhook_listings(payload: WebhookIngestRequest):
    results = []
    total_notifs = 0
    with db_session() as conn:
        for item in payload.listings:
            lid, action, prev_price = upsert_listing_from_adapter(conn, item)
            notifs = scan_watch_rules(conn, target_listing_id=lid)
            total_notifs += len(notifs)
            results.append({
                "listing_id": lid,
                "action": action,
                "prev_price_wan": prev_price,
                "notifications_triggered": len(notifs),
            })
    return {
        "processed": len(results),
        "notifications_triggered": total_notifs,
        "results": results,
    }


@router.post("/simulate")
def trigger_simulation(payload: SimulateEventRequest):
    try:
        with db_session() as conn:
            return simulate_market_event(
                conn,
                event_type=payload.event_type,
                city=payload.city,
                target_below_wan=payload.target_below_wan,
                listing_id=payload.listing_id,
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
