"""
Configuration - Define paths and settings directly.
"""
from pathlib import Path

# API Settings (Hardcoded in config as requested)
API_KEY = "sk-iwoeD6CuC6r0qTJzFJ3ShoJSbLmMkpFhC12pYeWKPRITu7QH"
BASE_URL = "https://api.gapgpt.ir/v1"
MODEL = "gpt-4o"

# Paths
APP_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = APP_DIR / "documents"
DATA_DIR = APP_DIR / "data"
LOGS_DIR = APP_DIR / "logs"
VECTOR_DB_PATH = DATA_DIR / "vector_db"

# Create directories if they don't exist
DOCUMENTS_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)
VECTOR_DB_PATH.mkdir(exist_ok=True)

# Knowledge base paths
KNOWLEDGE_FILE = DATA_DIR / "knowledge.json"
CONVERSATIONS_FILE = DATA_DIR / "conversations.json"

# Chunking & Retrieval settings
TOP_K = 5
SIMILARITY_THRESHOLD = 0.25   # ← از 0.5 به 0.25
CHUNK_SIZE = 400
CHUNK_OVERLAP = 80

# System prompts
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
5. اگر اطلاعات کافی نیست، فقط بگو «نمی‌دانم» و پاسخ را از خود نساز.  ← این خط جدید

اسناد مرتبط:
{context}
"""