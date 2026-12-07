"""
GapGPT Modern Chat Window
CustomTkinter + Persian RTL + Markdown Rendering
Thread-safe RAG and API communication.
Bug-fixed: queue processing never stops, typing indicator is safe.
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import re
import threading
import logging
import queue

logger = logging.getLogger("gapgpt.gui")


class ChatWindow:

    def __init__(
        self,
        root,
        api_client,
        chat_manager,
        prompt_manager,
        knowledge_manager,
        retriever
    ):
        self.root = root
        self.api = api_client
        self.chat_manager = chat_manager
        self.prompt_manager = prompt_manager
        self.knowledge_manager = knowledge_manager
        self.retriever = retriever

        self.busy = False
        self.result_queue = queue.Queue()
        self.typing_index = None
        self.queue_running = False  # ⭐ جلوگیری از schedule تکراری

        self.root.title("GapGPT AI Chatbot")
        self.root.geometry("1000x700")
        self.root.minsize(800, 600)

        self.create_widgets()

        self.add_message(
            "SYSTEM",
            "👋 سلام! من دستیار هوشمند شما هستم.\n"
            "هر سؤالی دارید بپرسید، از اسناد شما پاسخ می‌دهم.\n"
            "💡 برای شروع، یک فایل از بخش «پایگاه دانش» اضافه کنید."
        )

        # ⭐ شروع process_queue با guard
        self._start_queue_processor()

    # ==================================================
    # Queue Processor (Bug-Fixed)
    # ==================================================

    def _start_queue_processor(self):
        """شروع پردازش queue با guard برای جلوگیری از تکرار."""
        if not self.queue_running:
            self.queue_running = True
            self.root.after(100, self._safe_process_queue)

    def _safe_process_queue(self):
        """پردازش queue که هرگز متوقف نمی‌شود."""
        try:
            self._process_queue_items()
        except Exception as error:
            logger.exception("Queue processing error")

        # ⭐ همیشه دوباره schedule شود (مگر اینکه پنجره بسته شده باشد)
        try:
            if self.root.winfo_exists():
                self.root.after(100, self._safe_process_queue)
            else:
                self.queue_running = False
        except tk.TclError:
            self.queue_running = False

    def _process_queue_items(self):
        """پردازش آیتم‌های queue."""
        while True:
            try:
                task, data = self.result_queue.get_nowait()
            except queue.Empty:
                break

            try:
                if task == "connection_success":
                    self.connection_success(data)
                elif task == "connection_failed":
                    self.connection_failed(data)
                elif task == "message_success":
                    self.message_success(data)
                elif task == "message_failed":
                    self.message_failed(data)
                elif task == "no_context":
                    self.no_context()
            except Exception as error:
                logger.exception(f"Error handling task: {task}")
                # ⭐ حتی اگر یک task خطا داد، بقیه پردازش شوند
                self.set_busy(False)
                self.status.configure(text="● Error", text_color="#ef4444")

    # ==================================================
    # Markdown Parser
    # ==================================================

    def render_markdown(self, text, text_widget, start_index):
        """رندر متن Markdown با تگ‌های Tkinter."""
        if not text:
            return

        lines = text.split("\n")
        current_index = start_index
        in_code_block = False
        code_block_content = []

        for line in lines:
            if line.strip().startswith("```"):
                if not in_code_block:
                    in_code_block = True
                    code_block_content = []
                    current_index = text_widget.index(current_index + "+1 line")
                else:
                    in_code_block = False
                    code_text = "\n".join(code_block_content)
                    text_widget.insert(current_index, "\n", "code_block_start")
                    text_widget.insert(current_index + "+1 line", code_text, "code_block_text")
                    text_widget.insert(current_index + "+2 lines", "\n\n", "code_block_end")
                    current_index = text_widget.index(current_index + "+3 lines")
                    code_block_content = []
                continue

            if in_code_block:
                code_block_content.append(line)
                continue

            if not line.strip():
                current_index = text_widget.index(current_index + "+1 line")
                continue

            if line.startswith("### "):
                text_widget.insert(current_index, line[4:] + "\n\n", "heading3")
                current_index = text_widget.index(current_index + "+2 lines")
                continue
            elif line.startswith("## "):
                text_widget.insert(current_index, line[3:] + "\n\n", "heading2")
                current_index = text_widget.index(current_index + "+2 lines")
                continue
            elif line.startswith("# "):
                text_widget.insert(current_index, line[2:] + "\n\n", "heading1")
                current_index = text_widget.index(current_index + "+2 lines")
                continue

            if line.strip() in ["---", "***", "___"]:
                text_widget.insert(current_index, "─" * 60 + "\n", "separator")
                current_index = text_widget.index(current_index + "+1 line")
                continue

            if re.match(r"^[\-\*]\s+", line):
                bullet_text = "• " + line[2:]
                text_widget.insert(current_index, bullet_text + "\n", "bullet_list")
                current_index = text_widget.index(current_index + "+1 line")
                continue

            numbered_match = re.match(r"^(\d+)\.\s+(.+)", line)
            if numbered_match:
                num = numbered_match.group(1)
                item = numbered_match.group(2)
                text_widget.insert(current_index, f"{num}. {item}\n", "numbered_list")
                current_index = text_widget.index(current_index + "+1 line")
                continue

            self._render_inline_markdown(text_widget, current_index, line)
            text_widget.insert(current_index + " line end", "\n")
            current_index = text_widget.index(current_index + "+1 line")

    def _render_inline_markdown(self, text_widget, index, line):
        """رندر فرمت‌های inline."""
        patterns = [
            (r"\*\*(.+?)\*\*", "bold"),
            (r"__(.+?)__", "bold"),
            (r"\*(.+?)\*", "italic"),
            (r"_(.+?)_", "italic"),
            (r"`(.+?)`", "inline_code"),
        ]

        remaining = line
        while remaining:
            earliest_match = None
            earliest_start = len(remaining)
            matched_text = None
            matched_tag = None

            for pattern, tag in patterns:
                match = re.search(pattern, remaining)
                if match and match.start() < earliest_start:
                    earliest_match = match
                    earliest_start = match.start()
                    matched_text = match.group(1)
                    matched_tag = tag

            if earliest_match:
                before = remaining[:earliest_start]
                if before:
                    text_widget.insert(index, before, "message_text")
                    index = text_widget.index(index + f"+ {len(before)} chars")

                text_widget.insert(index, matched_text, matched_tag)
                index = text_widget.index(index + f"+ {len(matched_text)} chars")
                remaining = remaining[earliest_match.end():]
            else:
                text_widget.insert(index, remaining, "message_text")
                break

    # ==================================================
    # UI
    # ==================================================

    def create_widgets(self):
        # Header
        header = ctk.CTkFrame(self.root, height=60, corner_radius=0)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="GapGPT Chatbot",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#ffffff"
        ).pack(side="right", padx=20, pady=15)

        self.status = ctk.CTkLabel(
            header,
            text="● Disconnected",
            text_color="#888888",
            font=ctk.CTkFont(size=12)
        )
        self.status.pack(side="left", padx=20)

        btn_frame = ctk.CTkFrame(header, fg_color="transparent")
        btn_frame.pack(side="left", padx=10)

        self.connection_button = ctk.CTkButton(
            btn_frame,
            text="بررسی اتصال",
            command=self.test_connection,
            width=120,
            height=35
        )
        self.connection_button.pack(side="right", padx=5)

        ctk.CTkButton(
            btn_frame,
            text="پایگاه دانش",
            command=self.open_knowledge_window,
            width=120,
            height=35
        ).pack(side="right", padx=5)

        ctk.CTkButton(
            btn_frame,
            text="تنظیمات",
            command=self.open_settings_window,
            width=120,
            height=35
        ).pack(side="right", padx=5)

        # Chat Area
        self.chat_box = ctk.CTkTextbox(
            self.root,
            wrap="word",
            font=ctk.CTkFont(family="Tahoma", size=13),
            corner_radius=0,
            fg_color="#1a1a1a",
            text_color="#ffffff",
            border_width=0,
            activate_scrollbars=True
        )
        self.chat_box.pack(fill="both", expand=True, padx=10, pady=10)
        self.chat_box.configure(state="disabled")

        text_widget = self.chat_box._textbox

        # Tags
        text_widget.tag_configure("sender_user", foreground="#60a5fa", font=("Tahoma", 13, "bold"), justify="right", spacing1=5, spacing3=3)
        text_widget.tag_configure("sender_assistant", foreground="#34d399", font=("Tahoma", 13, "bold"), justify="right", spacing1=5, spacing3=3)
        text_widget.tag_configure("sender_system", foreground="#9ca3af", font=("Tahoma", 12, "bold"), justify="right", spacing1=5, spacing3=3)
        text_widget.tag_configure("message_text", foreground="#ffffff", font=("Tahoma", 13), justify="right", spacing1=4, spacing3=6)
        text_widget.tag_configure("bold", foreground="#ffffff", font=("Tahoma", 13, "bold"), justify="right")
        text_widget.tag_configure("italic", foreground="#d1d5db", font=("Tahoma", 13, "italic"), justify="right")
        text_widget.tag_configure("inline_code", foreground="#fbbf24", font=("Consolas", 12), background="#2d2d2d", justify="right")
        text_widget.tag_configure("heading1", foreground="#60a5fa", font=("Tahoma", 18, "bold"), justify="right", spacing1=10, spacing3=5)
        text_widget.tag_configure("heading2", foreground="#34d399", font=("Tahoma", 16, "bold"), justify="right", spacing1=8, spacing3=4)
        text_widget.tag_configure("heading3", foreground="#fbbf24", font=("Tahoma", 14, "bold"), justify="right", spacing1=6, spacing3=3)
        text_widget.tag_configure("bullet_list", foreground="#ffffff", font=("Tahoma", 13), justify="right", lmargin1=20, lmargin2=20, spacing1=2, spacing3=2)
        text_widget.tag_configure("numbered_list", foreground="#ffffff", font=("Tahoma", 13), justify="right", lmargin1=20, lmargin2=20, spacing1=2, spacing3=2)
        text_widget.tag_configure("code_block_start", foreground="#888888", font=("Consolas", 10), justify="right")
        text_widget.tag_configure("code_block_text", foreground="#a5f3fc", font=("Consolas", 12), background="#1e1e1e", justify="right", lmargin1=10, lmargin2=10, spacing1=3, spacing3=3)
        text_widget.tag_configure("code_block_end", foreground="#888888", font=("Consolas", 10), justify="right")
        text_widget.tag_configure("typing_text", foreground="#fbbf24", font=("Tahoma", 12, "italic"), justify="right", spacing1=4, spacing3=6)
        text_widget.tag_configure("separator", foreground="#333333", font=("Tahoma", 10), justify="center")

        # Input Container
        input_container = ctk.CTkFrame(self.root, height=70, corner_radius=10, fg_color="#252525")
        input_container.pack(fill="x", side="bottom", padx=10, pady=(0, 10))
        input_container.pack_propagate(False)

        inner = ctk.CTkFrame(input_container, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=5, pady=5)

        self.send_button = ctk.CTkButton(
            inner, text="ارسال", command=self.send_message, width=100, height=45,
            font=ctk.CTkFont(size=13, weight="bold"), fg_color="#2563eb", hover_color="#1d4ed8"
        )
        self.send_button.pack(side="left")

        self.input = ctk.CTkEntry(
            inner, placeholder_text="پیام خود را بنویسید...",
            font=ctk.CTkFont(family="Tahoma", size=13), height=45,
            fg_color="#1a1a1a", border_color="#444444", border_width=1, justify="right"
        )
        self.input.pack(side="right", fill="both", expand=True, padx=(5, 0))
        self.input.bind("<Return>", self.handle_enter)

    # ==================================================
    # Add Message (Bug-Fixed)
    # ==================================================

    def add_message(self, sender, message, is_typing=False):
        """افزودن پیام با پشتیبانی Markdown."""
        try:
            self.chat_box.configure(state="normal")
            text_widget = self.chat_box._textbox

            if sender == "شما":
                sender_tag = "sender_user"
                prefix = "👤 شما:"
            elif sender == "دستیار":
                sender_tag = "sender_assistant"
                prefix = "🤖 دستیار:"
            else:
                sender_tag = "sender_system"
                prefix = "⚙️ سیستم:"

            text_widget.insert("end", "─" * 60 + "\n", "separator")
            text_widget.insert("end", prefix + "\n", sender_tag)

            if is_typing:
                # ⭐ ذخیره index با validation
                try:
                    self.typing_index = text_widget.index("end-1c")
                    text_widget.insert("end", message + "\n\n", "typing_text")
                except tk.TclError:
                    logger.warning("Could not set typing index")
                    text_widget.insert("end", message + "\n\n", "message_text")
            else:
                if sender == "دستیار":
                    try:
                        start_index = text_widget.index("end-1c")
                        self.render_markdown(str(message), text_widget, start_index)
                        text_widget.insert("end", "\n\n")
                    except Exception as error:
                        logger.exception("Markdown render failed, using plain text")
                        text_widget.insert("end", str(message) + "\n\n", "message_text")
                else:
                    text_widget.insert("end", str(message) + "\n\n", "message_text")

            self.chat_box.configure(state="disabled")
            text_widget.see("end")
        except Exception as error:
            logger.exception("add_message failed")

    def remove_typing_indicator(self):
        """حذف پیام 'در حال فکر کردن' با safety check."""
        if self.typing_index is None:
            return

        try:
            self.chat_box.configure(state="normal")
            text_widget = self.chat_box._textbox

            # ⭐ validation: بررسی اینکه index هنوز معتبر است
            end_index = text_widget.index("end")
            if text_widget.compare(self.typing_index, "<", end_index):
                text_widget.delete(self.typing_index, "end")

            self.chat_box.configure(state="disabled")
        except tk.TclError as error:
            logger.warning(f"Could not remove typing indicator: {error}")
        finally:
            self.typing_index = None

    # ==================================================
    # Busy State
    # ==================================================

    def set_busy(self, state):
        self.busy = state
        button_state = "disabled" if state else "normal"
        try:
            self.send_button.configure(state=button_state)
            self.connection_button.configure(state=button_state)
        except tk.TclError:
            pass

    # ==================================================
    # Connection Test
    # ==================================================

    def test_connection(self):
        if self.busy:
            return

        self.set_busy(True)
        self.status.configure(text="● Connecting...", text_color="#f59e0b")

        def worker():
            try:
                result = self.api.test_connection()
                self.result_queue.put(("connection_success", result))
            except Exception as error:
                logger.exception("Connection test failed")
                self.result_queue.put(("connection_failed", str(error)))

        threading.Thread(target=worker, daemon=True).start()

    def connection_success(self, result):
        self.set_busy(False)
        self.status.configure(text="● Connected", text_color="#34d399")
        self.add_message("SYSTEM", "✅ اتصال با موفقیت برقرار شد.\nآماده پاسخ‌گویی به سؤالات شما هستم.")

    def connection_failed(self, error=None):
        self.set_busy(False)
        self.status.configure(text="● Connection failed", text_color="#ef4444")
        messagebox.showerror("API Error", f"اتصال به سرور ناموفق بود.\n\n{error or ''}")

    # ==================================================
    # Send Message
    # ==================================================

    def handle_enter(self, event):
        self.send_message()
        return "break"

    def send_message(self):
        if self.busy:
            return

        question = self.input.get().strip()
        if not question:
            return

        self.set_busy(True)
        self.input.delete(0, "end")

        self.add_message("شما", question)
        self.add_message("دستیار", "⏳ در حال فکر کردن...", is_typing=True)

        self.status.configure(text="● Processing...", text_color="#f59e0b")

        try:
            history = list(self.chat_manager.history)
        except Exception:
            logger.exception("Could not read chat history")
            history = []

        def worker():
            try:
                context, sources = self.retriever.get_context(question)

                if not context:
                    self.result_queue.put(("no_context", None))
                    return

                messages = self.prompt_manager.build_messages(question, history, context)
                answer = self.api.send_message(messages)

                self.result_queue.put((
                    "message_success",
                    {"question": question, "answer": answer, "sources": sources or []}
                ))

            except Exception as error:
                logger.exception("Message processing failed")
                self.result_queue.put(("message_failed", str(error)))

        threading.Thread(target=worker, daemon=True).start()

    # ==================================================
    # Message Handlers
    # ==================================================

    def message_success(self, data):
        self.remove_typing_indicator()

        question = data["question"]
        answer = data["answer"]
        sources = data["sources"]

        try:
            self.chat_manager.save_exchange(question, answer)
        except Exception:
            logger.exception("Failed to save conversation")

        if sources:
            src_text = "\n\n📚 منابع استفاده‌شده:\n"
            for source in sources:
                filename = source.get("filename", "نامشخص")
                chunk_index = source.get("chunk_index", "?")
                score = source.get("score")
                try:
                    score_text = f"{float(score):.2f}" if score is not None else "نامشخص"
                except (ValueError, TypeError):
                    score_text = str(score)
                src_text += f"• {filename}\n  بخش: {chunk_index}\n  امتیاز: {score_text}\n"
            answer = str(answer) + src_text

        self.add_message("دستیار", answer)
        self.set_busy(False)
        self.status.configure(text="● Connected", text_color="#34d399")

    def message_failed(self, error=None):
        self.remove_typing_indicator()
        self.add_message("SYSTEM", f"❌ خطا در دریافت پاسخ.\n\nجزئیات: {error or 'خطای نامشخص'}\nلطفاً دوباره تلاش کنید.")
        self.set_busy(False)
        self.status.configure(text="● Error", text_color="#ef4444")

    def no_context(self):
        self.remove_typing_indicator()
        self.add_message("SYSTEM", "⚠️ هیچ سند مرتبطی در پایگاه دانش پیدا نشد.\n\nبرای پاسخ دقیق‌تر، فایل موردنظر را از بخش «پایگاه دانش» → «افزودن فایل» اضافه کنید.")
        self.set_busy(False)
        self.status.configure(text="● Connected", text_color="#34d399")

    # ==================================================
    # Knowledge & Settings Windows
    # ==================================================

    def open_knowledge_window(self):
        try:
            from gui.knowledge_window import KnowledgeWindow
            KnowledgeWindow(self.root, self.knowledge_manager, self.retriever)
        except Exception:
            logger.exception("Failed to open knowledge window")
            messagebox.showerror("Error", "باز کردن پنجره پایگاه دانش ناموفق بود.")

    def open_settings_window(self):
        try:
            from gui.settings_window import SettingsWindow
            SettingsWindow(self.root)
        except Exception:
            logger.exception("Failed to open settings window")
            messagebox.showerror("Error", "باز کردن پنجره تنظیمات ناموفق بود.")