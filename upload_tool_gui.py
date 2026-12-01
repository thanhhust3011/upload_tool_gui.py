import os
import re
import logging
import threading
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# ─────────────────────────────────────────────
# LOAD CONFIG
# ─────────────────────────────────────────────
load_dotenv()

THU_MUC_GOC     = Path(__file__).parent
URL_BULK_UPLOAD = "https://business.facebook.com/latest/bulk_upload_composer"
PROFILE_DIR     = THU_MUC_GOC / "playwright_profile"

COOKIE_C_USER = os.getenv("COOKIE_C_USER", "")
COOKIE_XS     = os.getenv("COOKIE_XS", "")
BASE_DIR      = os.getenv("BASE_DIR", "")

# ─────────────────────────────────────────────
# MÀU SẮC & FONT
# ─────────────────────────────────────────────
BG_DARK     = "#0f1117"
BG_PANEL    = "#1a1d27"
BG_INPUT    = "#22263a"
ACCENT      = "#4f8ef7"
ACCENT_DARK = "#2563eb"
SUCCESS     = "#22c55e"
WARNING     = "#f59e0b"
ERROR       = "#ef4444"
TEXT_MAIN   = "#e8eaf6"
TEXT_MUTED  = "#6b7280"
BORDER      = "#2d3148"

FONT_TITLE  = ("Consolas", 18, "bold")
FONT_LABEL  = ("Consolas", 10)
FONT_INPUT  = ("Consolas", 11)
FONT_LOG    = ("Consolas", 9)
FONT_BTN    = ("Consolas", 11, "bold")
FONT_STATUS = ("Consolas", 9)

