#!/usr/bin/env python3
"""
Automated persistent sync script for GitHub Actions daily cron:
1. Cumulatively ingests all 22 Taiwan counties/cities from official MOI LVR Open Data
2. Runs unified 22-city Platform Adapters (Sinyi + HBHousing) via persistent UPSERT
3. Runs full-pagination TFASC foreclosure adapter via persistent UPSERT
4. Rebuilds cross-platform deduplication groups (`property_groups`)
5. Exports frontend/src/data/staticSeed.json for GitHub Pages static fallback
"""
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.adapters.base import TAIWAN_22_CITIES
from app.adapters.hbhousing_adapter import HBHousingAdapter
from app.adapters.sinyi_adapter import SinyiAdapter
from app.database import db_session, init_db
from app.dedup import rebuild_property_groups
from app.foreclosure.tfasc_adapter import sync_tfasc_full
from app.real_sync import download_moi_zip, ingest_lvr_zip_cumulative
from app.routers.listings import serialize_listing


def main() -> None:
    init_db()
    cache_zip = BACKEND_DIR / "data_cache" / "lvr_landcsv.zip"
    print("1. Downloading official Taiwan MOI Real Price Registration ZIP...")
    try:
        download_moi_zip(cache_zip)
    except Exception as exc:
        print(f"Warning: MOI download failed ({exc}), checking local cache...")

    with db_session() as conn:
        if cache_zip.exists():
            moi_res = ingest_lvr_zip_cumulative(conn, cache_zip, season_code="latest")
            print("   22-County MOI LVR Sync:", moi_res)

        print("2. Syncing 22-city Sinyi & HBHousing via persistent UPSERT...")
        sinyi_res = SinyiAdapter().sync_all(conn, cities=TAIWAN_22_CITIES, max_pages=1, sync_mode="full")
        print("   Sinyi:", sinyi_res)
        hb_res = HBHousingAdapter().sync_all(conn, cities=TAIWAN_22_CITIES, max_pages=1, sync_mode="full")
        print("   HBHousing:", hb_res)

        print("3. Syncing full-pagination TFASC foreclosures via persistent UPSERT...")
        tf_res = sync_tfasc_full(conn, max_pages=5, page_size=50)
        print("   TFASC:", tf_res)

        print("4. Rebuilding cross-platform deduplication groups...")
        dedup_res = rebuild_property_groups(conn)
        print("   Dedup:", dedup_res)

        # Export top 260 active listings + referenced LVR comps for GitHub Pages static fallback
        listings = [
            serialize_listing(r, set())
            for r in conn.execute(
                "SELECT * FROM listings WHERE is_active = 1 ORDER BY below_market_wan DESC LIMIT 260"
            ).fetchall()
        ]
        comp_ids = set()
        for item in listings:
            for cid in (item.get("valuation_details", {}).get("comp_ids") or []):
                comp_ids.add(cid)

        if comp_ids:
            ph = ",".join(["?"] * len(comp_ids))
            lvr_records = [
                dict(r)
                for r in conn.execute(
                    f"SELECT * FROM lvr_records WHERE id IN ({ph}) ORDER BY transaction_date DESC",
                    list(comp_ids),
                ).fetchall()
            ]
        else:
            lvr_records = []

        price_history = [dict(r) for r in conn.execute("SELECT * FROM price_history ORDER BY recorded_at DESC LIMIT 500").fetchall()]
        watch_rules = []
        for r in conn.execute("SELECT * FROM watch_rules ORDER BY id ASC").fetchall():
            d = dict(r)
            d["filters"] = json.loads(d.pop("filters_json") or "{}")
            d["is_enabled"] = bool(d["is_enabled"])
            d["sound_enabled"] = bool(d["sound_enabled"])
            d["browser_notify"] = bool(d["browser_notify"])
            watch_rules.append(d)

        out = {
            "listings": listings,
            "lvr_records": lvr_records,
            "price_history": price_history,
            "watch_rules": watch_rules,
            "notifications": [],
        }

        dest = BACKEND_DIR.parent / "frontend" / "src" / "data" / "staticSeed.json"
        dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(f"5. Exported {dest} ({dest.stat().st_size // 1024} KB, {len(listings)} listings, {len(lvr_records)} LVR comps)")


if __name__ == "__main__":
    main()
