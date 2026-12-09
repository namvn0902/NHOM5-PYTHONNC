"""
Màn hình Hệ thống (system_view.py) - chỉ quản trị viên:
1. Tài khoản            : danh sách, tạo tài khoản mới, khóa / mở khóa, đặt lại mật khẩu.
2. Nhật ký hoạt động    : ai làm gì, lúc nào (chỉ đọc, 500 dòng gần nhất).
3. Sao lưu & khôi phục  : xuất toàn bộ dữ liệu ra JSON, khôi phục có xác nhận hai lớp.
"""
import tkinter as tk
from tkinter import ttk

from utils.validator import format_datetime
from views.main_view import ROLE_LABELS
from views.style_config import (
    COLOR_ACCENT_LIGHT, COLOR_BG, COLOR_CARD, COLOR_DANGER, COLOR_PRIMARY, COLOR_TEXT_DARK, COLOR_TEXT_MUTED,
    FONT_BODY, FONT_BOLD, FONT_SMALL, FONT_SUBTITLE, GAP,
)
from views.widgets import DataTable, PageHeader, field_label


class SystemView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._build_ui()

    def _build_ui(self):
        header = PageHeader(self, "Hệ thống")
        header.pack(fill=tk.X, pady=(0, 10))
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        tabs = []
        for text in ("Tài khoản", "Nhật ký hoạt động", "Sao lưu & khôi phục"):
            tab = tk.Frame(self.notebook, bg=COLOR_CARD, padx=12, pady=12)
            self.notebook.add(tab, text=text)
            tabs.append(tab)
        self._build_users_tab(tabs[0])
        self._build_audit_tab(tabs[1])
        self._build_backup_tab(tabs[2])

    def _build_users_tab(self, tab):
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)
        self.users_table = DataTable(tab, columns=[
            ("username", "Tên đăng nhập", 140, "w"), ("full_name", "Họ tên", 200, "w"),
            ("role", "Vai trò", 120, "center"), ("status", "Trạng thái", 100, "center"),
            ("created", "Ngày tạo", 130, "center"),
        ], height=12, stretch="full_name")
        self.users_table.grid(row=0, column=0, sticky="nsew", padx=(0, GAP * 2))

        side = tk.Frame(tab, bg=COLOR_CARD)
        side.grid(row=0, column=1, sticky="nsew")
        tk.Label(side, text="Tạo tài khoản mới", font=FONT_SUBTITLE, fg=COLOR_TEXT_DARK, bg=COLOR_CARD).pack(anchor="w")
        self.user_entries = {}
        for key, label in (("username", "Tên đăng nhập"), ("full_name", "Họ tên hiển thị"), ("password", "Mật khẩu (≥ 6 ký tự)")):
            field_label(side, label, True).pack(anchor="w", pady=(8, 0))
            e = ttk.Entry(side, width=30, show="•" if key == "password" else "")
            e.pack(fill=tk.X, pady=(2, 0))
            self.user_entries[key] = e
        field_label(side, "Vai trò", True).pack(anchor="w", pady=(8, 0))
        self.cbo_role = ttk.Combobox(side, state="readonly", values=[f"{k} - {v}" for k, v in ROLE_LABELS.items()])
        self.cbo_role.set("SALES - Thu ngân")
        self.cbo_role.pack(fill=tk.X, pady=(2, 10))
        self.btn_create_user = ttk.Button(side, text="＋ Tạo tài khoản", style="Primary.TButton")
        self.btn_create_user.pack(fill=tk.X)
        tk.Frame(side, bg="#E2D9C8", height=1).pack(fill=tk.X, pady=14)
        self.btn_toggle_user = ttk.Button(side, text="Khóa / mở khóa")
        self.btn_toggle_user.pack(fill=tk.X, pady=(6, 6))
        self.btn_reset_password = ttk.Button(side, text="Đặt lại mật khẩu")
        self.btn_reset_password.pack(fill=tk.X)

    def _build_audit_tab(self, tab):
        bar = tk.Frame(tab, bg=COLOR_CARD)
        bar.pack(fill=tk.X, pady=(0, 8))
        tk.Label(bar, text="Tìm kiếm", font=FONT_SMALL, fg=COLOR_TEXT_MUTED,
                 bg=COLOR_CARD).pack(side=tk.LEFT)
        self.entry_audit = ttk.Entry(bar, width=34)
        self.entry_audit.pack(side=tk.LEFT, padx=8)
        self.btn_audit_refresh = ttk.Button(bar, text="⟳ Làm mới", style="Small.TButton")
        self.btn_audit_refresh.pack(side=tk.RIGHT)
        self.audit_table = DataTable(tab, columns=[
            ("time", "Thời gian", 130, "center"), ("user", "Người dùng", 110, "w"), ("role", "Vai trò", 100, "center"),
            ("action", "Hành động", 150, "w"), ("detail", "Nội dung", 420, "w"),
        ], height=16, stretch="detail", empty_text="Chưa có hoạt động nào")
        self.audit_table.pack(fill=tk.BOTH, expand=True)

    def _build_backup_tab(self, tab):
        intro = tk.Frame(tab, bg=COLOR_ACCENT_LIGHT, padx=14, pady=12)
        intro.pack(fill=tk.X)
        tk.Label(intro, text="Sao lưu xuất toàn bộ dữ liệu (sản phẩm, hóa đơn, khách hàng, phiếu nhập, tài khoản, nhật ký…) "
                             "ra một file JSON.\nKhôi phục sẽ GHI ĐÈ toàn bộ dữ liệu hiện tại: ứng dụng tự sao lưu dữ liệu "
                             "đang có trước khi ghi đè và yêu cầu gõ đúng chữ XAC NHAN.",
                 font=FONT_BODY, fg=COLOR_TEXT_DARK, bg=COLOR_ACCENT_LIGHT, justify="left").pack(anchor="w")
        bar = tk.Frame(tab, bg=COLOR_CARD)
        bar.pack(fill=tk.X, pady=12)
        self.btn_backup = ttk.Button(bar, text="⭳ Sao lưu ngay", style="Primary.TButton")
        self.btn_backup.pack(side=tk.LEFT)
        self.btn_backup_as = ttk.Button(bar, text="Sao lưu ra file…")
        self.btn_backup_as.pack(side=tk.LEFT, padx=GAP)
        self.btn_restore = ttk.Button(bar, text="Khôi phục từ file…", style="Danger.TButton")
        self.btn_restore.pack(side=tk.RIGHT)
        self.btn_open_folder = ttk.Button(bar, text="Mở thư mục sao lưu")
        self.btn_open_folder.pack(side=tk.RIGHT, padx=GAP)
        self.lbl_backup_status = tk.Label(tab, text="", font=FONT_BOLD, fg=COLOR_PRIMARY, bg=COLOR_CARD, justify="left")
        self.lbl_backup_status.pack(anchor="w", pady=(0, 8))
        tk.Label(tab, text="Các bản sao lưu gần đây:", font=FONT_SMALL, fg=COLOR_TEXT_MUTED,
                 bg=COLOR_CARD).pack(anchor="w")
        self.backup_table = DataTable(tab, columns=[("file", "Tên file", 320, "w"), ("time", "Thời gian", 150, "center"),
                                                    ("size", "Dung lượng", 110, "e")], height=8, stretch="file",
                                      empty_text="Chưa có bản sao lưu nào")
        self.backup_table.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

    # ================================================================== cập nhật dữ liệu
    def populate_users(self, users: list[dict], current_user_id: int):
        self.users_table.set_rows([(u["user_id"], (
            u["username"] + ("  (bạn)" if u["user_id"] == current_user_id else ""), u["full_name"],
            ROLE_LABELS.get(u["role"], u["role"]), "Hoạt động" if u.get("is_active") else "Đã khóa",
            format_datetime(u.get("created_at")),
        ), () if u.get("is_active") else ("muted",)) for u in users])

    def get_new_user(self) -> dict:
        data = {k: e.get().strip() if k != "password" else e.get() for k, e in self.user_entries.items()}
        data["role"] = self.cbo_role.get().split(" - ")[0]
        return data

    def clear_new_user(self):
        for e in self.user_entries.values():
            e.delete(0, tk.END)

    def populate_audit(self, logs: list[dict]):
        self.audit_table.set_rows([(lg["log_id"], (
            format_datetime(lg["created_at"]), lg.get("username") or "", ROLE_LABELS.get(lg.get("role"), lg.get("role") or ""),
            lg["action"], lg.get("detail") or "",
        )) for lg in logs])

    def populate_backups(self, files: list[tuple[str, str, str]]):
        self.backup_table.set_rows([(name, (name, time, size)) for name, time, size in files])

    def set_backup_status(self, text: str, error: bool = False):
        self.lbl_backup_status.config(text=text, fg=COLOR_DANGER if error else COLOR_PRIMARY)
