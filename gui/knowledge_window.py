"""
Modern Knowledge Window - CustomTkinter.
"""
import customtkinter as ctk
from tkinter import filedialog, messagebox
import threading
import logging
from pathlib import Path

logger = logging.getLogger("gapgpt.gui.knowledge")

class KnowledgeWindow:
    def __init__(self, root, knowledge_manager, retriever):
        self.root = root
        self.knowledge_manager = knowledge_manager
        self.retriever = retriever
        self.busy = False

        self.window = ctk.CTkToplevel(root)
        self.window.title("مدیریت پایگاه دانش")
        self.window.geometry("900x600")
        self.window.transient(root)

        self.create_widgets()
        self.refresh_document_list()

    def create_widgets(self):
        # هدر
        header = ctk.CTkFrame(self.window, height=60, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="مدیریت پایگاه دانش",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(side="right", padx=20, pady=15)

        # دکمه‌ها
        btn_frame = ctk.CTkFrame(self.window, height=50, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=10)

        ctk.CTkButton(
            btn_frame,
            text="افزودن فایل",
            command=self.add_file,
            width=120
        ).pack(side="right", padx=5)

        ctk.CTkButton(
            btn_frame,
            text="حذف مورد انتخاب‌شده",
            command=self.delete_selected,
            width=180
        ).pack(side="right", padx=5)

        ctk.CTkButton(
            btn_frame,
            text="بازسازی شاخص",
            command=self.rebuild_index,
            width=120
        ).pack(side="right", padx=5)

        # لیست اسناد
        list_frame = ctk.CTkFrame(self.window)
        list_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # استفاده از Treeview با استایل مدرن
        from tkinter import ttk
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Modern.Treeview",
            background="#2d2d2d",
            foreground="white",
            fieldbackground="#2d2d2d",
            font=("Vazirmatn", 11)
        )
        style.configure(
            "Modern.Treeview.Heading",
            background="#1e1e1e",
            foreground="white",
            font=("Vazirmatn", 11, "bold")
        )

        self.tree = ttk.Treeview(
            list_frame,
            columns=("filename", "extension", "chunks", "size"),
            show="headings",
            style="Modern.Treeview"
        )

        self.tree.heading("filename", text="نام فایل")
        self.tree.heading("extension", text="نوع")
        self.tree.heading("chunks", text="تعداد قطعات")
        self.tree.heading("size", text="اندازه (بایت)")

        self.tree.column("filename", width=400)
        self.tree.column("extension", width=100)
        self.tree.column("chunks", width=120)
        self.tree.column("size", width=120)

        scrollbar = ttk.Scrollbar(
            list_frame,
            orient="vertical",
            command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # وضعیت
        self.status_label = ctk.CTkLabel(
            self.window,
            text="آماده",
            font=ctk.CTkFont(size=12)
        )
        self.status_label.pack(fill="x", padx=10, pady=5)

    def refresh_document_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        documents = self.knowledge_manager.get_document_list()
        for doc in documents:
            self.tree.insert("", "end", values=(
                doc["filename"],
                doc["extension"],
                doc["chunks_count"],
                doc["size"]
            ))

        self.status_label.configure(text=f"تعداد اسناد: {len(documents)}")

    def add_file(self):
        if self.busy:
            return

        filetypes = [
            ("اسناد متنی", "*.txt"),
            ("اسناد PDF", "*.pdf"),
            ("اسناد Word", "*.docx *.doc"),
            ("اسناد Excel", "*.xlsx *.xls"),
            ("همه فایل‌ها", "*.*")
        ]

        file_paths = filedialog.askopenfilenames(
            title="انتخاب فایل",
            filetypes=filetypes
        )

        if not file_paths:
            return

        self.busy = True
        self.status_label.configure(text="در حال پردازش...")

        def worker():
            try:
                for file_path in file_paths:
                    path = Path(file_path)
                    doc = self.knowledge_manager.add_document(path)
                    self.retriever.add_chunks(doc["chunks"])

                self.root.after(0, self.add_success)
            except Exception as e:
                logger.exception("Error adding file")
                self.root.after(0, lambda: self.add_failed(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def add_success(self):
        self.busy = False
        self.refresh_document_list()
        self.status_label.configure(text="فایل با موفقیت اضافه شد. ✅")
        messagebox.showinfo("موفق", "فایل به پایگاه دانش اضافه شد.")

    def add_failed(self, error_msg):
        self.busy = False
        self.status_label.configure(text="خطا در افزودن فایل ❌")
        messagebox.showerror("خطا", f"خطا در افزودن فایل:\n{error_msg}")

    def delete_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("انتخاب نشده", "لطفاً یک مورد را انتخاب کنید.")
            return

        item = self.tree.item(selection[0])
        filename = item["values"][0]

        if not messagebox.askyesno("تأیید حذف", f"آیا می‌خواهید '{filename}' حذف شود؟"):
            return

        documents = self.knowledge_manager.get_document_list()
        doc_id = None
        for doc in documents:
            if doc["filename"] == filename:
                doc_id = doc["id"]
                break

        if doc_id and self.knowledge_manager.remove_document(doc_id):
            all_chunks = self.knowledge_manager.get_all_chunks()
            self.retriever.rebuild_index(all_chunks)
            self.refresh_document_list()
            self.status_label.configure(text="سند حذف شد. ✅")
        else:
            messagebox.showerror("خطا", "خطا در حذف سند.")

    def rebuild_index(self):
        if self.busy:
            return

        if not messagebox.askyesno("تأیید", "آیا می‌خواهید شاخص جستجو بازسازی شود؟"):
            return

        self.busy = True
        self.status_label.configure(text="در حال بازسازی شاخص...")

        def worker():
            try:
                all_chunks = self.knowledge_manager.get_all_chunks()
                self.retriever.rebuild_index(all_chunks)
                self.root.after(0, self.rebuild_success)
            except Exception as e:
                logger.exception("Error rebuilding index")
                self.root.after(0, lambda: self.rebuild_failed(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def rebuild_success(self):
        self.busy = False
        self.status_label.configure(text="شاخص با موفقیت بازسازی شد. ✅")
        messagebox.showinfo("موفق", "شاخص جستجو بازسازی شد.")

    def rebuild_failed(self, error_msg):
        self.busy = False
        self.status_label.configure(text="خطا در بازسازی شاخص ❌")
        messagebox.showerror("خطا", f"خطا در بازسازی شاخص:\n{error_msg}")