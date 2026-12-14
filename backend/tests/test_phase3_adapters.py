import os
import tempfile
import unittest
from pathlib import Path

_tmp_dir = tempfile.TemporaryDirectory()
os.environ["HOUSE_RADAR_DB"] = str(Path(_tmp_dir.name) / "test_phase3.db")

from app.adapters.base import TAIWAN_22_CITIES
from app.database import db_session, init_db
from app.dedup import compute_property_fingerprint, rebuild_property_groups
from app.repository import upsert_listing


class TestPhase3AdaptersAndDedup(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        init_db()

    def test_01_all_22_cities_supported(self) -> None:
        self.assertEqual(len(TAIWAN_22_CITIES), 22)

    def test_02_cross_platform_fingerprint_and_lowest_price_grouping(self) -> None:
        item_sinyi = {
            "external_id": "SINYI-A100",
            "market_type": "secondhand",
            "title": "北屯昂峰惟美3房平車（信義）",
            "city": "台中市",
            "district": "北屯區",
            "community_name": "昂峰惟美",
            "address": "台中市北屯區崇德六路188號8樓",
            "property_type": "電梯大樓",
            "total_price_wan": 1580.0,
            "total_area_ping": 36.2,
            "floor": 8,
            "total_floors": 15,
            "rooms": 3,
            "bathrooms": 2,
            "source_name": "信義房屋",
        }
        # Same property listed on HBHousing with +-0.3 ping variance and lower price!
        item_hb = {
            "external_id": "HB-B200",
            "market_type": "secondhand",
            "title": "昂峰惟美3房平車降價（住商）",
            "city": "臺中市",
            "district": "北屯區",
            "community_name": "昂峰惟美",
            "address": "臺中市北屯區崇德六路188號8樓",
            "property_type": "電梯大樓",
            "total_price_wan": 1490.0,
            "total_area_ping": 35.9,
            "floor": 8,
            "total_floors": 15,
            "rooms": 3,
            "bathrooms": 2,
            "source_name": "住商不動產",
        }

        fp1 = compute_property_fingerprint(item_sinyi)
        fp2 = compute_property_fingerprint(item_hb)
        self.assertEqual(fp1, fp2)

        with db_session() as conn:
            lid1, _, _ = upsert_listing(conn, item_sinyi, source_platform="sinyi")
            lid2, _, _ = upsert_listing(conn, item_hb, source_platform="hbhousing")
            res = rebuild_property_groups(conn)
            self.assertGreaterEqual(res["total_groups"], 1)
            self.assertGreaterEqual(res["multi_platform_groups"], 1)

            grp = conn.execute("SELECT * FROM property_groups WHERE fingerprint = ?", (fp1,)).fetchone()
            self.assertEqual(grp["lowest_price_wan"], 1490.0)
            self.assertEqual(grp["lowest_listing_id"], lid2)
            self.assertEqual(grp["platform_count"], 2)


if __name__ == "__main__":
    unittest.main()
