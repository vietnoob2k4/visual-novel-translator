import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from .core import (ClipboardBuffer, LANGUAGES, MAX_TEXT, PROVIDERS, Settings,
                   TranslationError, TranslationWorker, clean_text)
from .storage import load_preferences, save_preferences


BG = "#111827"
PANEL = "#1f2937"
FG = "#e5e7eb"
MUTED = "#9ca3af"
ACCENT = "#67e8f9"

HELP = """KẾT NỐI GAME BẰNG TEXTRACTOR (WINDOWS)

1. Tải Textractor từ https://github.com/Artikash/Textractor/releases
   Giải nén, chọn Textractor x86 cho game 32-bit hoặc x64 cho game 64-bit.
2. Mở game. Trong tab Cấu hình, chọn Textractor.exe rồi bấm Mở Textractor.
   Có thể nhập PID của game để Textractor thử gắn tự động, hoặc dùng Attach
   to game trong cửa sổ Textractor và chọn tiến trình của game.
3. Cho game hiện một câu thoại. Chọn luồng chứa đầy đủ câu tiếng Nhật trong
   Textractor. Nếu game cần hook code riêng, thêm code trong Textractor.
4. Trong Extensions của Textractor, bật Copy to Clipboard. Đặt nó sau các
   extension lọc chữ và trước extension dịch (hoặc tắt extension dịch khác).
   Kiểm tra clipboard nhận được câu Nhật đúng từ luồng đã chọn.
5. Cấu hình dịch vụ dịch tại đây, bấm Áp dụng. Vào tab Bản dịch, bấm
   Bắt đầu nhận hook, rồi chuyển sang câu thoại tiếp theo trong game.
6. Bật Cửa sổ nổi để đọc bản dịch trên game. Nên dùng chế độ cửa sổ hoặc
   borderless; cửa sổ nổi có thể không hiện trên fullscreen độc quyền.

Ứng dụng này dùng Textractor làm bộ hook, nhận chữ qua clipboard hệ thống.
Nó không tự chèn DLL hay tự tìm hook code. Mức hỗ trợ game tùy Textractor.
Khi bật nhận hook, mọi nội dung clipboard phù hợp bộ lọc có thể được gửi
đến dịch vụ bạn chọn. Dừng nhận hook khi sao chép nội dung riêng tư.

DỊCH CỤC BỘ VỚI OLLAMA

• Cài Ollama: https://ollama.com
• Tải model, ví dụ: ollama pull qwen2.5:7b
• Bảo đảm Ollama đang chạy (ollama serve nếu chưa chạy).
• Chọn Ollama / API tương thích, URL http://localhost:11434/v1,
  model qwen2.5:7b, để trống API key. Model và tốc độ tùy phần cứng.
• Với API tương thích khác, nhập URL gốc kết thúc bằng /v1, model và key
  do nhà cung cấp cấp. Ứng dụng gọi /chat/completions.

DỊCH QUA DỊCH VỤ

• LibreTranslate: nhập URL gốc của máy chủ, không thêm /translate.
  Máy chủ phải có cặp ngôn ngữ ja → vi hoặc ja → en; kiểm tra /languages.
  Một số máy chủ cần API key hoặc không cài đủ gói ngôn ngữ.
• Google Cloud Translation: bật Cloud Translation API trong dự án Google
  Cloud, nhập API key được phép dùng API này. Có thể phát sinh phí.
• URL từ xa phải dùng HTTPS. Chỉ máy cục bộ được phép dùng HTTP.

MẸO SỬ DỤNG

• Ctrl+Enter: dịch văn bản nhập tay. F8: bắt đầu/dừng nhận hook khi ứng dụng
  có focus (không phải phím tắt toàn hệ thống).
• Chỉ nhận chữ Nhật: lọc ký tự kana/kanji, có thể nhận cả văn bản tiếng Trung.
• Chờ ổn định: tránh dịch từng ký tự khi game đang chạy hiệu ứng chữ.
  Nếu thiếu câu, giảm thời gian này hoặc tăng Flush delay trong Textractor.
• Chỉ câu mới nhất trong hàng chờ được giữ; một yêu cầu đang chạy có thể
  mất tối đa 60 giây. Kết quả cũ sẽ không ghi đè câu hiện tại.
• Lịch sử giữ tối đa 200 bản dịch thành công trong phiên. Xuất JSON nếu muốn
  lưu lại; key và lịch sử không được tự động lưu xuống đĩa.
• Cần dịch vụ dịch thật để có bản dịch; ứng dụng không kèm model hoặc key.
"""


