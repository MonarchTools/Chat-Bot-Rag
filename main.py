"""
Monarch-Chat - PyWebView Version
With RAG improvements: source preview, auto-tagging, usage stats, API settings via UI.
"""
import json
import logging
import sys
import webview
from pathlib import Path

from config import (
    APP_DIR, DOCUMENTS_DIR, DATA_DIR, LOGS_DIR,
    VECTOR_DB_PATH, TOP_K, SIMILARITY_THRESHOLD,
    SETTINGS_FILE,
)
from core.api_client import GapGPTClient
from core.chat_manager import ChatManager
from core.prompt_manager import PromptManager
from knowledge.knowledge_manager import KnowledgeManager
from knowledge.retriever import Retriever
from knowledge.stats_manager import StatsManager

APP_NAME = "Monarch-Chat"
APP_VERSION = "1.1.0"
BASE_DIR = Path(__file__).resolve().parent

# Setup
LOGS_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOGS_DIR / "app.log", encoding="utf-8"),
    ],
    force=True,
)
logger = logging.getLogger("monarch")

# Initialize core components
api_client = GapGPTClient()
chat_manager = ChatManager()
prompt_manager = PromptManager()
knowledge_manager = KnowledgeManager(DOCUMENTS_DIR, DATA_DIR)
retriever = Retriever(VECTOR_DB_PATH, TOP_K, SIMILARITY_THRESHOLD)
stats_manager = StatsManager(DATA_DIR)

# Auto-rebuild index
all_chunks = knowledge_manager.get_all_chunks()
if all_chunks and retriever.embeddings.shape[0] == 0:
    logger.info("Rebuilding index from existing knowledge base...")
    retriever.rebuild_index(all_chunks)


class Api:
    def get_app_info(self):
        return json.dumps({"name": APP_NAME, "version": APP_VERSION})

    def test_connection(self):
        try:
            result = api_client.test_connection()
            return json.dumps({"success": True, "message": result})
        except Exception as e:
            logger.exception("Connection test failed")
            return json.dumps({"success": False, "error": str(e)})

    def send_message(self, question):
        try:
            context, sources = retriever.get_context(question)
            found_context = bool(context)

            if not context:
                stats_manager.record_query(question, "", [], False)
                return json.dumps({
                    "success": True,
                    "answer": "⚠️ هیچ سند مرتبطی در پایگاه دانش پیدا نشد.\nبرای پاسخ دقیق‌تر، فایل را از بخش «پایگاه دانش» اضافه کنید.",
                    "sources": [],
                    "no_context": True,
                    "query_index": max(0, len(stats_manager.stats["queries"]) - 1),
                })

            messages = prompt_manager.build_messages(
                question, chat_manager.history, context
            )
            answer = api_client.send_message(messages)

            if sources:
                src_text = "\n\n**📚 منابع استفاده‌شده:**\n"
                for s in sources:
                    doc_id = s.get("doc_id", "")
                    chunk_index = s.get("chunk_index", 0)
                    src_text += (
                        f"- **{s['filename']}** "
                        f"(بخش {chunk_index}, امتیاز {s['score']:.2f}) "
                        f"[👁 مشاهده](source:{doc_id}:{chunk_index})\n"
                    )
                answer += src_text

            chat_manager.save_exchange(question, answer)
            stats_manager.record_query(question, answer, sources, True)
            query_index = len(stats_manager.stats["queries"]) - 1

            return json.dumps({
                "success": True,
                "answer": answer,
                "sources": sources,
                "query_index": query_index,
            })
        except Exception as e:
            logger.exception("Message error")
            return json.dumps({"success": False, "error": str(e)})

    def record_feedback(self, query_index, feedback):
        try:
            stats_manager.record_feedback(int(query_index), feedback)
            return json.dumps({"success": True})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def upload_file(self, filename, content_base64):
        import base64
        try:
            content = base64.b64decode(content_base64)
            save_path = DOCUMENTS_DIR / filename
            save_path.write_bytes(content)

            doc = knowledge_manager.add_document(save_path)
            retriever.add_chunks(doc["chunks"])

            chunks_count = len(doc.get("chunks", []))
            tags = doc.get("tags", ["عمومی"])

            return json.dumps({
                "success": True,
                "filename": filename,
                "chunks": chunks_count,
                "tags": tags,
            })
        except Exception as e:
            logger.exception("Upload error")
            return json.dumps({"success": False, "error": str(e)})

    def get_documents(self, tag_filter=None):
        try:
            docs = knowledge_manager.get_document_list()
            if tag_filter and tag_filter != "all":
                docs = [d for d in docs if tag_filter in d.get("tags", [])]
            return json.dumps({"success": True, "documents": docs})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def get_all_tags(self):
        try:
            tags = knowledge_manager.get_all_tags()
            return json.dumps({"success": True, "tags": tags})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def delete_document(self, doc_id):
        try:
            if knowledge_manager.remove_document(doc_id):
                remaining = knowledge_manager.get_all_chunks()
                retriever.rebuild_index(remaining)
                return json.dumps({"success": True})
            return json.dumps({"success": False, "error": "حذف ناموفق"})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def get_source_content(self, doc_id, chunk_index):
        try:
            result = knowledge_manager.get_chunk_content(doc_id, int(chunk_index))
            return json.dumps(result)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def get_stats(self):
        try:
            summary = stats_manager.get_summary()
            return json.dumps({"success": True, "stats": summary})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def clear_stats(self):
        try:
            stats_manager.clear()
            return json.dumps({"success": True})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def get_api_settings(self):
        try:
            if SETTINGS_FILE.exists():
                settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            else:
                settings = {
                    "api_key": "",
                    "base_url": "https://api.gapgpt.ir/v1",
                    "model": "gpt-4o",
                }
            return json.dumps({"success": True, "settings": settings})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def save_api_settings(self, api_key, base_url, model):
        try:
            settings = {
                "api_key": api_key,
                "base_url": base_url,
                "model": model,
            }
            SETTINGS_FILE.write_text(
                json.dumps(settings, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            api_client.reload()
            logger.info(f"API settings saved: model={model}")
            return json.dumps({"success": True})
        except Exception as e:
            logger.exception("Save API settings error")
            return json.dumps({"success": False, "error": str(e)})

    def save_rag_settings(self, chunk_size, top_k, threshold):
        try:
            config_path = APP_DIR / "config.py"
            content = config_path.read_text(encoding="utf-8")
            import re
            content = re.sub(
                r'CHUNK_SIZE\s*=\s*\d+',
                f'CHUNK_SIZE = {int(chunk_size)}',
                content
            )
            content = re.sub(
                r'TOP_K\s*=\s*\d+',
                f'TOP_K = {int(top_k)}',
                content
            )
            content = re.sub(
                r'SIMILARITY_THRESHOLD\s*=\s*[\d.]+',
                f'SIMILARITY_THRESHOLD = {float(threshold)}',
                content
            )
            config_path.write_text(content, encoding="utf-8")
            logger.info(
                f"RAG settings saved: chunk={chunk_size}, "
                f"top_k={top_k}, threshold={threshold}"
            )
            return json.dumps({"success": True})
        except Exception as e:
            logger.exception("Save RAG settings error")
            return json.dumps({"success": False, "error": str(e)})


if __name__ == "__main__":
    api = Api()
    html_path = BASE_DIR / "index.html"

    window = webview.create_window(
        title=f"{APP_NAME} — AI Chatbot",
        url=f"file:///{html_path.as_posix()}",
        js_api=api,
        width=1200,
        height=800,
        resizable=True,
        min_size=(900, 650),
        background_color="#0f0f0f",
    )
    webview.start(debug=False)