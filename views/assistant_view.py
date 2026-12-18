"""
Màn hình Trợ lý (assistant_view.py): khung hội thoại hỏi đáp về số liệu cửa hàng và cách dùng phần mềm.
"""
import tkinter as tk
from tkinter import ttk

from views.style_config import (
    COLOR_ACCENT_LIGHT, COLOR_BG, COLOR_BORDER, COLOR_CARD, COLOR_PRIMARY, COLOR_PRIMARY_LIGHT, COLOR_TEXT_DARK,
    COLOR_TEXT_MUTED, FONT_BODY, FONT_SMALL_BOLD, GAP,
)
from views.widgets import Card, PageHeader

SUGGESTIONS = [
    "Doanh thu hôm nay", "Doanh thu tháng này", "Lợi nhuận tháng này", "Sản phẩm sắp hết hàng",
    "Top bán chạy", "Khách mua nhiều nhất", "Hóa đơn gần đây", "Cách hoàn trả hàng", "Cách nhập hàng",
]


class AssistantView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._on_send = None
        self._build_ui()

    def _build_ui(self):
        header = PageHeader(self, "Trợ lý AI")
        header.pack(fill=tk.X, pady=(0, 10))
        self.btn_clear = ttk.Button(header.actions, text="Xóa hội thoại")
        self.btn_clear.pack(side=tk.RIGHT)
        self.lbl_mode = tk.Label(header.actions, text="", font=FONT_SMALL_BOLD, fg=COLOR_PRIMARY,
                                 bg=COLOR_PRIMARY_LIGHT, padx=10, pady=4)
        self.lbl_mode.pack(side=tk.RIGHT, padx=(0, 10))

        card = Card(self, padx=14, pady=12)
        card.pack(fill=tk.BOTH, expand=True)

        chips = tk.Frame(card.body, bg=COLOR_CARD)
        chips.pack(fill=tk.X, pady=(0, 8))
        tk.Label(chips, text="Gợi ý:", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(side=tk.LEFT, padx=(0, 6))
        self._chips = {}
        for text in SUGGESTIONS:
            chip = tk.Label(chips, text=text, font=FONT_SMALL_BOLD, fg=COLOR_PRIMARY, bg=COLOR_PRIMARY_LIGHT,
                            padx=8, pady=3, cursor="hand2")
            chip.pack(side=tk.LEFT, padx=(0, 5))
            chip.bind("<Button-1>", lambda e, t=text: self._send_text(t))
            self._chips[text] = chip

        box = tk.Frame(card.body, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER)
        box.pack(fill=tk.BOTH, expand=True)
        self.txt = tk.Text(box, wrap="word", font=FONT_BODY, bg="#FCFAF6", fg=COLOR_TEXT_DARK, relief="flat",
                           padx=14, pady=12, spacing1=2, spacing3=2, cursor="arrow")
        vsb = ttk.Scrollbar(box, orient=tk.VERTICAL, command=self.txt.yview)
        self.txt.configure(yscrollcommand=vsb.set)
        self.txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt.tag_configure("user_name", foreground=COLOR_PRIMARY, font=FONT_SMALL_BOLD, spacing1=10)
        self.txt.tag_configure("user", background=COLOR_PRIMARY_LIGHT, lmargin1=8, lmargin2=8, rmargin=120)
        self.txt.tag_configure("bot_name", foreground="#B7700B", font=FONT_SMALL_BOLD, spacing1=10)
        self.txt.tag_configure("bot", background=COLOR_ACCENT_LIGHT, lmargin1=8, lmargin2=8, rmargin=40)
        self.txt.config(state="disabled")

        bar = tk.Frame(card.body, bg=COLOR_CARD)
        bar.pack(fill=tk.X, pady=(GAP, 0))
        self.entry = ttk.Entry(bar, font=FONT_BODY)
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        self.entry.bind("<Return>", lambda e: self._send_text(self.entry.get()))
        self.btn_send = ttk.Button(bar, text="Gửi ➤", style="Primary.TButton",
                                   command=lambda: self._send_text(self.entry.get()))
        self.btn_send.pack(side=tk.LEFT, padx=(GAP, 0))

    def hide_suggestions(self, texts):
        """Ẩn các câu hỏi gợi ý mà vai trò hiện tại không được xem số liệu."""
        for text in texts:
            if text in self._chips:
                self._chips[text].pack_forget()

    def bind_send(self, callback):
        self._on_send = callback

    def _send_text(self, text: str):
        text = (text or "").strip()
        if not text or not self._on_send:
            return
        self.entry.delete(0, tk.END)
        self._on_send(text)

    def append(self, who: str, text: str):
        self.txt.config(state="normal")
        if who == "user":
            self.txt.insert(tk.END, "Bạn\n", "user_name")
            self.txt.insert(tk.END, text + "\n", "user")
        else:
            self.txt.insert(tk.END, "Trợ lý\n", "bot_name")
            self.txt.insert(tk.END, text + "\n", "bot")
        self.txt.config(state="disabled")
        self.txt.see(tk.END)

    def set_mode(self, text):
        self.lbl_mode.config(text="Chế độ: " + text)

    def set_busy(self, busy):
        """Trong lúc chờ AI trả lời thì khóa nút Gửi."""
        self.btn_send.config(state="disabled" if busy else "normal",
                             text="Đang trả lời..." if busy else "Gửi ➤")

    def clear(self):
        self.txt.config(state="normal")
        self.txt.delete("1.0", tk.END)
        self.txt.config(state="disabled")

    def focus_search(self):
        self.entry.focus_set()
