#!/usr/bin/env python3
"""
Automated sync script for GitHub Actions daily cron:
1. Downloads latest official Taiwan MOI Real Price Registration Open Data ZIP
2. Syncs real active listings from 信義房屋 (sinyi.com.tw) + 住商不動產 (hbhousing.com.tw)
3. Evaluates every listing with the strict investor valuation engine
4. Exports frontend/src/data/staticSeed.json for GitHub Pages deployment
"""
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.database import db_session, init_db
from app.multi_platform_sync import sync_all_platforms
from app.real_sync import download_moi_zip, sync_real_moi_data
from app.routers.listings import serialize_listing
from app.tfasc_sync import sync_tfasc_foreclosures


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
            moi_res = sync_real_moi_data(conn, cache_zip, max_listings_per_city=10, replace_existing=True)
            print("   MOI Sync:", moi_res)

        print("2. Syncing real active for-sale listings (Sinyi + HBHousing)...")
        mp_res = sync_all_platforms(conn, replace_market_listings=True)
        print("   Multi-platform Sync:", mp_res)

        print("3. Syncing real foreclosure/gold-auction listings (TFASC)...")
        tf_res = sync_tfasc_foreclosures(conn, replace_foreclosures=True)
        print("   TFASC Foreclosure Sync:", tf_res)

        listings = [
            serialize_listing(r, set())
            for r in conn.execute("SELECT * FROM listings WHERE is_active = 1 ORDER BY below_market_wan DESC").fetchall()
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

        price_history = [dict(r) for r in conn.execute("SELECT * FROM price_history ORDER BY recorded_at DESC").fetchall()]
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
        print(f"3. Exported {dest} ({dest.stat().st_size // 1024} KB, {len(listings)} listings, {len(lvr_records)} LVR comps)")


if __name__ == "__main__":
    main()