# ─────────────────────────────────────────────
# LOGIC
# ─────────────────────────────────────────────
def parse_titles_from_txt(txt_path: Path) -> dict:
    title_dict = {}
    if not txt_path.exists():
        return title_dict
    with open(txt_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            match = re.match(r"^(\d+)[:.]\s*(.+)$", line)
            if match:
                title_dict[int(match.group(1))] = match.group(2).strip()
    return title_dict

def extract_number(filename: str) -> int:
    match = re.search(r"\d+", Path(filename).stem)
    return int(match.group()) if match else 9999

def get_upload_tasks(data_folder: Path, txt_path: Path, start_stt: int = 1) -> list:
    if not data_folder.exists():
        data_folder.mkdir(parents=True, exist_ok=True)
    all_titles = parse_titles_from_txt(txt_path)
    video_extensions = {".mp4", ".mov", ".mkv"}
    all_files = sorted(
        [f for f in data_folder.iterdir() if f.suffix.lower() in video_extensions],
        key=lambda f: extract_number(f.name)
    )
    tasks = []
    for video in all_files:
        stt = extract_number(video.name)
        tasks.append({
            "stt": stt,
            "file": video.name,
            "caption": all_titles.get(start_stt + len(tasks), f"Video {start_stt + len(tasks)}")
        })
    return tasks

# ─────────────────────────────────────────────
# GUI APP
# ─────────────────────────────────────────────
class UploadToolApp:
    def __init__(self, root):
        self.root = root
        self.root.title("FB Reels Bulk Upload Tool")
        self.root.configure(bg=BG_DARK)
        self.root.geometry("780x620")
        self.root.resizable(True, True)
        self.root.minsize(680, 500)
        self.is_running = False
        self._build_ui()
        self._setup_logging()

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg=BG_DARK)
        header.pack(fill="x")
        tk.Frame(header, bg=ACCENT, height=3).pack(fill="x")
        title_frame = tk.Frame(header, bg=BG_DARK, padx=24, pady=16)
        title_frame.pack(fill="x")
        tk.Label(title_frame, text="⬡  FB REELS UPLOADER",
                 font=FONT_TITLE, bg=BG_DARK, fg=TEXT_MAIN).pack(side="left")
        tk.Label(title_frame, text="bulk upload tool v2.0",
                 font=FONT_STATUS, bg=BG_DARK, fg=TEXT_MUTED).pack(side="left", padx=12, pady=4)

        # Config panel
        panel = tk.Frame(self.root, bg=BG_PANEL, padx=20, pady=16)
        panel.pack(fill="x", padx=20, pady=(0, 8))

        tk.Label(panel, text="TÊN FOLDER KÊNH", font=FONT_LABEL,
                 bg=BG_PANEL, fg=TEXT_MUTED).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.kenh_var = tk.StringVar()
        kenh_entry = tk.Entry(panel, textvariable=self.kenh_var,
                              font=FONT_INPUT, bg=BG_INPUT, fg=TEXT_MAIN,
                              insertbackground=ACCENT, relief="flat",
                              highlightthickness=1, highlightcolor=ACCENT,
                              highlightbackground=BORDER)
        kenh_entry.grid(row=1, column=0, sticky="ew", ipady=8, padx=(0, 12))
        kenh_entry.insert(0, "haikyuanimes")

        tk.Label(panel, text="BASE DIRECTORY", font=FONT_LABEL,
                 bg=BG_PANEL, fg=TEXT_MUTED).grid(row=0, column=1, sticky="w", pady=(0, 4))
        self.basedir_var = tk.StringVar(value=BASE_DIR or r"D:\Tools\Tool_download_video")
        tk.Entry(panel, textvariable=self.basedir_var,
                 font=FONT_INPUT, bg=BG_INPUT, fg=TEXT_MAIN,
                 insertbackground=ACCENT, relief="flat",
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER).grid(row=1, column=1, sticky="ew", ipady=8)

        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=2)

        # Hàng 2: Start STT
        tk.Label(panel, text="BẮT ĐẦU TỪ STT (mặc định: 1)", font=FONT_LABEL,
                 bg=BG_PANEL, fg=TEXT_MUTED).grid(row=2, column=0, sticky="w", pady=(12, 4))
        self.start_stt_var = tk.StringVar(value="1")
        tk.Entry(panel, textvariable=self.start_stt_var,
                 font=FONT_INPUT, bg=BG_INPUT, fg=TEXT_MAIN,
                 insertbackground=ACCENT, relief="flat", width=10,
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER).grid(row=3, column=0, sticky="w", ipady=8)

        # Cookie row
        cookie_frame = tk.Frame(panel, bg=BG_PANEL)
        cookie_frame.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        tk.Label(cookie_frame, text="C_USER", font=FONT_LABEL,
                 bg=BG_PANEL, fg=TEXT_MUTED).pack(side="left")
        self.cuser_var = tk.StringVar(value=COOKIE_C_USER)
        tk.Entry(cookie_frame, textvariable=self.cuser_var,
                 font=FONT_INPUT, bg=BG_INPUT, fg=TEXT_MAIN,
                 insertbackground=ACCENT, relief="flat", width=22,
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER).pack(side="left", ipady=6, padx=(6, 20))
        tk.Label(cookie_frame, text="XS", font=FONT_LABEL,
                 bg=BG_PANEL, fg=TEXT_MUTED).pack(side="left")
        self.xs_var = tk.StringVar(value=COOKIE_XS)
        tk.Entry(cookie_frame, textvariable=self.xs_var,
                 font=FONT_INPUT, bg=BG_INPUT, fg=TEXT_MAIN,
                 insertbackground=ACCENT, relief="flat",
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER, show="•").pack(side="left", ipady=6,
                                                             padx=(6, 0), fill="x", expand=True)

        # Buttons
        btn_frame = tk.Frame(self.root, bg=BG_DARK, padx=20, pady=4)
        btn_frame.pack(fill="x")
        self.btn_run = tk.Button(btn_frame, text="▶  CHẠY UPLOAD",
                                 font=FONT_BTN, bg=ACCENT, fg="white",
                                 activebackground=ACCENT_DARK, activeforeground="white",
                                 relief="flat", padx=24, pady=10, cursor="hand2",
                                 command=self._start_upload)
        self.btn_run.pack(side="left")
        tk.Button(btn_frame, text="⌫  XÓA LOG",
                  font=FONT_BTN, bg=BG_PANEL, fg=TEXT_MUTED,
                  activebackground=BORDER, activeforeground=TEXT_MAIN,
                  relief="flat", padx=16, pady=10, cursor="hand2",
                  command=self._clear_log).pack(side="left", padx=(8, 0))

        # Progress bar
        prog_frame = tk.Frame(self.root, bg=BG_DARK, padx=20, pady=4)
        prog_frame.pack(fill="x")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Custom.Horizontal.TProgressbar",
                         troughcolor=BG_PANEL, background=ACCENT,
                         bordercolor=BG_PANEL, lightcolor=ACCENT, darkcolor=ACCENT)
        self.progress = ttk.Progressbar(prog_frame, style="Custom.Horizontal.TProgressbar",
                                         mode="determinate", length=400)
        self.progress.pack(fill="x")
        self.status_var = tk.StringVar(value="Sẵn sàng...")
        tk.Label(prog_frame, textvariable=self.status_var,
                 font=FONT_STATUS, bg=BG_DARK, fg=TEXT_MUTED).pack(anchor="w", pady=(4, 0))

        # Log box
        tk.Label(self.root, text="LOG", font=FONT_LABEL,
                 bg=BG_DARK, fg=TEXT_MUTED).pack(anchor="w", padx=20)
        log_frame = tk.Frame(self.root, bg=BG_DARK, padx=20, pady=4)
        log_frame.pack(fill="both", expand=True)
        self.log_box = scrolledtext.ScrolledText(
            log_frame, font=FONT_LOG, bg=BG_PANEL, fg=TEXT_MAIN,
            insertbackground=ACCENT, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
            state="disabled", wrap="word")
        self.log_box.pack(fill="both", expand=True)
        self.log_box.tag_config("INFO",    foreground=TEXT_MAIN)
        self.log_box.tag_config("SUCCESS", foreground=SUCCESS)
        self.log_box.tag_config("WARNING", foreground=WARNING)
        self.log_box.tag_config("ERROR",   foreground=ERROR)
        self.log_box.tag_config("ACCENT",  foreground=ACCENT)

    def _setup_logging(self):
        handler = GUILogHandler(self._append_log)
        handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))
        logging.getLogger().addHandler(handler)
        logging.getLogger().setLevel(logging.INFO)

    def _append_log(self, message: str, level: str = "INFO"):
        self.log_box.configure(state="normal")
        tag = level if level in ("SUCCESS", "WARNING", "ERROR", "ACCENT") else "INFO"
        self.log_box.insert("end", message + "\n", tag)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _clear_log(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def _set_status(self, text: str):
        self.status_var.set(text)
        self.root.update_idletasks()

    def _start_upload(self):
        if self.is_running:
            return
        ten_kenh = self.kenh_var.get().strip()
        base_dir = self.basedir_var.get().strip()
        c_user   = self.cuser_var.get().strip()
        xs       = self.xs_var.get().strip()
        if not ten_kenh:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập tên folder kênh.")
            return
        if not base_dir:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập Base Directory.")
            return
        try:
            start_stt = int(self.start_stt_var.get().strip())
        except ValueError:
            messagebox.showwarning("Lỗi", "STT phải là số nguyên (ví dụ: 51)")
            return

        self.is_running = True
        self.btn_run.configure(state="disabled", text="⏳  ĐANG CHẠY...", bg=BORDER)
        self.progress["value"] = 0
        threading.Thread(target=self._run_upload_thread,
                         args=(ten_kenh, base_dir, c_user, xs, start_stt),
                         daemon=True).start()

    def _run_upload_thread(self, ten_kenh, base_dir, c_user, xs, start_stt=1):
        try:
            data_folder = Path(base_dir) / ten_kenh
            txt_path    = data_folder / "tieude_video.txt"
            self._append_log(f"📁 Thư mục  : {data_folder}", "ACCENT")
            self._append_log(f"📄 Tiêu đề : {txt_path}", "ACCENT")
            tasks = get_upload_tasks(data_folder, txt_path, start_stt)
            if not tasks:
                self._append_log("⚠️  Không tìm thấy video nào.", "WARNING")
                return
            self._append_log(f"📹 Tìm thấy {len(tasks)} video.", "SUCCESS")
            self._set_status(f"Đang xử lý 0/{len(tasks)} video...")

            self._confirm_event  = threading.Event()
            self._confirm_result = False

            with sync_playwright() as p:
                self._append_log("🌐 Khởi động trình duyệt...", "INFO")
                context = p.chromium.launch_persistent_context(
                    user_data_dir=str(PROFILE_DIR),
                    headless=False, no_viewport=True,
                    args=["--start-maximized"],
                    timezone_id="Asia/Ho_Chi_Minh", locale="vi-VN",
                )
                if c_user and xs:
                    context.add_cookies([
                        {"name": "c_user", "value": c_user, "domain": ".facebook.com", "path": "/"},
                        {"name": "xs",     "value": xs,     "domain": ".facebook.com", "path": "/"},
                    ])
                    self._append_log("🍪 Cookie đã set.", "INFO")

                page = context.new_page()
                page.goto(URL_BULK_UPLOAD, wait_until="load", timeout=90_000)
                self._append_log("✅ Trang đã mở. Chờ video load xong...", "SUCCESS")
                self._set_status("⏳ Bấm nút XÁC NHẬN trong cửa sổ popup...")

                self.root.after(0, self._show_confirm_popup)
                self._confirm_event.wait()

                if self._confirm_result:
                    self._fill_captions(tasks, context, page)
                    self._append_log("⏳ Trình duyệt vẫn mở — lên lịch xong thì tự đóng nhé!", "ACCENT")
                    self._set_status("⏳ Đang chờ bạn đóng trình duyệt...")
                    try:
                        page.wait_for_event("close", timeout=0)
                    except Exception:
                        pass
                else:
                    self._append_log("⛔ Người dùng huỷ.", "WARNING")
                    context.close()

        except Exception as e:
            self._append_log(f"❌ Lỗi: {e}", "ERROR")
        finally:
            self._finish_upload()

    def _show_confirm_popup(self):
        result = messagebox.askokcancel(
            "Xác nhận",
            "Trang Facebook đã mở.\n\nSau khi video đã load xong trên web,\nbấm OK để bắt đầu điền caption."
        )
        self._confirm_result = result
        self._confirm_event.set()

    def _fill_captions(self, tasks, context, page):
        try:
            desc_boxes = page.locator("div[role='textbox'], textarea")
            total_boxes = desc_boxes.count()
            self._append_log(f"🔍 Tìm thấy {total_boxes} ô caption.", "INFO")

            success = 0
            failed  = 0
            total   = len(tasks)

            for i, task in enumerate(tasks):
                self.progress["value"] = int((i / total) * 100)
                self._set_status(f"Đang điền {i+1}/{total} — STT {task['stt']}")
                if i >= total_boxes:
                    self._append_log(f"⚠️  [{i+1:>3}] STT {task['stt']:>4}: Không có ô caption", "WARNING")
                    failed += 1
                    continue
                try:
                    box = desc_boxes.nth(i)
                    box.scroll_into_view_if_needed()
                    box.click()
                    box.fill(task["caption"])
                    self._append_log(f"✅ [{i+1:>3}/{total}] STT {task['stt']:>4}: {task['caption'][:55]}", "SUCCESS")
                    success += 1
                except Exception as e:
                    self._append_log(f"❌ [{i+1:>3}/{total}] STT {task['stt']:>4}: {e}", "ERROR")
                    failed += 1 

            self.progress["value"] = 100
            self._append_log(f"\n📊 Kết quả: ✅ {success} thành công  |  ❌ {failed} lỗi", "ACCENT")
            self._set_status(f"Hoàn tất! ✅ {success} thành công  ❌ {failed} lỗi")
            self.root.after(0, lambda: messagebox.showinfo(
                "Hoàn tất",
                f"Điền caption xong!\n\n✅ Thành công: {success}\n❌ Lỗi: {failed}\n\n👉 Trình duyệt vẫn mở — lên lịch xong thì tự đóng nhé!"
            ))
        except Exception as e:
            self._append_log(f"❌ Lỗi nghiêm trọng: {e}", "ERROR")
        finally:
            self._finish_upload()

    def _finish_upload(self):
        self.is_running = False
        self.root.after(0, lambda: self.btn_run.configure(
            state="normal", text="▶  CHẠY UPLOAD", bg=ACCENT
        ))

# ─────────────────────────────────────────────
# CUSTOM LOG HANDLER
# ─────────────────────────────────────────────
class GUILogHandler(logging.Handler):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def emit(self, record):
        msg   = self.format(record)
        level = record.levelname
        tag   = "SUCCESS" if level == "INFO" and "✅" in msg else \
                "ERROR"   if level in ("ERROR", "CRITICAL") else \
                "WARNING" if level == "WARNING" else "INFO"
        self.callback(msg, tag)

# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app  = UploadToolApp(root)
    root.mainloop()