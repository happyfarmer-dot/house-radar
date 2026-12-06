from contextlib import asynccontextmanager
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import db_session, init_db
from .monitor import scan_watch_rules
from .seed_data import seed_database_if_empty
from .routers import alerts, listings, pipeline

scheduler = BackgroundScheduler()


def scheduled_watch_scan():
    try:
        with db_session() as conn:
            scan_watch_rules(conn)
    except Exception as exc:
        print(f"[Scheduler] Watch scan error: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with db_session() as conn:
        seed_database_if_empty(conn)
    scheduler.add_job(scheduled_watch_scan, "interval", seconds=60, id="watch_rule_scanner", replace_existing=True)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(
    title="房市破盤雷達 API (House Radar)",
    description="中古屋、新成屋、法拍屋市場搜尋與嚴格投資客低價推播系統",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(listings.router)
app.include_router(alerts.router)
app.include_router(pipeline.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "house-radar"}
