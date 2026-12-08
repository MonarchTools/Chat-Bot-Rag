"""
Configuration - Paths, RAG settings, and API defaults.
API credentials are managed via UI and stored in settings.json.
"""
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent

# Paths
DOCUMENTS_DIR = APP_DIR / "documents"
DATA_DIR = APP_DIR / "data"
LOGS_DIR = APP_DIR / "logs"
VECTOR_DB_PATH = DATA_DIR / "vector_db"

# Create directories
DOCUMENTS_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)
VECTOR_DB_PATH.mkdir(exist_ok=True)

# Settings file for API config (managed via UI)
SETTINGS_FILE = DATA_DIR / "settings.json"

DEFAULT_API_SETTINGS = {
    "api_key": "",
    "base_url": "https://api.gapgpt.ir/v1",
    "model": "gpt-4o",
}

# RAG settings
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
TOP_K = 5
SIMILARITY_THRESHOLD = 0.25

# Legacy variables (for backward compatibility)
API_KEY = ""
BASE_URL = DEFAULT_API_SETTINGS["base_url"]
MODEL = DEFAULT_API_SETTINGS["model"]

# System Prompts
SYSTEM_PROMPT = """
تو یک دستیار هوشمند و دقیق هستی.
فقط بر اساس اطلاعات معتبر و اسناد ارائه‌شده پاسخ بده.
اگر جواب را در اسناد پیدا نکردی، صادقانه اعلام کن که اطلاعات کافی نیست.
اطلاعات ساختگی تولید نکن.
همیشه منابع پاسخ را ذکر کن (نام فایل و بخش مربوطه).
"""

RAG_SYSTEM_PROMPT = """
تو یک دستیار هوشمند و دقیق هستی که بر اساس اسناد ارائه‌شده پاسخ می‌دهی.
دستورالعمل‌ها:
1. فقط از اطلاعات موجود در اسناد زیر استفاده کن.
2. اگر پاسخ در اسناد نیست، بگو "در اسناد موجود اطلاعاتی برای این سؤال پیدا نکردم."
3. اطلاعات ساختگی تولید نکن.
4. در پایان پاسخ، منابع را ذکر کن (نام فایل و بخش).

اسناد مرتبط:
{context}
"""