class Overlay(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.title("VN Translator • Bản dịch nổi")
        self.geometry("820x260+100+450")
        self.minsize(400, 180)
        self.configure(bg=BG)
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", self.withdraw)
        toolbar = ttk.Frame(self, padding=8)
        toolbar.pack(fill="x")
        self.pinned = tk.BooleanVar(value=True)
        ttk.Checkbutton(toolbar, text="Luôn trên cùng", variable=self.pinned,
                        command=lambda: self.attributes("-topmost", self.pinned.get())).pack(side="left")
        ttk.Label(toolbar, text="Cỡ chữ").pack(side="left", padx=(16, 4))
        self.size = tk.IntVar(value=22)
        ttk.Spinbox(toolbar, from_=14, to=44, width=4, textvariable=self.size,
                    command=self.update_font).pack(side="left")
        self.size.trace_add("write", lambda *_: self.update_font())
        ttk.Label(toolbar, text="Độ rõ").pack(side="left", padx=(16, 4))
        ttk.Scale(toolbar, from_=0.45, to=1, value=0.94,
                  command=lambda value: self.attributes("-alpha", float(value))).pack(side="left", fill="x", expand=True)
        self.show_source = tk.BooleanVar(value=True)
        ttk.Checkbutton(toolbar, text="Hiện câu Nhật", variable=self.show_source,
                        command=self.refresh).pack(side="right", padx=8)
        self.text = ScrolledText(self, wrap="word", bg=BG, fg=FG, relief="flat", padx=16, pady=12,
                                 font=("Segoe UI", 22), state="disabled")
        self.text.pack(fill="both", expand=True)
        self.source = ""
        self.translation = "Bản dịch sẽ xuất hiện ở đây."
        self.refresh()

    def update_font(self):
        try:
            size = max(14, min(44, self.size.get()))
            if hasattr(self, "text"):
                self.text.configure(font=("Segoe UI", size))
        except (tk.TclError, ValueError):
            pass

    def refresh(self):
        content = (self.source + "\n\n" if self.show_source.get() and self.source else "") + self.translation
        replace_text(self.text, content)

    def display(self, source, translation):
        self.source, self.translation = source, translation
        self.refresh()


def replace_text(widget, text):
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text)
    widget.configure(state="disabled")


