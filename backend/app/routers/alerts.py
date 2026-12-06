import asyncio
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..database import db_session
from ..models import WatchRuleCreate, WatchRuleUpdate
from ..monitor import event_bus, scan_watch_rules

router = APIRouter(prefix="/api", tags=["alerts"])


@router.get("/watch-rules")
def list_watch_rules():
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM watch_rules ORDER BY created_at DESC").fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["filters"] = json.loads(d.pop("filters_json") or "{}")
            d["is_enabled"] = bool(d["is_enabled"])
            d["sound_enabled"] = bool(d["sound_enabled"])
            d["browser_notify"] = bool(d["browser_notify"])
            items.append(d)
        return {"items": items}


@router.post("/watch-rules")
def create_watch_rule(payload: WatchRuleCreate):
    now_iso = datetime.now().isoformat()
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO watch_rules (name, tab, filters_json, is_enabled, sound_enabled, browser_notify, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.tab,
                json.dumps(payload.filters, ensure_ascii=False),
                1 if payload.is_enabled else 0,
                1 if payload.sound_enabled else 0,
                1 if payload.browser_notify else 0,
                now_iso,
            ),
        )
        rule_id = cur.lastrowid
        # Mark existing matching listings as baseline so we don't spam old items, OR notify only newly arriving items.
        # Actually, let's immediately scan once if user wants instant feedback? Better: scan and report count!
        notifs = scan_watch_rules(conn)
        return {"id": rule_id, "matched_notifications": len(notifs)}


@router.patch("/watch-rules/{rule_id}")
def update_watch_rule(rule_id: int, payload: WatchRuleUpdate):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM watch_rules WHERE id = ?", (rule_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到監控雷達規則")

        name = payload.name if payload.name is not None else row["name"]
        filters_json = json.dumps(payload.filters, ensure_ascii=False) if payload.filters is not None else row["filters_json"]
        is_enabled = (1 if payload.is_enabled else 0) if payload.is_enabled is not None else row["is_enabled"]
        sound_enabled = (1 if payload.sound_enabled else 0) if payload.sound_enabled is not None else row["sound_enabled"]
        browser_notify = (1 if payload.browser_notify else 0) if payload.browser_notify is not None else row["browser_notify"]

        conn.execute(
            """
            UPDATE watch_rules
            SET name = ?, filters_json = ?, is_enabled = ?, sound_enabled = ?, browser_notify = ?
            WHERE id = ?
            """,
            (name, filters_json, is_enabled, sound_enabled, browser_notify, rule_id),
        )
        return {"ok": True, "id": rule_id}


@router.delete("/watch-rules/{rule_id}")
def delete_watch_rule(rule_id: int):
    with db_session() as conn:
        conn.execute("DELETE FROM watch_rules WHERE id = ?", (rule_id,))
        return {"ok": True}


@router.get("/notifications")
def list_notifications(limit: int = 50):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        unread = conn.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0").fetchone()[0]
        items = []
        for r in rows:
            d = dict(r)
            d["is_read"] = bool(d["is_read"])
            items.append(d)
        return {"items": items, "unread_count": unread}


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int):
    with db_session() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
        return {"ok": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read():
    with db_session() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")
        return {"ok": True}


@router.delete("/notifications")
def clear_notifications():
    with db_session() as conn:
        conn.execute("DELETE FROM notifications")
        return {"ok": True}


@router.get("/events/stream")
async def sse_events_stream(request: Request):
    """Real-time Server-Sent Events stream for instant in-app push notifications."""
    queue = event_bus.subscribe()

    async def event_generator():
        try:
            yield f"data: {json.dumps({'event': 'connected', 'data': {'ts': datetime.now().isoformat()}})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            event_bus.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
