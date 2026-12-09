"""
Màn hình Khách hàng (customer_view.py): danh sách (★ VIP, số đơn, tổng chi tiêu, điểm),
hồ sơ chi tiết bên phải và hộp thoại lịch sử mua hàng.
"""
import tkinter as tk
from tkinter import ttk

from models.order_model import STATUS_CANCELLED, STATUS_LABELS
from utils.validator import format_currency, format_datetime
from views.style_config import (
    COLOR_BG, COLOR_CARD, COLOR_PRIMARY, COLOR_PRIMARY_LIGHT, COLOR_TEXT_MUTED, FONT_BOLD, FONT_SMALL,
    FONT_SMALL_BOLD, GAP,
)
from views.widgets import Card, DataTable, PageHeader, dialog_shell, field_label, set_entry


class CustomerView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._build_ui()

    def _build_ui(self):
        header = PageHeader(self, "Khách hàng")
        header.pack(fill=tk.X, pady=(0, 10))
        self.btn_export = ttk.Button(header.actions, text="⭳ Xuất danh sách")
        self.btn_export.pack(side=tk.RIGHT)

        body = tk.Frame(self, bg=COLOR_BG)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        # ---- Bảng khách hàng
        left = Card(body, padx=12, pady=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, GAP * 2))
        bar = tk.Frame(left.body, bg=COLOR_CARD)
        bar.pack(fill=tk.X, pady=(0, 8))
        tk.Label(bar, text="🔍", bg=COLOR_CARD, fg=COLOR_TEXT_MUTED).pack(side=tk.LEFT)
        self.entry_search = ttk.Entry(bar, width=32)
        self.entry_search.pack(side=tk.LEFT, padx=(6, 10), ipady=2)
        self.var_vip_only = tk.BooleanVar(value=False)
        self.chk_vip = ttk.Checkbutton(bar, text="Chỉ khách VIP", variable=self.var_vip_only)
        self.chk_vip.pack(side=tk.LEFT)
        self.btn_refresh = ttk.Button(bar, text="⟳", style="Small.TButton", width=3)
        self.btn_refresh.pack(side=tk.RIGHT)
        self.btn_search = ttk.Button(bar, text="Tìm", style="SmallPrimary.TButton")
        self.btn_search.pack(side=tk.RIGHT, padx=(0, 6))

        self.table = DataTable(left.body, columns=[
            ("phone", "Số điện thoại", 110, "center"),
            ("name", "Họ và tên", 200, "w"),
            ("orders", "Số đơn", 70, "center"),
            ("spent", "Tổng chi tiêu", 130, "e"),
            ("points", "Điểm", 70, "center"),
            ("last", "Mua gần nhất", 125, "center"),
            ("email", "Email", 170, "w"),
        ], height=16, stretch="name", empty_text="Không tìm thấy khách hàng")
        self.table.pack(fill=tk.BOTH, expand=True)
        self.tree = self.table.tree
        self.lbl_count = tk.Label(left.body, text="", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD)
        self.lbl_count.pack(side=tk.BOTTOM, anchor="e", pady=(4, 0), before=self.table)

        # ---- Hồ sơ
        right = Card(body, title="Hồ sơ khách hàng", padx=14, pady=12)
        right.grid(row=0, column=1, sticky="nsew")
        form = right.body
        form.columnconfigure(0, weight=1)
        form.columnconfigure(1, weight=1)

        self.stats_box = tk.Label(form, text="Chọn khách trong bảng hoặc nhập thông tin để thêm mới.",
                                  font=FONT_SMALL, fg=COLOR_PRIMARY, bg=COLOR_PRIMARY_LIGHT, justify="left",
                                  anchor="w", padx=10, pady=8, wraplength=300)
        self.stats_box.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        def add(row, col, label, widget, required=False, span=1):
            field_label(form, label, required).grid(row=row, column=col, columnspan=span, sticky="w", padx=(0, 6))
            widget.grid(row=row + 1, column=col, columnspan=span, sticky="ew", padx=(0, 6), pady=(2, 8))

        self.entry_phone = ttk.Entry(form, width=16)
        add(1, 0, "Số điện thoại", self.entry_phone, True)
        self.entry_birth = ttk.Entry(form, width=16)
        add(1, 1, "Ngày sinh (dd/mm/yyyy)", self.entry_birth)
        self.entry_name = ttk.Entry(form)
        add(3, 0, "Họ và tên", self.entry_name, True, span=2)
        self.entry_email = ttk.Entry(form)
        add(5, 0, "Email", self.entry_email, span=2)
        self.entry_address = ttk.Entry(form)
        add(7, 0, "Địa chỉ", self.entry_address, span=2)
        self.entry_note = ttk.Entry(form)
        add(9, 0, "Ghi chú", self.entry_note, span=2)
        self.entry_points = ttk.Entry(form, width=10)
        self.entry_points.insert(0, "0")
        add(11, 0, "Điểm tích lũy", self.entry_points)
        self.var_vip = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="★ Khách VIP", variable=self.var_vip).grid(row=12, column=1, sticky="w", pady=(2, 8))

        btns = tk.Frame(form, bg=COLOR_CARD)
        btns.grid(row=13, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        btns.columnconfigure((0, 1), weight=1)
        self.btn_add = ttk.Button(btns, text="＋ Thêm mới", style="Primary.TButton")
        self.btn_add.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))
        self.btn_update = ttk.Button(btns, text="Lưu thay đổi", style="Primary.TButton")
        self.btn_update.grid(row=0, column=1, sticky="ew", pady=(0, 6))
        self.btn_history = ttk.Button(btns, text="Lịch sử mua")
        self.btn_history.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))
        self.btn_clear = ttk.Button(btns, text="Làm mới form")
        self.btn_clear.grid(row=1, column=1, sticky="ew", pady=(0, 6))
        self.btn_delete = ttk.Button(btns, text="Xóa khách hàng", style="Danger.TButton")
        self.btn_delete.grid(row=2, column=0, columnspan=2, sticky="ew")
        right.configure(width=340)

    # --- Các hàm thao tác dành cho Controller ---
    def populate_table(self, customers: list[dict]):
        rows = []
        for c in customers:
            name = ("★ " if c.get("is_vip") else "") + c["full_name"]
            rows.append((c["customer_id"], (
                c["phone"], name, c.get("order_count") or 0, format_currency(c.get("total_spent") or 0),
                c.get("loyalty_points", 0), format_datetime(c.get("last_order_date"), with_time=False) or "—",
                c.get("email") or "",
            ), ("strong",) if c.get("is_vip") else ()))
        self.table.set_rows(rows)
        self.lbl_count.config(text=f"{len(customers)} khách hàng")

    def get_selected_customer_id(self) -> int | None:
        return self.table.selected_id()

    def set_form_data(self, customer: dict):
        set_entry(self.entry_phone, customer.get("phone", ""))
        set_entry(self.entry_name, customer.get("full_name", ""))
        birth = customer.get("birth_date")
        set_entry(self.entry_birth, birth.strftime("%d/%m/%Y") if hasattr(birth, "strftime") else (birth or ""))
        set_entry(self.entry_email, customer.get("email") or "")
        set_entry(self.entry_address, customer.get("address") or "")
        set_entry(self.entry_note, customer.get("note") or "")
        set_entry(self.entry_points, customer.get("loyalty_points", 0))
        self.var_vip.set(bool(customer.get("is_vip")))
        self.stats_box.config(text=(
            f"Đã mua {customer.get('order_count') or 0} đơn · tổng chi tiêu {format_currency(customer.get('total_spent') or 0)}\n"
            f"Lần mua gần nhất: {format_datetime(customer.get('last_order_date')) or 'chưa có'} · "
            f"{customer.get('loyalty_points', 0)} điểm"))

    def clear_form(self):
        for e in (self.entry_phone, self.entry_name, self.entry_birth, self.entry_email, self.entry_address,
                  self.entry_note):
            set_entry(e, "")
        set_entry(self.entry_points, "0")
        self.var_vip.set(False)
        self.stats_box.config(text="Nhập thông tin rồi bấm 'Thêm mới' để lập hồ sơ khách hàng.")
        self.table.clear_selection()
        self.entry_phone.focus_set()

    def get_form_data(self) -> dict:
        return {
            "phone": self.entry_phone.get().strip(),
            "full_name": self.entry_name.get().strip(),
            "birth_date": self.entry_birth.get().strip() or None,
            "email": self.entry_email.get().strip(),
            "address": self.entry_address.get().strip(),
            "note": self.entry_note.get().strip(),
            "is_vip": self.var_vip.get(),
            "loyalty_points": self.entry_points.get().strip(),
        }

    def get_search_keyword(self) -> str:
        return self.entry_search.get().strip()

    def show_history_dialog(self, customer: dict, orders: list[dict], on_open_order, on_view_in_orders=None):
        """Hộp thoại lịch sử mua hàng: nhấp đúp một đơn để xem chi tiết hóa đơn."""
        dlg, body = dialog_shell(self, f"Lịch sử mua · {customer['full_name']} ({customer['phone']})", 820, 480)
        tk.Label(body, text=(f"{customer.get('order_count') or 0} đơn hoàn tất · tổng chi tiêu "
                             f"{format_currency(customer.get('total_spent') or 0)} · {customer.get('loyalty_points', 0)} điểm"),
                 font=FONT_BOLD, fg=COLOR_PRIMARY, bg=COLOR_BG).pack(anchor="w", pady=(0, 8))
        table = DataTable(body, columns=[
            ("code", "Mã hóa đơn", 180, "w"), ("date", "Thời gian", 130, "center"),
            ("final", "Thanh toán", 120, "e"), ("refunded", "Đã hoàn", 100, "e"),
            ("payment", "Hình thức", 120, "center"), ("status", "Trạng thái", 90, "center"),
        ], height=10, stretch="code", empty_text="Khách hàng chưa có hóa đơn nào")
        table.pack(fill=tk.BOTH, expand=True)
        table.set_rows([(o["order_id"], (
            o["order_code"], format_datetime(o["order_date"]), format_currency(o["final_amount"]),
            format_currency(o["refunded_amount"]) if o["refunded_amount"] else "—", o["payment_method"],
            STATUS_LABELS.get(o["status"], o["status"]),
        ), ("muted",) if o["status"] == STATUS_CANCELLED else ()) for o in orders])
        table.tree.bind("<Double-1>", lambda e: table.selected_id() and on_open_order(table.selected_id(), dlg))
        bar = tk.Frame(body, bg=COLOR_BG)
        bar.pack(fill=tk.X, pady=(GAP, 0))
        ttk.Button(bar, text="Đóng", command=dlg.destroy).pack(side=tk.RIGHT)
        if on_view_in_orders:
            ttk.Button(bar, text="Mở ở màn Hóa đơn", style="Primary.TButton",
                       command=lambda: (dlg.destroy(), on_view_in_orders())).pack(side=tk.RIGHT, padx=GAP)
        return dlg
