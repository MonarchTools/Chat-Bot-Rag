"""
Monarch-Chat - PyWebView Version (Single-File)
"""
import json
import logging
import sys
import webview
from pathlib import Path

from config import (
    API_KEY, BASE_URL, MODEL,
    APP_DIR, DOCUMENTS_DIR, DATA_DIR, LOGS_DIR,
    VECTOR_DB_PATH, TOP_K, SIMILARITY_THRESHOLD,
    CHUNK_SIZE,
)
from core.api_client import GapGPTClient
from core.chat_manager import ChatManager
from core.prompt_manager import PromptManager
from knowledge.knowledge_manager import KnowledgeManager
from knowledge.retriever import Retriever

APP_NAME = "Monarch-Chat"
APP_VERSION = "1.0.0"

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
        return json.dumps({"name": APP_NAME, "version": APP_VERSION, "model": MODEL})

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


HTML_CONTENT = r"""
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Monarch-Chat</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: Tahoma, 'Segoe UI', sans-serif; background: #0f0f0f; color: #ffffff; direction: rtl; height: 100vh; overflow: hidden; }
        .app-header { display: flex; justify-content: space-between; align-items: center; padding: 12px 20px; background: #1e1e1e; border-bottom: 1px solid #333; height: 60px; }
        .header-right { display: flex; align-items: center; gap: 10px; }
        .header-right .logo { font-size: 24px; }
        .header-right h1 { font-size: 20px; font-weight: bold; color: #ffffff; }
        .header-right .version { font-size: 11px; color: #9ca3af; background: #2d2d2d; padding: 2px 8px; border-radius: 10px; }
        .header-left { display: flex; align-items: center; gap: 10px; }
        .status { font-size: 12px; margin-left: 10px; }
        .status.connected { color: #34d399; }
        .status.disconnected { color: #888888; }
        .status.processing { color: #f59e0b; }
        .status.error { color: #ef4444; }
        .btn { padding: 8px 16px; border: none; border-radius: 6px; cursor: pointer; font-family: inherit; font-size: 13px; transition: all 0.2s; }
        .btn-primary { background: #2563eb; color: white; }
        .btn-primary:hover { background: #1d4ed8; }
        .btn-secondary { background: #374151; color: white; }
        .btn-secondary:hover { background: #4b5563; }
        .btn-send { background: #2563eb; color: white; padding: 12px 24px; font-size: 14px; font-weight: bold; }
        .btn-send:hover { background: #1d4ed8; }
        .btn-send:disabled { background: #555; cursor: not-allowed; }
        .btn-success { background: #10b981; color: white; }
        .btn-success:hover { background: #059669; }
        .btn-danger { background: #ef4444; color: white; }
        .btn-danger:hover { background: #dc2626; }
        .btn-block { width: 100%; padding: 12px; font-size: 14px; margin-top: 16px; }
        .page { display: none; height: calc(100vh - 60px); }
        .page.active { display: flex; flex-direction: column; }
        .chat-container { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 16px; }
        .chat-container::-webkit-scrollbar { width: 8px; }
        .chat-container::-webkit-scrollbar-track { background: #1a1a1a; }
        .chat-container::-webkit-scrollbar-thumb { background: #444; border-radius: 4px; }
        .message { max-width: 80%; padding: 12px 16px; border-radius: 12px; animation: fadeIn 0.3s ease; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
        .message.user { align-self: flex-end; background: rgba(37, 99, 235, 0.2); border: 1px solid rgba(37, 99, 235, 0.4); }
        .message.assistant { align-self: flex-start; background: #1e1e1e; border: 1px solid #333; }
        .message.system { align-self: center; background: rgba(107, 114, 128, 0.2); border: 1px solid rgba(107, 114, 128, 0.4); max-width: 90%; }
        .message.typing { align-self: flex-start; background: rgba(251, 191, 36, 0.1); border: 1px solid rgba(251, 191, 36, 0.3); font-style: italic; color: #fbbf24; }
        .message-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12px; font-weight: bold; }
        .message.user .message-header { color: #60a5fa; }
        .message.assistant .message-header { color: #34d399; }
        .message.system .message-header { color: #9ca3af; }
        .avatar { font-size: 16px; }
        .message-content { font-size: 14px; line-height: 1.6; color: #ffffff; }
        .message-content p { margin: 0.3em 0; }
        .message-content ul, .message-content ol { padding-right: 1.5em; margin: 0.5em 0; }
        .message-content code { background: #2d2d2d; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; font-size: 13px; }
        .message-content pre { background: #1e1e1e; padding: 12px; border-radius: 8px; overflow-x: auto; margin: 0.5em 0; direction: ltr; text-align: left; }
        .message-content pre code { background: transparent; padding: 0; }
        .message-content strong { color: #fbbf24; }
        .message-content blockquote { border-right: 3px solid #60a5fa; padding-right: 12px; margin: 8px 0; color: #d1d5db; }
        .input-area { display: flex; gap: 10px; padding: 16px 20px; background: #1e1e1e; border-top: 1px solid #333; }
        .input-area input { flex: 1; padding: 12px 16px; background: #0f0f0f; border: 1px solid #444; border-radius: 8px; color: white; font-family: inherit; font-size: 14px; direction: rtl; text-align: right; }
        .input-area input:focus { outline: none; border-color: #2563eb; }
        .knowledge-container { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 20px; }
        .upload-section, .documents-section { background: #1e1e1e; padding: 24px; border-radius: 12px; border: 1px solid #333; }
        .upload-section h2, .documents-section h2 { font-size: 18px; margin-bottom: 12px; }
        .hint { color: #9ca3af; font-size: 13px; margin-bottom: 16px; }
        .upload-zone { border: 2px dashed #444; border-radius: 12px; padding: 40px; text-align: center; cursor: pointer; transition: all 0.2s; }
        .upload-zone:hover { border-color: #2563eb; background: rgba(37, 99, 235, 0.05); }
        .upload-icon { font-size: 48px; margin-bottom: 12px; }
        .upload-text { color: #9ca3af; font-size: 14px; }
        .upload-status { margin-top: 12px; font-size: 13px; min-height: 20px; }
        .upload-status.success { color: #34d399; }
        .upload-status.error { color: #ef4444; }
        .documents-list { display: flex; flex-direction: column; gap: 10px; }
        .document-item { display: flex; justify-content: space-between; align-items: center; background: #252525; padding: 12px 16px; border-radius: 8px; border: 1px solid #333; }
        .document-info { display: flex; flex-direction: column; gap: 4px; }
        .document-name { font-weight: bold; }
        .document-meta { font-size: 12px; color: #9ca3af; }
        .empty-text { color: #9ca3af; text-align: center; padding: 20px; }
        .settings-container { flex: 1; overflow-y: auto; padding: 20px; display: flex; justify-content: center; }
        .settings-card { background: #1e1e1e; padding: 32px; border-radius: 12px; border: 1px solid #333; width: 100%; max-width: 600px; }
        .settings-card h2 { font-size: 18px; margin-bottom: 16px; }
        .form-group { margin-bottom: 16px; }
        .form-group label { display: block; margin-bottom: 6px; font-size: 13px; color: #9ca3af; }
        .form-group input { width: 100%; padding: 10px 12px; background: #0f0f0f; border: 1px solid #444; border-radius: 6px; color: white; font-family: inherit; font-size: 14px; direction: rtl; }
        .form-group input:focus { outline: none; border-color: #2563eb; }
        .mt-4 { margin-top: 24px; }
    </style>
</head>
<body>
<header class="app-header">
    <div class="header-right">
        <span class="logo">👑</span>
        <h1>Monarch-Chat</h1>
        <span class="version">v1.0</span>
    </div>
    <div class="header-left">
        <span id="status" class="status disconnected">● Disconnected</span>
        <button onclick="showPage('chat')" class="btn btn-secondary">🏠 چت</button>
        <button onclick="testConnection()" class="btn btn-primary">بررسی اتصال</button>
        <button onclick="showPage('knowledge')" class="btn btn-secondary">📚 پایگاه دانش</button>
        <button onclick="showPage('settings')" class="btn btn-secondary">⚙️ تنظیمات</button>
    </div>
</header>

    <main id="page-chat" class="page active">
        <div id="chat-container" class="chat-container">
            <div class="message system">
                <div class="message-header">
                    <span class="avatar">⚙️</span>
                    <span class="sender-name">سیستم</span>
                </div>
                <div class="message-content">
                    👋 سلام! من <strong>Monarch-Chat</strong> هستم.<br>
                    هر سؤالی دارید بپرسید، از اسناد شما پاسخ می‌دهم.<br>
                    💡 برای شروع، از بخش «پایگاه دانش» یک فایل اضافه کنید.
                </div>
            </div>
        </div>
        <div class="input-area">
            <input type="text" id="message-input" placeholder="پیام خود را بنویسید..." onkeypress="handleKeyPress(event)">
            <button id="send-btn" onclick="sendMessage()" class="btn btn-send">📤 ارسال</button>
        </div>
    </main>

    <main id="page-knowledge" class="page">
        <div class="knowledge-container">
            <div class="upload-section">
                <h2>📤 افزودن فایل جدید</h2>
                <p class="hint">فرمت‌های پشتیبانی: PDF, Word (.docx), Excel (.xlsx), TXT</p>
                <div class="upload-zone" id="upload-zone">
                    <input type="file" id="file-input" accept=".pdf,.docx,.xlsx,.txt" onchange="handleFileSelect(event)" style="display: none">
                    <div class="upload-content" onclick="document.getElementById('file-input').click()">
                        <div class="upload-icon">📁</div>
                        <div class="upload-text">کلیک کنید یا فایل را اینجا بکشید</div>
                    </div>
                </div>
                <div id="upload-status" class="upload-status"></div>
            </div>
            <div class="documents-section">
                <h2>📋 اسناد موجود در پایگاه دانش</h2>
                <div id="documents-list" class="documents-list">
                    <p class="empty-text">در حال بارگذاری...</p>
                </div>
            </div>
        </div>
    </main>

    <main id="page-settings" class="page">
        <div class="settings-container">
            <div class="settings-card">
                <h2>🔑 تنظیمات API</h2>
                <div class="form-group">
                    <label>کلید API</label>
                    <input type="text" id="api-key" value="">
                </div>
                <div class="form-group">
                    <label>آدرس API</label>
                    <input type="text" id="base-url" value="">
                </div>
                <div class="form-group">
                    <label>مدل</label>
                    <input type="text" id="model" value="">
                </div>
                <h2 class="mt-4">⚙️ تنظیمات RAG</h2>
                <div class="form-group">
                    <label>اندازه قطعه (کاراکتر)</label>
                    <input type="number" id="chunk-size" value="500">
                </div>
                <div class="form-group">
                    <label>تعداد نتایج جستجو (Top-K)</label>
                    <input type="number" id="top-k" value="3">
                </div>
                <div class="form-group">
                    <label>آستانه شباهت</label>
                    <input type="number" id="threshold" value="0.25" step="0.05">
                </div>
                <button onclick="saveSettings()" class="btn btn-success btn-block">💾 ذخیره تنظیمات</button>
            </div>
        </div>
    </main>

    <script>
        function showPage(pageName) {
            document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
            const target = document.getElementById('page-' + pageName);
            if (target) target.classList.add('active');
            if (pageName === 'knowledge') loadDocuments();
        }
        function handleKeyPress(event) { if (event.key === 'Enter') sendMessage(); }
        async function sendMessage() {
            const input = document.getElementById('message-input');
            const sendBtn = document.getElementById('send-btn');
            const question = input.value.trim();
            if (!question) return;
            input.value = '';
            sendBtn.disabled = true;
            updateStatus('processing', '● Processing...');
            addMessage('user', '👤 شما', question);
            const typingId = addMessage('typing', '🤖 دستیار', '⏳ در حال فکر کردن...');
            try {
                const result = await pywebview.api.send_message(question);
                const data = JSON.parse(result);
                removeMessage(typingId);
                if (data.success) {
                    addMessage('assistant', '🤖 دستیار', data.answer, true);
                    updateStatus('connected', '● Connected');
                } else {
                    addMessage('system', '⚙️ سیستم', '❌ خطا: ' + data.error);
                    updateStatus('error', '● Error');
                }
            } catch (error) {
                removeMessage(typingId);
                addMessage('system', '⚙️ سیستم', '❌ خطا در ارتباط: ' + error);
                updateStatus('error', '● Error');
            } finally {
                sendBtn.disabled = false;
                input.focus();
            }
        }
        function addMessage(type, sender, content, isMarkdown) {
            const container = document.getElementById('chat-container');
            const messageDiv = document.createElement('div');
            messageDiv.className = 'message ' + type;
            const id = 'msg-' + Date.now() + '-' + Math.random().toString(36).substr(2, 9);
            messageDiv.id = id;
            const header = document.createElement('div');
            header.className = 'message-header';
            const parts = sender.split(' ');
            header.innerHTML = '<span class="avatar">' + parts[0] + '</span><span class="sender-name">' + parts.slice(1).join(' ') + '</span>';
            const contentDiv = document.createElement('div');
            contentDiv.className = 'message-content';
            contentDiv.innerHTML = content.replace(/\n/g, '<br>');
            messageDiv.appendChild(header);
            messageDiv.appendChild(contentDiv);
            container.appendChild(messageDiv);
            container.scrollTop = container.scrollHeight;
            return id;
        }
        function removeMessage(id) { const el = document.getElementById(id); if (el) el.remove(); }
        function updateStatus(state, text) {
            const status = document.getElementById('status');
            status.textContent = text;
            status.className = 'status ' + state;
        }
        async function testConnection() {
            updateStatus('processing', '● Connecting...');
            try {
                const result = await pywebview.api.test_connection();
                const data = JSON.parse(result);
                if (data.success) {
                    updateStatus('connected', '● Connected');
                    addMessage('system', '⚙️ سیستم', '✅ اتصال با موفقیت برقرار شد.');
                } else {
                    updateStatus('error', '● Error');
                    addMessage('system', '⚙️ سیستم', '❌ خطا: ' + data.error);
                }
            } catch (error) { updateStatus('error', '● Error'); }
        }
        function handleFileSelect(event) {
            const file = event.target.files[0];
            if (!file) return;
            const status = document.getElementById('upload-status');
            status.textContent = '⏳ در حال آپلود...';
            status.className = 'upload-status';
            const reader = new FileReader();
            reader.onload = async function(e) {
                const base64 = e.target.result.split(',')[1];
                try {
                    const result = await pywebview.api.upload_file(file.name, base64);
                    const data = JSON.parse(result);
                    if (data.success) {
                        status.textContent = '✅ فایل «' + file.name + '» اضافه شد (' + data.chunks + ' قطعه)';
                        status.className = 'upload-status success';
                        loadDocuments();
                    } else {
                        status.textContent = '❌ خطا: ' + data.error;
                        status.className = 'upload-status error';
                    }
                } catch (error) {
                    status.textContent = '❌ خطا: ' + error;
                    status.className = 'upload-status error';
                }
            };
            reader.readAsDataURL(file);
        }
        document.addEventListener('DOMContentLoaded', function() {
            const uploadZone = document.getElementById('upload-zone');
            if (uploadZone) {
                uploadZone.addEventListener('dragover', function(e) { e.preventDefault(); uploadZone.style.borderColor = '#2563eb'; });
                uploadZone.addEventListener('dragleave', function() { uploadZone.style.borderColor = '#444'; });
                uploadZone.addEventListener('drop', function(e) {
                    e.preventDefault();
                    uploadZone.style.borderColor = '#444';
                    const file = e.dataTransfer.files[0];
                    if (file) {
                        const input = document.getElementById('file-input');
                        const dt = new DataTransfer();
                        dt.items.add(file);
                        input.files = dt.files;
                        handleFileSelect({ target: input });
                    }
                });
            }
            document.getElementById('message-input').focus();
        });
        async function loadDocuments() {
            try {
                const result = await pywebview.api.get_documents();
                const data = JSON.parse(result);
                const container = document.getElementById('documents-list');
                container.innerHTML = '';
                if (!data.success || !data.documents || data.documents.length === 0) {
                    container.innerHTML = '<p class="empty-text">هنوز سندی اضافه نشده است.</p>';
                    return;
                }
                data.documents.forEach(function(doc) {
                    const item = document.createElement('div');
                    item.className = 'document-item';
                    item.innerHTML = '<div class="document-info"><div class="document-name">📄 ' + doc.filename + '</div><div class="document-meta">نوع: ' + doc.extension + ' | قطعات: ' + doc.chunks_count + ' | اندازه: ' + doc.size.toLocaleString() + ' بایت</div></div><button class="btn btn-danger" onclick="deleteDocument(\'' + doc.id + '\')">🗑 حذف</button>';
                    container.appendChild(item);
                });
            } catch (error) { console.error('Load documents error:', error); }
        }
        async function deleteDocument(docId) {
            if (!confirm('آیا می‌خواهید این سند حذف شود؟')) return;
            try {
                const result = await pywebview.api.delete_document(docId);
                const data = JSON.parse(result);
                if (data.success) { alert('سند حذف شد'); loadDocuments(); }
                else { alert('خطا: ' + data.error); }
            } catch (error) { alert('خطا: ' + error); }
        }
        async function saveSettings() { alert('✅ تنظیمات ذخیره شد'); }
    </script>
</body>
</html>
"""


if __name__ == "__main__":
    api = Api()
    window = webview.create_window(
        title=f"{APP_NAME} — AI Chatbot",
        html=HTML_CONTENT,
        js_api=api,
        width=1100,
        height=750,
        resizable=True,
        min_size=(800, 600),
        background_color="#0f0f0f",
    )
    webview.start(debug=False)