class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("VN Translator • Nhật → Việt / Anh")
        self.geometry("1040x820")
        self.minsize(920, 700)
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._style()
        preferences = load_preferences()
        provider = preferences.get("provider", PROVIDERS[0])
        if provider not in PROVIDERS:
            provider = PROVIDERS[0]
        target = preferences.get("target", "vi")
        self.settings = Settings(provider=provider, endpoint=str(preferences.get("endpoint", "http://localhost:11434/v1")),
                                 model=str(preferences.get("model", "qwen2.5:7b")), target=target if target in ("vi", "en") else "vi")
        self.worker = TranslationWorker()
        self.listening = False
        self.buffer = ClipboardBuffer()
        self.history = []
        self.overlay = None
        self.textractor = tk.StringVar(value=str(preferences.get("textractor", "")))
        self.language = tk.StringVar(value=next(k for k, v in LANGUAGES.items() if v == self.settings.target))
        self.status = tk.StringVar(value="Chưa nhận hook • Cấu hình dịch vụ trước khi bắt đầu")
        self._build()
        self.bind("<Control-Return>", lambda event: self.translate_manual())
        self.bind("<F8>", lambda event: self.toggle_listening())
        self.after(150, self.tick)

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(18, 10), background=PANEL)
        style.map("TNotebook.Tab", background=[("selected", "#164e63")])
        style.configure("TButton", background="#374151", padding=(12, 8))
        style.map("TButton", background=[("active", "#155e75")])
        style.configure("Accent.TButton", background="#155e75", foreground="white")
        style.configure("TEntry", fieldbackground=PANEL, foreground=FG, insertcolor=FG)
        style.configure("TCombobox", fieldbackground=PANEL, foreground=FG, arrowcolor=ACCENT)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)])
        style.configure("TSpinbox", fieldbackground=PANEL, foreground=FG, arrowcolor=ACCENT)
        style.configure("TCheckbutton", background=BG)
        style.map("TCheckbutton", background=[("active", BG)])
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Title.TLabel", foreground=ACCENT, font=("Segoe UI", 23, "bold"))

    def _build(self):
        header = ttk.Frame(self, padding=(24, 18))
        header.pack(fill="x")
        ttk.Label(header, text="VN Translator", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text="Đọc câu chuyện theo ngôn ngữ của bạn • Hook qua Textractor", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=20)
        self.reader = ttk.Frame(self.tabs, padding=16)
        self.config = ttk.Frame(self.tabs, padding=16)
        self.log_tab = ttk.Frame(self.tabs, padding=16)
        self.help_tab = ttk.Frame(self.tabs, padding=16)
        for frame, name in ((self.reader, "Bản dịch"), (self.config, "Cấu hình"), (self.log_tab, "Lịch sử"), (self.help_tab, "Hướng dẫn")):
            self.tabs.add(frame, text=name)
        self._reader()
        self._config()
        controls = ttk.Frame(self.log_tab)
        controls.pack(fill="x", pady=(0, 10))
        ttk.Label(controls, text="Tối đa 200 bản dịch trong phiên", style="Muted.TLabel").pack(side="left")
        ttk.Button(controls, text="Xuất JSON", command=self.export_history).pack(side="right")
        ttk.Button(controls, text="Xóa lịch sử", command=self.clear_history).pack(side="right", padx=8)
        self.log = self.textbox(self.log_tab, height=12)
        self.log.configure(state="disabled")
        help_text = self.textbox(self.help_tab, height=18)
        replace_text(help_text, HELP)
        ttk.Label(self, textvariable=self.status, wraplength=980, padding=(24, 12), foreground=ACCENT).pack(fill="x")

    @staticmethod
    def textbox(parent, height=6, font_size=12):
        widget = ScrolledText(parent, height=height, wrap="word", bg=PANEL, fg=FG, insertbackground=FG,
                              font=("Segoe UI", font_size), relief="flat", padx=12, pady=10)
        widget.pack(fill="both", expand=True, pady=(6, 12))
        return widget

    def _reader(self):
        bar = ttk.Frame(self.reader)
        bar.pack(fill="x", pady=(0, 10))
        self.listen_button = ttk.Button(bar, text="▶ Bắt đầu nhận hook", style="Accent.TButton", command=self.toggle_listening)
        self.listen_button.pack(side="left")
        ttk.Label(bar, text="Nhật →").pack(side="left", padx=(18, 6))
        language = ttk.Combobox(bar, values=list(LANGUAGES), textvariable=self.language, width=12, state="readonly")
        language.pack(side="left")
        language.bind("<<ComboboxSelected>>", self.change_language)
        ttk.Button(bar, text="Cửa sổ nổi ↗", command=self.show_overlay).pack(side="right")
        filters = ttk.Frame(self.reader)
        filters.pack(fill="x", pady=(0, 8))
        self.jp_only = tk.BooleanVar(value=True)
        ttk.Checkbutton(filters, text="Chỉ nhận chữ Nhật", variable=self.jp_only).pack(side="left")
        ttk.Label(filters, text="Chờ ổn định (ms)").pack(side="left", padx=(20, 6))
        self.delay = tk.StringVar(value="550")
        ttk.Spinbox(filters, from_=150, to=3000, increment=50, textvariable=self.delay, width=6).pack(side="left")
        ttk.Label(self.reader, text="TIẾNG NHẬT • nhập tay hoặc nhận từ hook", foreground=MUTED).pack(anchor="w")
        self.source = self.textbox(self.reader, height=4, font_size=14)
        manual = ttk.Frame(self.reader)
        manual.pack(fill="x", pady=(0, 12))
        ttk.Button(manual, text="Dịch ngay  Ctrl+Enter", command=self.translate_manual).pack(side="left")
        ttk.Button(manual, text="Chèn câu thử", command=self.insert_sample).pack(side="left", padx=8)
        ttk.Label(self.reader, text="BẢN DỊCH", foreground=ACCENT).pack(anchor="w")
        self.output = self.textbox(self.reader, height=5, font_size=18)
        replace_text(self.output, "Chọn dịch vụ trong Cấu hình, rồi nhập câu Nhật hoặc kết nối Textractor.")

    def _config(self):
        self.provider = tk.StringVar(value=self.settings.provider)
        self.endpoint = tk.StringVar(value=self.settings.endpoint)
        self.model = tk.StringVar(value=self.settings.model)
        self.api_key = tk.StringVar(value=os.environ.get("VN_TRANSLATOR_API_KEY", ""))
        self.pid = tk.StringVar()
        self.config.columnconfigure(1, weight=1)
        ttk.Label(self.config, text="DỊCH VỤ DỊCH", foreground=ACCENT).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))
        for row, label in ((1, "Dịch vụ"), (2, "URL gốc API"), (3, "Model"), (4, "API key")):
            ttk.Label(self.config, text=label).grid(row=row, column=0, sticky="w", padx=(0, 18), pady=7)
        provider = ttk.Combobox(self.config, values=PROVIDERS, textvariable=self.provider, state="readonly")
        provider.grid(row=1, column=1, columnspan=2, sticky="ew")
        provider.bind("<<ComboboxSelected>>", self.provider_changed)
        self.endpoint_entry = ttk.Entry(self.config, textvariable=self.endpoint)
        self.endpoint_entry.grid(row=2, column=1, columnspan=2, sticky="ew")
        self.model_entry = ttk.Entry(self.config, textvariable=self.model)
        self.model_entry.grid(row=3, column=1, columnspan=2, sticky="ew")
        ttk.Entry(self.config, textvariable=self.api_key, show="•").grid(row=4, column=1, columnspan=2, sticky="ew")
        ttk.Label(self.config, text="Key chỉ giữ trong phiên. Có thể đặt biến môi trường VN_TRANSLATOR_API_KEY.",
                  style="Muted.TLabel", wraplength=650).grid(row=5, column=1, columnspan=2, sticky="w", pady=6)
        self.provider_hint = tk.StringVar()
        ttk.Label(self.config, textvariable=self.provider_hint, style="Muted.TLabel", wraplength=680).grid(row=6, column=1, columnspan=2, sticky="w", pady=6)
        ttk.Button(self.config, text="Áp dụng và lưu cấu hình", style="Accent.TButton", command=self.apply_settings).grid(row=7, column=1, sticky="w", pady=10)
        ttk.Separator(self.config).grid(row=8, column=0, columnspan=3, sticky="ew", pady=18)
        ttk.Label(self.config, text="KẾT NỐI TEXTRACTOR • WINDOWS", foreground=ACCENT).grid(row=9, column=0, columnspan=3, sticky="w", pady=(0, 10))
        ttk.Label(self.config, text="Textractor.exe").grid(row=10, column=0, sticky="w", padx=(0, 18))
        ttk.Entry(self.config, textvariable=self.textractor).grid(row=10, column=1, sticky="ew")
        ttk.Button(self.config, text="Chọn tệp…", command=self.choose_textractor).grid(row=10, column=2, padx=(8, 0))
        ttk.Label(self.config, text="PID game (tùy chọn)").grid(row=11, column=0, sticky="w", pady=10)
        ttk.Entry(self.config, textvariable=self.pid, width=16).grid(row=11, column=1, sticky="w")
        ttk.Button(self.config, text="Mở Textractor", command=self.launch_textractor).grid(row=12, column=1, sticky="w", pady=8)
        ttk.Label(self.config, text="Sau khi Attach: chọn luồng câu thoại và bật extension Copy to Clipboard trong Textractor.\nXem tab Hướng dẫn để thiết lập lần đầu.",
                  style="Muted.TLabel", wraplength=680).grid(row=13, column=0, columnspan=3, sticky="w", pady=12)
        self.update_provider_fields()

    def provider_changed(self, _event=None):
        defaults = {PROVIDERS[0]: "http://localhost:11434/v1", PROVIDERS[1]: "http://localhost:5000", PROVIDERS[2]: "https://translation.googleapis.com"}
        self.endpoint.set(defaults[self.provider.get()])
        # Never carry a provider's credential into a newly selected service.
        self.api_key.set("")
        self.update_provider_fields()

    def update_provider_fields(self):
        provider = self.provider.get()
        self.endpoint_entry.configure(state="disabled" if provider == PROVIDERS[2] else "normal")
        self.model_entry.configure(state="normal" if provider == PROVIDERS[0] else "disabled")
        hints = {
            PROVIDERS[0]: "Ollama: cần cài và chạy model trước. URL kết thúc bằng /v1. Không cần key cho Ollama cục bộ.",
            PROVIDERS[1]: "URL không có /translate. Máy chủ phải cài cặp ngôn ngữ Nhật → Việt / Anh.",
            PROVIDERS[2]: "Cần bật Cloud Translation API và key hợp lệ. Dịch vụ có thể tính phí; URL được cố định.",
        }
        self.provider_hint.set(hints[provider])

    def read_settings(self):
        settings = Settings(provider=self.provider.get(), endpoint=self.endpoint.get().strip().rstrip("/"),
                            model=self.model.get().strip(), api_key=self.api_key.get().strip(), target=LANGUAGES[self.language.get()])
        settings.validate()
        return settings

    def apply_settings(self):
        try:
            self.settings = self.read_settings()
            self.worker.invalidate()
            self.clear_waiting("Đã đổi cấu hình. Bấm Dịch ngay hoặc chờ câu thoại mới.")
            save_preferences(self.settings, self.textractor.get())
            self.status.set("Đã áp dụng cấu hình • Key không được lưu • Có thể dịch thử ở tab Bản dịch")
        except (TranslationError, OSError) as exc:
            messagebox.showerror("Không lưu được cấu hình", str(exc), parent=self)

    def change_language(self, _event=None):
        self.worker.invalidate()
        replace_text(self.output, "Đã đổi ngôn ngữ. Bấm Dịch ngay hoặc chuyển sang câu thoại tiếp theo.")
        if self.overlay:
            self.overlay.display("", "Đã đổi ngôn ngữ. Đang chờ câu thoại.")
        self.status.set(f"Ngôn ngữ đích: {self.language.get()}")

    def read_clipboard(self):
        try:
            return self.clipboard_get()
        except tk.TclError:
            return None

    def toggle_listening(self):
        if self.listening:
            self.listening = False
            self.worker.invalidate()
            self.clear_waiting("Đã dừng nhận hook. Bấm Dịch ngay để dịch câu hiện tại.")
            self.listen_button.configure(text="▶ Bắt đầu nhận hook")
            self.status.set("Đã dừng nhận hook")
            return
        try:
            self.settings = self.read_settings()
            delay = int(self.delay.get())
            if not 150 <= delay <= 3000:
                raise ValueError()
        except TranslationError as exc:
            messagebox.showerror("Kiểm tra cấu hình", str(exc), parent=self)
            return
        except ValueError:
            messagebox.showerror("Thời gian chờ", "Nhập thời gian từ 150 đến 3000 ms.", parent=self)
            return
        self.buffer = ClipboardBuffer(initial=self.read_clipboard() or "", delay=delay / 1000)
        self.listening = True
        self.listen_button.configure(text="■ Dừng nhận hook")
        self.status.set("Đang nhận clipboard từ hook • Chuyển sang câu thoại mới trong game")

    def clear_waiting(self, message):
        if self.output.get("1.0", "end").strip() == "Đang dịch…":
            replace_text(self.output, message)
            if self.overlay:
                self.overlay.display("", message)

    def insert_sample(self):
        self.source.delete("1.0", "end")
        self.source.insert("1.0", "「おはよう。今日は一緒に学校へ行こう。」")

    def translate_manual(self):
        self.submit(self.source.get("1.0", "end"))

    def submit(self, text):
        try:
            settings = self.read_settings()
            text = clean_text(text)
            if not text:
                raise TranslationError("Hãy nhập một câu tiếng Nhật hoặc chờ hook gửi chữ.")
            if len(text) > MAX_TEXT:
                raise TranslationError(f"Văn bản vượt quá {MAX_TEXT} ký tự. Chọn một câu thoại ngắn hơn.")
            self.settings = settings
            self.worker.submit(text, settings)
            replace_text(self.output, "Đang dịch…")
            if self.overlay:
                self.overlay.display(text, "Đang dịch…")
            self.status.set(f"Đang dịch sang {self.language.get()} • {settings.provider}")
        except TranslationError as exc:
            self.worker.invalidate()
            self.status.set(str(exc))
            replace_text(self.output, str(exc))
            if self.overlay:
                self.overlay.display("", str(exc))

    def tick(self):
        if self.listening:
            raw = self.read_clipboard()
            if raw is not None:
                text = self.buffer.observe(raw, time.monotonic(), self.jp_only.get())
                if text is not None:
                    self.source.delete("1.0", "end")
                    self.source.insert("1.0", text)
                    self.submit(text)
        while True:
            try:
                job, result, error = self.worker.results.get_nowait()
            except queue.Empty:
                break
            if job.revision != self.worker.revision:
                continue
            if error:
                replace_text(self.output, error)
                self.status.set("Dịch thất bại • Có thể bấm Dịch ngay để thử lại")
                if self.overlay:
                    self.overlay.display(job.text, error)
                continue
            replace_text(self.output, result)
            self.status.set("Đã dịch • Đang nhận hook" if self.listening else "Đã dịch xong")
            if self.overlay:
                self.overlay.display(job.text, result)
            self.history.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "source": job.text,
                                 "target": job.settings.target, "translation": result})
            self.history = self.history[-200:]
            self.render_history()
        self.after(150, self.tick)

    def show_overlay(self):
        if self.overlay is None or not self.overlay.winfo_exists():
            self.overlay = Overlay(self)
            self.overlay.display(self.source.get("1.0", "end").strip(), self.output.get("1.0", "end").strip())
        self.overlay.deiconify()
        self.overlay.lift()

    def render_history(self):
        replace_text(self.log, "\n\n────────────────────\n\n".join(
            f"{entry['time']}  •  ja → {entry['target']}\n{entry['source']}\n\n{entry['translation']}"
            for entry in reversed(self.history)))

    def clear_history(self):
        self.history.clear()
        self.render_history()

    def export_history(self):
        if not self.history:
            messagebox.showinfo("Lịch sử", "Chưa có bản dịch để xuất.", parent=self)
            return
        destination = filedialog.asksaveasfilename(parent=self, defaultextension=".json", initialfile="history-translations.json", filetypes=[("JSON", "*.json")])
        if destination:
            try:
                Path(destination).write_text(json.dumps(self.history, ensure_ascii=False, indent=2), encoding="utf-8")
                self.status.set("Đã xuất lịch sử bản dịch")
            except OSError as exc:
                messagebox.showerror("Không xuất được lịch sử", str(exc), parent=self)

    def choose_textractor(self):
        path = filedialog.askopenfilename(parent=self, title="Chọn Textractor.exe", filetypes=[("Textractor", "*.exe"), ("Tất cả", "*")])
        if path:
            self.textractor.set(path)

    def launch_textractor(self):
        if sys.platform != "win32":
            messagebox.showinfo("Hook trên Windows", "Textractor chạy trên Windows. Bạn vẫn có thể nhập tay hoặc nhận clipboard từ công cụ khác.", parent=self)
            return
        executable = Path(self.textractor.get())
        if not executable.is_file() or executable.suffix.lower() != ".exe":
            messagebox.showerror("Chưa chọn Textractor", "Hãy chọn tệp Textractor.exe.", parent=self)
            return
        args = [str(executable.resolve())]
        pid = self.pid.get().strip()
        if pid:
            if not pid.isascii() or not pid.isdecimal() or int(pid) <= 0:
                messagebox.showerror("PID không hợp lệ", "Nhập PID dạng số nguyên dương trong Task Manager.", parent=self)
                return
            args.append(f"-p{pid}")
        try:
            subprocess.Popen(args, cwd=str(executable.resolve().parent), shell=False)
            self.status.set("Đã mở Textractor • Chọn luồng tiếng Nhật và bật Copy to Clipboard")
        except OSError as exc:
            messagebox.showerror("Không mở được Textractor", str(exc), parent=self)

    def close(self):
        self.worker.close()
        self.destroy()
