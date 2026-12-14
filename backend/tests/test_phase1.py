import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

# Use isolated temp DB for unit tests
_tmp_dir = tempfile.TemporaryDirectory()
os.environ["HOUSE_RADAR_DB"] = str(Path(_tmp_dir.name) / "test_phase1.db")

from app.database import db_session, init_db
from app.geocoder import geocode_address, normalize_address, seed_geocode_cache_entry
from app.real_sync import CITY_FILES, ingest_lvr_zip_cumulative
from app.repository import (
    get_sync_health_summary,
    mark_stale_listings_inactive,
    record_sync_run,
    upsert_listing,
)


def _build_fixture_moi_zip(dest: Path) -> Path:
    """Create a local MOI LVR ZIP fixture covering multiple Taiwan counties (no network needed)."""
    header = (
        "鄉鎮市區,交易標的,土地位置建物門牌,建物型態,交易年月日,總價元,"
        "建物移轉總面積平方公尺,車位移轉總面積平方公尺,車位總價元,移轉層次,總樓層數,"
        "建築完成年月,建物現況格局-房,建物現況格局-廳,建物現況格局-衛,車位類別,備註,編號\n"
    )
    en_row = "The villages,transaction sign,address,type,date,price,area,p_area,p_price,floor,total_f,build_d,r,l,b,p_cat,note,serial\n"

    samples = {
        "a_lvr_land_a.csv": header + en_row + (
            "大安區,房地(土地+建物)+車位,臺北市大安區敦化南路二段63巷10號6樓,住宅大樓(11層含以上有電梯),1151101,35000000,132.23,30.0,3000000,6,15,1050501,3,2,2,坡道平面,,SER-TPE-001\n"
            "大安區,房地(土地+建物),臺北市大安區和平東路一段50號5樓,住宅大樓(11層含以上有電梯),1151102,28000000,99.17,0,0,5,14,1020301,3,2,2,,,SER-TPE-002\n"
        ),
        "b_lvr_land_a.csv": header + en_row + (
            "西屯區,房地(土地+建物)+車位,臺中市西屯區市政北二路88號12樓,住宅大樓(11層含以上有電梯),1151103,18500000,125.6,29.7,1800000,12,24,1080101,3,2,2,坡道平面,,SER-TXG-001\n"
        ),
        "u_lvr_land_a.csv": header + en_row + (
            "花蓮市,房地(土地+建物),花蓮縣花蓮市中山路120號3樓,華廈(10層含以下有電梯),1151104,7200000,99.17,0,0,3,7,0980601,3,2,2,,,SER-HUN-001\n"
        ),
    }
    with zipfile.ZipFile(str(dest), "w") as zf:
        for fname, content in samples.items():
            zf.writestr(fname, content.encode("utf-8-sig"))
    return dest


