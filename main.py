"""
Monarch-Chat - PyWebView Version
Lightweight main file. UI is in index.html / style.css / script.js
"""
import json
import logging
import sys
import webview
from pathlib import Path

from config import (
    APP_DIR, DOCUMENTS_DIR, DATA_DIR, LOGS_DIR,
    VECTOR_DB_PATH, TOP_K, SIMILARITY_THRESHOLD,
)
from core.api_client import GapGPTClient
from core.chat_manager import ChatManager
from core.prompt_manager import PromptManager
from knowledge.knowledge_manager import KnowledgeManager
from knowledge.retriever import Retriever

APP_NAME = "Monarch-Chat"
APP_VERSION = "1.0.0"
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

api_client = GapGPTClient()
chat_manager = ChatManager()
prompt_manager = PromptManager()
knowledge_manager = KnowledgeManager(DOCUMENTS_DIR, DATA_DIR)
retriever = Retriever(VECTOR_DB_PATH, TOP_K, SIMILARITY_THRESHOLD)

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
            if not context:
                return json.dumps({
                    "success": True,
                    "answer": "⚠️ هیچ سند مرتبطی در پایگاه دانش پیدا نشد.\nبرای پاسخ دقیق‌تر، فایل را از بخش «پایگاه دانش» اضافه کنید.",
                    "sources": [],
                    "no_context": True,
                })
            messages = prompt_manager.build_messages(question, chat_manager.history, context)
            answer = api_client.send_message(messages)
            if sources:
                src_text = "\n\n**📚 منابع استفاده‌شده:**\n"
                for s in sources:
                    src_text += f"- **{s['filename']}** (بخش {s['chunk_index']}, امتیاز {s['score']:.2f})\n"
                answer += src_text
            chat_manager.save_exchange(question, answer)
            return json.dumps({"success": True, "answer": answer, "sources": sources})
        except Exception as e:
            logger.exception("Message error")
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
            return json.dumps({
                "success": True,
                "filename": filename,
                "chunks": chunks_count,
            })
        except Exception as e:
            logger.exception("Upload error")
            return json.dumps({"success": False, "error": str(e)})

    def get_documents(self):
        try:
            docs = knowledge_manager.get_document_list()
            return json.dumps({"success": True, "documents": docs})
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

    def save_rag_settings(self, chunk_size, top_k, threshold):
        try:
            config_path = APP_DIR / "config.py"
            content = config_path.read_text(encoding="utf-8")
            import re
            content = re.sub(r'CHUNK_SIZE\s*=\s*\d+', f'CHUNK_SIZE = {int(chunk_size)}', content)
            content = re.sub(r'TOP_K\s*=\s*\d+', f'TOP_K = {int(top_k)}', content)
            content = re.sub(r'SIMILARITY_THRESHOLD\s*=\s*[\d.]+', f'SIMILARITY_THRESHOLD = {float(threshold)}', content)
            config_path.write_text(content, encoding="utf-8")
            logger.info(f"RAG settings saved: chunk={chunk_size}, top_k={top_k}, threshold={threshold}")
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
        width=1100,
        height=750,
        resizable=True,
        min_size=(800, 600),
        background_color="#0f0f0f",
    )
    webview.start(debug=False)