import os
import tempfile
import unittest
from pathlib import Path

_tmp_dir = tempfile.TemporaryDirectory()
os.environ["HOUSE_RADAR_DB"] = str(Path(_tmp_dir.name) / "test_phase2.db")

from app.database import db_session, init_db
from app.foreclosure.note_parser import parse_foreclosure_note
from app.foreclosure.official_adapters import (
    ENFORCEMENT_BRANCHES,
    TAIWAN_DISTRICT_COURTS,
    ingest_official_foreclosure_records,
)
from app.foreclosure.tfasc_adapter import parse_tfasc_record


class TestPhase2Foreclosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        init_db()

    def test_01_courts_and_branches_coverage(self) -> None:
        self.assertEqual(len(TAIWAN_DISTRICT_COURTS), 22)
        self.assertEqual(len(ENFORCEMENT_BRANCHES), 13)

    def test_02_note_parser_risk_extraction(self) -> None:
        note = "本件標的現由第三人承租占用中，拍定後不點交；頂樓有未辦保存登記增建，且共有人有優先承買權。"
        res = parse_foreclosure_note(note, rrange="2分之1")
        self.assertEqual(res["handover_status"], "不點交")
        self.assertTrue(res["is_fractional"])
        self.assertFalse(res["is_stopped"])
        for expected in ("不點交", "第三人租約/占用", "增建未保存登記", "持分", "優先購買權"):
            self.assertIn(expected, res["risk_flags"])

        stopped_res = parse_foreclosure_note("債權人聲請撤回執行，本件停拍。")
        self.assertTrue(stopped_res["is_stopped"])

    def test_03_tfasc_record_parser(self) -> None:
        raw = {
            "Id": 700001,
            "Hsimun": "臺北市",
            "Ctmd": "大安區",
            "MinPrice": 21000000,
            "Margin": 4200000,
            "ping": 30.5,
            "sPropType": "建物",
            "Registeno": "二拍大安區美寓",
            "BuzSaleAdd": "臺北市大安區和平東路二段10號3樓",
            "sSaleDate": "115/12/20",
            "sIsConfirm": "是",
            "Rrange": "1分之1",
            "PhotoTop": "700001_test.jpg",
            "sCrmNo": "115北金拍99號",
        }
        parsed = parse_tfasc_record(raw)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["city"], "台北市")
        self.assertEqual(parsed["auction_round"], 2)
        self.assertEqual(parsed["handover_status"], "點交")
        self.assertEqual(parsed["is_fractional"], 0)
        self.assertIn("700001_test.jpg", parsed["image_url"])

    def test_04_official_foreclosure_next_round_and_stopped(self) -> None:
        with db_session() as conn:
            # Round 1
            r1 = ingest_official_foreclosure_records(
                conn,
                [
                    {
                        "case_number": "115司執字第88888號",
                        "city": "台中市",
                        "district": "北屯區",
                        "address": "台中市北屯區崇德路二段100號8樓",
                        "total_price_wan": 1400,
                        "total_area_ping": 35.0,
                        "auction_round": 1,
                        "court_name": "臺灣臺中地方法院",
                        "note": "空屋，拍定後點交。",
                        "rrange": "1分之1",
                        "auction_date": "115/12/15",
                    }
                ],
                source_platform="judicial",
            )
            self.assertEqual(r1["created"], 1)

            # Round 2 drop
            r2 = ingest_official_foreclosure_records(
                conn,
                [
                    {
                        "case_number": "115司執字第88888號",
                        "city": "台中市",
                        "district": "北屯區",
                        "address": "台中市北屯區崇德路二段100號8樓",
                        "total_price_wan": 1120,
                        "total_area_ping": 35.0,
                        "auction_round": 2,
                        "court_name": "臺灣臺中地方法院",
                        "note": "空屋，拍定後點交。",
                        "rrange": "1分之1",
                        "auction_date": "116/01/10",
                    }
                ],
                source_platform="judicial",
            )
            self.assertEqual(r2["price_drops"], 1)

            # Stopped / withdrawn -> auto deactivate
            r3 = ingest_official_foreclosure_records(
                conn,
                [
                    {
                        "case_number": "115司執字第88888號",
                        "city": "台中市",
                        "district": "北屯區",
                        "note": "本件已撤回停拍",
                    }
                ],
                source_platform="judicial",
            )
            self.assertEqual(r3["stopped_deactivated"], 1)
            row = conn.execute("SELECT is_active FROM listings WHERE external_id = 'JUDICIAL-115司執字第88888號'").fetchone()
            self.assertEqual(row["is_active"], 0)


if __name__ == "__main__":
    unittest.main()
