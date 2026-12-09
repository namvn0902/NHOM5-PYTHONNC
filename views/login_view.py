"""
Giao diện Đăng nhập (login_view.py): một khung đăng nhập đặt giữa màn hình.
Lỗi đăng nhập hiện ngay dưới form (không bật hộp thoại) để người dùng sửa và thử lại.
Không chứa câu lệnh SQL (tuân thủ MVC).
"""
import tkinter as tk
from tkinter import ttk

from config import STORE_NAME
from views.style_config import (
    COLOR_BG, COLOR_BORDER, COLOR_CARD, COLOR_DANGER, COLOR_PRIMARY, COLOR_PRIMARY_LIGHT,
    COLOR_TEXT_DARK, COLOR_TEXT_MUTED, FONT_BODY, FONT_SMALL, FONT_SMALL_BOLD, FONT_TITLE,
)

DEMO_ACCOUNTS = [("admin", "admin123", "Quản trị"), ("sales", "sales123", "Thu ngân"), ("kho", "kho123", "Thủ kho")]


class LoginView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._build_ui()

    def _build_ui(self):
        # Khung đăng nhập đặt giữa màn hình
        card = tk.Frame(self, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER,
                        highlightcolor=COLOR_BORDER, padx=36, pady=32)
        card.place(relx=0.5, rely=0.5, anchor="center", width=420)

        tk.Label(card, text=STORE_NAME.upper(), font=FONT_SMALL_BOLD, fg=COLOR_PRIMARY, bg=COLOR_CARD).pack(anchor="w")
        tk.Label(card, text="Đăng nhập", font=FONT_TITLE, fg=COLOR_TEXT_DARK, bg=COLOR_CARD).pack(anchor="w", pady=(2, 20))

        tk.Label(card, text="TÊN ĐĂNG NHẬP", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(anchor="w")
        self.entry_username = ttk.Entry(card, font=FONT_BODY)
        self.entry_username.pack(fill=tk.X, pady=(4, 14), ipady=3)
        self.entry_username.focus_set()

        tk.Label(card, text="MẬT KHẨU", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(anchor="w")
        pw_row = tk.Frame(card, bg=COLOR_CARD)
        pw_row.pack(fill=tk.X, pady=(4, 6))
        self.entry_password = ttk.Entry(pw_row, show="•", font=FONT_BODY)
        self.entry_password.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)
        self.var_show = tk.BooleanVar(value=False)
        ttk.Checkbutton(pw_row, text="Hiện", variable=self.var_show,
                        command=self._toggle_password).pack(side=tk.LEFT, padx=(8, 0))

        self.lbl_error = tk.Label(card, text="", font=FONT_SMALL, fg=COLOR_DANGER, bg=COLOR_CARD,
                                  wraplength=320, justify="left")
        self.lbl_error.pack(anchor="w", fill=tk.X, pady=(2, 8))

        self.btn_login = ttk.Button(card, text="Vào ca làm việc  →", style="Primary.TButton")
        self.btn_login.pack(fill=tk.X, ipady=3)

        tk.Frame(card, bg=COLOR_BORDER, height=1).pack(fill=tk.X, pady=(22, 10))
        chips = tk.Frame(card, bg=COLOR_CARD)
        chips.pack(anchor="w", pady=(6, 0))
        for username, password, label in DEMO_ACCOUNTS:
            chip = tk.Label(chips, text=f"{label} · {username}", font=FONT_SMALL_BOLD, fg=COLOR_PRIMARY,
                            bg=COLOR_PRIMARY_LIGHT, padx=8, pady=3, cursor="hand2")
            chip.pack(side=tk.LEFT, padx=(0, 6))
            chip.bind("<Button-1>", lambda e, u=username, p=password: self.fill_demo(u, p))

    def _toggle_password(self):
        self.entry_password.config(show="" if self.var_show.get() else "•")

    # --- Các hàm getter và cập nhật giao diện dành cho Controller ---
    def fill_demo(self, username: str, password: str):
        self.entry_username.delete(0, tk.END)
        self.entry_username.insert(0, username)
        self.entry_password.delete(0, tk.END)
        self.entry_password.insert(0, password)
        self.lbl_error.config(text="")
        self.entry_password.focus_set()

    def get_username(self) -> str:
        return self.entry_username.get().strip()

    def get_password(self) -> str:
        return self.entry_password.get()

    def clear_inputs(self):
        self.entry_username.delete(0, tk.END)
        self.entry_password.delete(0, tk.END)
        self.lbl_error.config(text="")
        self.entry_username.focus_set()

    def show_error(self, message: str):
        """Báo lỗi ngay dưới ô mật khẩu."""
        self.lbl_error.config(text=f"⚠ {message}")

    def set_busy(self, busy: bool):
        self.btn_login.config(text="Đang kiểm tra..." if busy else "Vào ca làm việc  →",
                              state="disabled" if busy else "normal")
        self.update_idletasks()

    def bind_login_action(self, callback):
        """Controller gắn sự kiện cho nút đăng nhập và phím Enter."""
        self.btn_login.config(command=callback)
        self.entry_username.bind("<Return>", lambda e: callback())
        self.entry_password.bind("<Return>", lambda e: callback())
