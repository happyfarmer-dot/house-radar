from typing import Any, Dict, List
import httpx

from ..sinyi_sync import parse_sinyi_html
from .base import BasePlatformAdapter


class SinyiAdapter(BasePlatformAdapter):
    platform_id = "sinyi"
    platform_name = "信義房屋"

    def fetch_city_page(self, client: httpx.Client, city_name: str, city_slug: str, page: int) -> List[Dict[str, Any]]:
        url = (
            f"https://www.sinyi.com.tw/buy/list/{city_slug}/default-desc/index"
            if page == 1
            else f"https://www.sinyi.com.tw/buy/list/{city_slug}/default-desc/{page}"
        )
        raw_html = self._get_with_retry(client, url)
        if not raw_html:
            return []
        items = parse_sinyi_html(raw_html, city_name)
        for it in items:
            it["decoration"] = "未提供"
            it["lat"] = None
            it["lng"] = None
            it["mrt_distance_m"] = None
        return items
