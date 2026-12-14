from typing import Any, Dict, List
from urllib.parse import quote
import httpx

from ..multi_platform_sync import parse_hb_group_html
from .base import BasePlatformAdapter


class HBHousingAdapter(BasePlatformAdapter):
    platform_id = "hbhousing"
    platform_name = "住商不動產"

    def fetch_city_page(self, client: httpx.Client, city_name: str, city_slug: str, page: int) -> List[Dict[str, Any]]:
        url = (
            f"https://www.hbhousing.com.tw/BuyHouse/{quote(city_name)}/"
            if page == 1
            else f"https://www.hbhousing.com.tw/BuyHouse/{quote(city_name)}/{page}/"
        )
        raw_html = self._get_with_retry(client, url)
        if not raw_html:
            return []
        items = parse_hb_group_html(raw_html, city_name, "https://www.hbhousing.com.tw", "住商不動產", "HB")
        for it in items:
            it["decoration"] = "未提供"
            it["lat"] = None
            it["lng"] = None
            it["mrt_distance_m"] = None
        return items
