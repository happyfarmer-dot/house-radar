import os
import unittest
import httpx

from app.notifier import dispatch_external_notifications, format_alert_text


class _DummyTransport(httpx.BaseTransport):
    def __init__(self) -> None:
        self.calls = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((request.method, str(request.url)))
        return httpx.Response(200, json={"ok": True})


class TestPhase4Notifier(unittest.TestCase):
    def test_01_format_alert_text(self) -> None:
        text = format_alert_text(
            {
                "title": "🔥 破盤新房釋出",
                "rule_name": "台中破盤雷達",
                "message": "低於行情 15 萬/坪",
                "price_wan": 1280,
                "below_market_wan": 15.2,
                "below_market_pct": 24.5,
                "investment_score": 92,
                "source_url": "https://www.sinyi.com.tw/buy/house/9384LQ",
            }
        )
        self.assertIn("破盤新房釋出", text)
        self.assertIn("1280 萬", text)
        self.assertIn("https://www.sinyi.com.tw/buy/house/9384LQ", text)

    def test_02_dispatch_all_channels_with_mock_transport(self) -> None:
        old_env = {
            k: os.environ.get(k)
            for k in ("LINE_CHANNEL_ACCESS_TOKEN", "LINE_USER_ID", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "OUTBOUND_WEBHOOK_URL")
        }
        try:
            os.environ["LINE_CHANNEL_ACCESS_TOKEN"] = "test-line-token"
            os.environ["LINE_USER_ID"] = "U12345"
            os.environ["TELEGRAM_BOT_TOKEN"] = "123:test-tg"
            os.environ["TELEGRAM_CHAT_ID"] = "99999"
            os.environ["OUTBOUND_WEBHOOK_URL"] = "https://hooks.example.com/radar"

            transport = _DummyTransport()
            with httpx.Client(transport=transport) as client:
                results = dispatch_external_notifications(
                    {"title": "Test", "price_wan": 1000, "below_market_wan": 10, "below_market_pct": 20, "investment_score": 88},
                    client=client,
                )
            self.assertEqual(len(results), 3)
            self.assertTrue(all(r["ok"] for r in results))
            self.assertEqual(len(transport.calls), 3)
        finally:
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
