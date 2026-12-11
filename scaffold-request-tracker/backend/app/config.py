import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

APP_ENV = os.getenv("APP_ENV", "local").strip().lower()
LOCAL_DEV_USER_EMAIL = os.getenv("LOCAL_DEV_USER_EMAIL", "local.user@company.com")
_db = Path(os.getenv("DATABASE_PATH", "./data/app.db"))
DATABASE_PATH = _db if _db.is_absolute() else (ROOT / _db).resolve()
UPLOAD_DIR = DATABASE_PATH.parent / "uploads"
FIRESTORE_DATABASE = os.getenv("FIRESTORE_DATABASE", "") or "(default)"
GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "") or None
IAP_AUDIENCE = os.getenv("IAP_AUDIENCE", "")
FRONTEND_DIST = ROOT / "frontend" / "dist"