class TestPhase1Core(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        init_db()

    def test_01_all_22_cities_defined(self) -> None:
        self.assertEqual(len(CITY_FILES), 22)
        for city in ("台北市", "新北市", "台中市", "花蓮縣", "金門縣", "澎湖縣", "連江縣"):
            self.assertIn(city, CITY_FILES.values())

    def test_02_cumulative_lvr_ingestion_and_dedup(self) -> None:
        zip_path = _build_fixture_moi_zip(Path(_tmp_dir.name) / "fixture_lvr.zip")
        with db_session() as conn:
            res1 = ingest_lvr_zip_cumulative(conn, zip_path, season_code="115S4")
            self.assertEqual(res1["cities_covered"], 3)
            self.assertEqual(res1["newly_inserted"], 4)
            self.assertEqual(res1["deduplicated_skipped"], 0)

            # Re-ingest same ZIP -> must deduplicate 100% by lvr_serial
            res2 = ingest_lvr_zip_cumulative(conn, zip_path, season_code="115S4")
            self.assertEqual(res2["newly_inserted"], 0)
            self.assertEqual(res2["deduplicated_skipped"], 4)

    def test_03_geocode_cache_and_station_distance(self) -> None:
        self.assertEqual(normalize_address("臺北市大安區敦化南路二段６３巷１０號六樓之３"), "台北市大安區敦化南路二段63巷10號")
        with db_session() as conn:
            seed_geocode_cache_entry(
                conn,
                address="台北市大安區敦化南路二段63巷10號6樓",
                city="台北市",
                district="大安區",
                lat=25.0398,
                lng=121.5495,
                provider="fixture",
            )
            geo = geocode_address(conn, "臺北市大安區敦化南路二段６３巷１０號", "台北市", "大安區", allow_external=False)
            self.assertAlmostEqual(geo["lat"], 25.0398, places=4)
            self.assertEqual(geo["mrt_station"], "忠孝敦化站")
            self.assertLess(geo["mrt_distance_m"], 400)

    def test_04_upsert_price_drop_and_foreclosure_next_round(self) -> None:
        with db_session() as conn:
            # 1) Create market listing
            lid, action, _ = upsert_listing(
                conn,
                {
                    "external_id": "TEST-MKT-001",
                    "market_type": "secondhand",
                    "title": "大安敦南3房",
                    "city": "台北市",
                    "district": "大安區",
                    "address": "台北市大安區敦化南路二段63巷10號6樓",
                    "property_type": "電梯大樓",
                    "total_price_wan": 3200.0,
                    "total_area_ping": 38.0,
                    "rooms": 3,
                    "bathrooms": 2,
                    "floor": 6,
                    "total_floors": 15,
                    "source_name": "測試平台",
                },
                source_platform="test_platform",
            )
            self.assertEqual(action, "created")

            # 2) Drop price -> must detect price_drop & preserve price_history
            lid2, action2, prev_p = upsert_listing(
                conn,
                {
                    "external_id": "TEST-MKT-001",
                    "market_type": "secondhand",
                    "title": "大安敦南3房(降價)",
                    "city": "台北市",
                    "district": "大安區",
                    "address": "台北市大安區敦化南路二段63巷10號6樓",
                    "property_type": "電梯大樓",
                    "total_price_wan": 2980.0,
                    "total_area_ping": 38.0,
                    "rooms": 3,
                    "bathrooms": 2,
                    "floor": 6,
                    "total_floors": 15,
                    "source_name": "測試平台",
                },
                source_platform="test_platform",
            )
            self.assertEqual(lid, lid2)
            self.assertEqual(action2, "price_drop")
            self.assertEqual(prev_p, 3200.0)

            row = conn.execute("SELECT price_drop_count, last_price_change_wan, mrt_station FROM listings WHERE id = ?", (lid,)).fetchone()
            self.assertEqual(row["price_drop_count"], 1)
            self.assertEqual(row["last_price_change_wan"], -220.0)
            self.assertEqual(row["mrt_station"], "忠孝敦化站")

            hist = conn.execute("SELECT * FROM price_history WHERE listing_id = ?", (lid,)).fetchall()
            self.assertEqual(len(hist), 2)

            # 3) Foreclosure round 1 -> round 2 drop
            fid, faction1, _ = upsert_listing(
                conn,
                {
                    "external_id": "TEST-FCL-001",
                    "market_type": "foreclosure",
                    "title": "西屯法拍一拍",
                    "city": "台中市",
                    "district": "西屯區",
                    "property_type": "電梯大樓",
                    "total_price_wan": 1500.0,
                    "total_area_ping": 35.0,
                    "auction_round": 1,
                    "handover_status": "點交",
                    "source_name": "司法院",
                },
                source_platform="judicial",
            )
            self.assertEqual(faction1, "created")

            _, faction2, _ = upsert_listing(
                conn,
                {
                    "external_id": "TEST-FCL-001",
                    "market_type": "foreclosure",
                    "title": "西屯法拍二拍",
                    "city": "台中市",
                    "district": "西屯區",
                    "property_type": "電梯大樓",
                    "total_price_wan": 1200.0,
                    "total_area_ping": 35.0,
                    "auction_round": 2,
                    "handover_status": "點交",
                    "source_name": "司法院",
                },
                source_platform="judicial",
            )
            self.assertEqual(faction2, "next_round")

            # 4) Stale deactivation
            deactivated = mark_stale_listings_inactive(conn, "test_platform", "9999-12-31T00:00:00")
            self.assertEqual(deactivated, 1)

    def test_05_sync_health_anomaly_warning(self) -> None:
        with db_session() as conn:
            r1 = record_sync_run(conn, "sinyi", "full", "success", fetched_count=100, created_count=100)
            self.assertEqual(r1["status"], "success")
            # Drop by > 80% (100 -> 10) must automatically flag warning
            r2 = record_sync_run(conn, "sinyi", "full", "success", fetched_count=10, updated_count=10)
            self.assertEqual(r2["status"], "warning")
            self.assertIn("80%", r2["error_message"])
            summary = get_sync_health_summary(conn)
            self.assertTrue(any(s["source_platform"] == "sinyi" and s["status"] == "warning" for s in summary))


if __name__ == "__main__":
    unittest.main()
