"""
Modern Settings Window - CustomTkinter.
"""
import customtkinter as ctk
from tkinter import messagebox
import logging
from pathlib import Path

logger = logging.getLogger("gapgpt.gui.settings")

class SettingsWindow:
    def __init__(self, root):
        self.root = root
        self.config = __import__("config")

        self.window = ctk.CTkToplevel(root)
        self.window.title("تنظیمات")
        self.window.geometry("700x500")
        self.window.transient(root)

        self.create_widgets()

    def create_widgets(self):
        # هدر
        header = ctk.CTkFrame(self.window, height=60, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="تنظیمات",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(side="right", padx=20, pady=15)

        # فرم تنظیمات
        form_frame = ctk.CTkFrame(self.window)
        form_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # API Key
        ctk.CTkLabel(
            form_frame,
            text="کلید API:",
            font=ctk.CTkFont(size=13)
        ).pack(anchor="e", pady=(15, 5))
        self.api_key_var = ctk.StringVar(value=self.config.API_KEY)
        ctk.CTkEntry(
            form_frame,
            textvariable=self.api_key_var,
            width=500,
            height=35
        ).pack(fill="x", pady=(0, 15))

        # Base URL
        ctk.CTkLabel(
            form_frame,
            text="آدرس API:",
            font=ctk.CTkFont(size=13)
        ).pack(anchor="e", pady=(10, 5))
        self.base_url_var = ctk.StringVar(value=self.config.BASE_URL)
        ctk.CTkEntry(
            form_frame,
            textvariable=self.base_url_var,
            width=500,
            height=35
        ).pack(fill="x", pady=(0, 15))

        # Model
        ctk.CTkLabel(
            form_frame,
            text="مدل:",
            font=ctk.CTkFont(size=13)
        ).pack(anchor="e", pady=(10, 5))
        self.model_var = ctk.StringVar(value=self.config.MODEL)
        ctk.CTkEntry(
            form_frame,
            textvariable=self.model_var,
            width=500,
            height=35
        ).pack(fill="x", pady=(0, 15))

        # Chunk Size
        ctk.CTkLabel(
            form_frame,
            text="اندازه قطعه (کاراکتر):",
            font=ctk.CTkFont(size=13)
        ).pack(anchor="e", pady=(10, 5))
        self.chunk_size_var = ctk.StringVar(value="400")
        ctk.CTkEntry(
            form_frame,
            textvariable=self.chunk_size_var,
            width=500,
            height=35
        ).pack(fill="x", pady=(0, 15))

        # Top K
        ctk.CTkLabel(
            form_frame,
            text="تعداد نتایج جستجو:",
            font=ctk.CTkFont(size=13)
        ).pack(anchor="e", pady=(10, 5))
        self.top_k_var = ctk.StringVar(value="5")
        ctk.CTkEntry(
            form_frame,
            textvariable=self.top_k_var,
            width=500,
            height=35
        ).pack(fill="x", pady=(0, 15))

        # دکمه ذخیره
        btn_frame = ctk.CTkFrame(self.window, height=60, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=10)

        ctk.CTkButton(
            btn_frame,
            text="ذخیره تنظیمات",
            command=self.save_settings,
            width=150,
            height=40
        ).pack(side="right")

    def save_settings(self):
        try:
            self.config.API_KEY = self.api_key_var.get()
            self.config.BASE_URL = self.base_url_var.get()
            self.config.MODEL = self.model_var.get()
            self.config.CHUNK_SIZE = int(self.chunk_size_var.get())
            self.config.TOP_K = int(self.top_k_var.get())

            # ذخیره در .env
            env_content = f"""GAPGPT_API_KEY={self.config.API_KEY}
GAPGPT_BASE_URL={self.config.BASE_URL}
GAPGPT_MODEL={self.config.MODEL}
"""
            (Path(__file__).parent.parent / ".env").write_text(
                env_content, encoding="utf-8"
            )

            messagebox.showinfo("موفق", "تنظیمات با موفقیت ذخیره شد.")
            self.window.destroy()
        except Exception as e:
            logger.exception("Error saving settings")
            messagebox.showerror("خطا", f"خطا در ذخیره تنظیمات:\n{str(e)}")