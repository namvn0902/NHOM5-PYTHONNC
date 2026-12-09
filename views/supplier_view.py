"""
Màn hình Nhà cung cấp (supplier_view.py): danh sách kèm số sản phẩm, số phiếu nhập,
tổng tiền đã nhập và form thêm / sửa / xóa.
"""
import tkinter as tk
from tkinter import ttk

from utils.validator import format_currency
from views.style_config import COLOR_BG, COLOR_CARD, COLOR_TEXT_MUTED, GAP
from views.widgets import Card, DataTable, PageHeader, field_label, set_entry


class SupplierView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._build_ui()

    def _build_ui(self):
        header = PageHeader(self, "Nhà cung cấp")
        header.pack(fill=tk.X, pady=(0, 10))

        body = tk.Frame(self, bg=COLOR_BG)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        left = Card(body, padx=12, pady=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, GAP * 2))
        bar = tk.Frame(left.body, bg=COLOR_CARD)
        bar.pack(fill=tk.X, pady=(0, 8))
        tk.Label(bar, text="🔍", bg=COLOR_CARD, fg=COLOR_TEXT_MUTED).pack(side=tk.LEFT)
        self.entry_search = ttk.Entry(bar, width=32)
        self.entry_search.pack(side=tk.LEFT, padx=6, ipady=2)
        self.table = DataTable(left.body, columns=[
            ("name", "Tên nhà cung cấp", 200, "w"), ("phone", "Điện thoại", 110, "center"),
            ("email", "Email", 190, "w"), ("products", "Số SP", 60, "center"),
            ("receipts", "Phiếu nhập", 80, "center"), ("imported", "Tổng đã nhập", 140, "e"),
            ("address", "Địa chỉ", 220, "w"),
        ], height=16, stretch="address", empty_text="Chưa có nhà cung cấp", xscroll=True)
        self.table.pack(fill=tk.BOTH, expand=True)

        right = Card(body, title="Thông tin nhà cung cấp", padx=14, pady=12)
        right.grid(row=0, column=1, sticky="nsew")
        form = right.body
        form.columnconfigure(0, weight=1)
        self.entries = {}
        for row, (key, label, required) in enumerate((
                ("company_name", "Tên công ty", True), ("phone", "Điện thoại", True), ("email", "Email", False),
                ("address", "Địa chỉ", False), ("note", "Ghi chú", False))):
            field_label(form, label, required).grid(row=row * 2, column=0, sticky="w")
            entry = ttk.Entry(form, width=34)
            entry.grid(row=row * 2 + 1, column=0, sticky="ew", pady=(2, 8))
            self.entries[key] = entry
        btns = tk.Frame(form, bg=COLOR_CARD)
        btns.grid(row=11, column=0, sticky="ew")
        btns.columnconfigure((0, 1), weight=1)
        self.btn_add = ttk.Button(btns, text="＋ Thêm mới", style="Primary.TButton")
        self.btn_add.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))
        self.btn_update = ttk.Button(btns, text="Lưu thay đổi", style="Primary.TButton")
        self.btn_update.grid(row=0, column=1, sticky="ew", pady=(0, 6))
        self.btn_clear = ttk.Button(btns, text="Làm mới form")
        self.btn_clear.grid(row=1, column=0, sticky="ew", padx=(0, 4))
        self.btn_delete = ttk.Button(btns, text="Xóa", style="Danger.TButton")
        self.btn_delete.grid(row=1, column=1, sticky="ew")

    def populate_table(self, suppliers: list[dict]):
        self.table.set_rows([(s["supplier_id"], (
            s["company_name"], s["phone"], s.get("email") or "", s.get("product_count", 0), s.get("receipt_count", 0),
            format_currency(s.get("total_imported") or 0), s.get("address") or "",
        )) for s in suppliers])

    def get_selected_id(self) -> int | None:
        return self.table.selected_id()

    def set_form_data(self, supplier: dict):
        for key, entry in self.entries.items():
            set_entry(entry, supplier.get(key) or "")

    def get_form_data(self) -> dict:
        return {key: entry.get().strip() for key, entry in self.entries.items()}

    def clear_form(self):
        for entry in self.entries.values():
            set_entry(entry, "")
        self.table.clear_selection()
