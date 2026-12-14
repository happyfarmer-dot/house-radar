import os
from typing import Any, Dict, List
import httpx


def format_alert_text(notif: Dict[str, Any]) -> str:
    lines = [
        notif.get("title") or "🔥 房市破盤雷達通知",
        f"規則：{notif.get('rule_name') or '低價監控雷達'}",
        notif.get("message") or "",
        f"總價：{round(float(notif.get('price_wan') or 0))} 萬｜低於行情：{notif.get('below_market_wan')} 萬/坪 (-{notif.get('below_market_pct')}%)｜評分：{notif.get('investment_score')}",
    ]
    if notif.get("source_url"):
        lines.append(f"原網頁：{notif['source_url']}")
    return "\n".join(lines)


def dispatch_external_notifications(notif: Dict[str, Any], client: httpx.Client | None = None) -> List[Dict[str, Any]]:
    """
    Dispatch a triggered watch-rule notification to configured external channels:
    - LINE Messaging API (LINE_CHANNEL_ACCESS_TOKEN + LINE_USER_ID)
    - Telegram Bot (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID)
    - Outbound Webhook (OUTBOUND_WEBHOOK_URL, e.g. Zapier / n8n / Discord)
    All credentials are read strictly from environment variables (.env).
    """
    results: List[Dict[str, Any]] = []
    text = format_alert_text(notif)

    line_token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    line_user = os.environ.get("LINE_USER_ID", "").strip()
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    webhook_url = os.environ.get("OUTBOUND_WEBHOOK_URL", "").strip()

    if not any([line_token and line_user, tg_token and tg_chat, webhook_url]):
        return results

    own_client = client is None
    http = client or httpx.Client(timeout=10.0)
    try:
        if line_token and line_user:
            try:
                r = http.post(
                    "https://api.line.me/v2/bot/message/push",
                    headers={"Authorization": f"Bearer {line_token}", "Content-Type": "application/json"},
                    json={"to": line_user, "messages": [{"type": "text", "text": text}]},
                )
                results.append({"channel": "line", "ok": r.status_code < 300, "status": r.status_code})
            except Exception as exc:
                results.append({"channel": "line", "ok": False, "error": str(exc)})

        if tg_token and tg_chat:
            try:
                r = http.post(
                    f"https://api.telegram.org/bot{tg_token}/sendMessage",
                    json={"chat_id": tg_chat, "text": text, "disable_web_page_preview": False},
                )
                results.append({"channel": "telegram", "ok": r.status_code < 300, "status": r.status_code})
            except Exception as exc:
                results.append({"channel": "telegram", "ok": False, "error": str(exc)})

        if webhook_url:
            try:
                r = http.post(webhook_url, json={"text": text, "notification": notif})
                results.append({"channel": "webhook", "ok": r.status_code < 300, "status": r.status_code})
            except Exception as exc:
                results.append({"channel": "webhook", "ok": False, "error": str(exc)})
    finally:
        if own_client:
            http.close()

    return results
