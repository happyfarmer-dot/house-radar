import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
import sqlite3
import httpx

from ..config import CRAWLER_MIN_DELAY_SEC, CRAWLER_TIMEOUT_SEC
from ..repository import mark_stale_listings_inactive, record_sync_run, upsert_listing

# All 22 Taiwan counties & cities with Sinyi URL slugs
TAIWAN_22_CITIES = [
    ("台北市", "Taipei-city"),
    ("新北市", "NewTaipei-city"),
    ("基隆市", "Keelung-city"),
    ("桃園市", "Taoyuan-city"),
    ("新竹市", "Hsinchu-city"),
    ("新竹縣", "Hsinchu-county"),
    ("苗栗縣", "Miaoli-county"),
    ("台中市", "Taichung-city"),
    ("彰化縣", "Changhua-county"),
    ("南投縣", "Nantou-county"),
    ("雲林縣", "Yunlin-county"),
    ("嘉義市", "Chiayi-city"),
    ("嘉義縣", "Chiayi-county"),
    ("台南市", "Tainan-city"),
    ("高雄市", "Kaohsiung-city"),
    ("屏東縣", "Pingtung-county"),
    ("宜蘭縣", "Yilan-county"),
    ("花蓮縣", "Hualien-county"),
    ("台東縣", "Taitung-county"),
    ("澎湖縣", "Penghu-county"),
    ("金門縣", "Kinmen-county"),
    ("連江縣", "Lienchiang-county"),
]

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}


class BasePlatformAdapter(ABC):
    """Unified base class for all Taiwan real estate platform adapters."""

    platform_id: str = "unknown"
    platform_name: str = "未知平台"

    def _get_with_retry(self, client: httpx.Client, url: str, max_retries: int = 3) -> Optional[str]:
        for attempt in range(max_retries):
            try:
                resp = client.get(url)
                if resp.status_code == 200:
                    return resp.text
                if resp.status_code in (403, 404, 429):
                    return None
            except Exception:
                if attempt == max_retries - 1:
                    return None
            time.sleep((2 ** attempt) * 0.7)
        return None

    @abstractmethod
    def fetch_city_page(self, client: httpx.Client, city_name: str, city_slug: str, page: int) -> List[Dict[str, Any]]:
        """Fetch and parse a single page of listings for one city."""
        raise NotImplementedError

    def sync_all(
        self,
        conn: sqlite3.Connection,
        cities: Optional[List[tuple]] = None,
        max_pages: int = 2,
        sync_mode: str = "full",
    ) -> Dict[str, Any]:
        target_cities = cities or TAIWAN_22_CITIES
        started_at = datetime.now().isoformat()
        seen_ids = set()
        fetched = 0
        created = 0
        updated = 0
        price_drops = 0

        try:
            with httpx.Client(headers=DEFAULT_HEADERS, timeout=CRAWLER_TIMEOUT_SEC, follow_redirects=True) as client:
                for city_name, city_slug in target_cities:
                    for page in range(1, max_pages + 1):
                        items = self.fetch_city_page(client, city_name, city_slug, page)
                        if not items:
                            break
                        new_on_page = 0
                        for item in items:
                            ext_id = item.get("external_id")
                            if not ext_id or ext_id in seen_ids:
                                continue
                            seen_ids.add(ext_id)
                            new_on_page += 1
                            fetched += 1
                            _, action, _ = upsert_listing(conn, item, source_platform=self.platform_id)
                            if action == "created":
                                created += 1
                            elif action in ("price_drop", "next_round"):
                                price_drops += 1
                            else:
                                updated += 1
                        if new_on_page == 0:
                            break
                        time.sleep(CRAWLER_MIN_DELAY_SEC)

            deactivated = mark_stale_listings_inactive(conn, self.platform_id, started_at) if sync_mode == "full" else 0
            health = record_sync_run(
                conn,
                source_platform=self.platform_id,
                sync_mode=sync_mode,
                status="success",
                fetched_count=fetched,
                created_count=created,
                updated_count=updated,
                price_drop_count=price_drops,
                deactivated_count=deactivated,
                started_at=started_at,
            )
            return {
                "platform": self.platform_id,
                "status": health["status"],
                "fetched": fetched,
                "created": created,
                "updated": updated,
                "price_drops": price_drops,
                "deactivated": deactivated,
            }
        except Exception as exc:
            record_sync_run(
                conn,
                source_platform=self.platform_id,
                sync_mode=sync_mode,
                status="failed",
                fetched_count=fetched,
                error_message=str(exc),
                started_at=started_at,
            )
            return {"platform": self.platform_id, "status": "failed", "error": str(exc)}
