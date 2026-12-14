import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv()

DB_PATH = Path(os.environ.get("HOUSE_RADAR_DB", str(BASE_DIR / "house_radar.db")))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
GEOCODER_PROVIDER = os.environ.get("GEOCODER_PROVIDER", "cache_only").strip().lower()
TGOS_API_KEY = os.environ.get("TGOS_API_KEY", "").strip()
CRAWLER_MIN_DELAY_SEC = float(os.environ.get("CRAWLER_MIN_DELAY_SEC", "1.2"))
CRAWLER_TIMEOUT_SEC = float(os.environ.get("CRAWLER_TIMEOUT_SEC", "15.0"))
