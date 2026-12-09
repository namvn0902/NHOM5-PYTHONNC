"""
Màn hình Kho hàng (inventory_view.py) gồm 3 tab:
1. Sắp hết hàng   : sản phẩm có tồn <= tồn tối thiểu, nhập nhanh hoặc chuyển sang lập phiếu.
2. Lập phiếu nhập : chọn nhà cung cấp, thêm từng dòng (sản phẩm, số lượng, giá nhập), tạo phiếu.
3. Lịch sử nhập   : lọc theo mã phiếu / nhà cung cấp / khoảng ngày, nhấp đúp xem chi tiết.
"""
import tkinter as tk
from tkinter import ttk

from utils.validator import format_currency, format_datetime
from views.style_config import (
    COLOR_ACCENT_LIGHT, COLOR_BG, COLOR_CARD, COLOR_PRIMARY, COLOR_TEXT_DARK, COLOR_TEXT_MUTED, FONT_BOLD,
    FONT_KPI_VAL, FONT_SMALL, FONT_SMALL_BOLD, GAP,
)
from views.widgets import DataTable, DateRangeBar, PageHeader, StatTile, dialog_shell, field_label


class InventoryView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._build_ui()

    def _build_ui(self):
        header = PageHeader(self, "Kho hàng")
        header.pack(fill=tk.X, pady=(0, 10))

        tiles = tk.Frame(self, bg=COLOR_BG)
        tiles.pack(fill=tk.X, pady=(0, 10))
        tiles.columnconfigure((0, 1, 2, 3), weight=1, uniform="t")
        self.tile_low = StatTile(tiles, "Dưới mức tối thiểu", "#B7700B")
        self.tile_out = StatTile(tiles, "Đã hết hàng", "#C0392B")
        self.tile_units = StatTile(tiles, "Tổng số máy trong kho", COLOR_PRIMARY)
        self.tile_value = StatTile(tiles, "Giá trị tồn (theo giá vốn)", "#2B6CB0")
        for i, t in enumerate((self.tile_low, self.tile_out, self.tile_units, self.tile_value)):
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else GAP, 0))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        self.tab_low = tk.Frame(self.notebook, bg=COLOR_CARD, padx=12, pady=12)
        self.tab_receipt = tk.Frame(self.notebook, bg=COLOR_CARD, padx=12, pady=12)
        self.tab_history = tk.Frame(self.notebook, bg=COLOR_CARD, padx=12, pady=12)
        self.notebook.add(self.tab_low, text="Sắp hết hàng")
        self.notebook.add(self.tab_receipt, text="Lập phiếu nhập")
        self.notebook.add(self.tab_history, text="Lịch sử nhập hàng")
        self._build_low_tab(self.tab_low)
        self._build_receipt_tab(self.tab_receipt)
        self._build_history_tab(self.tab_history)

    # ------------------------------------------------------------------ tab 1
    def _build_low_tab(self, tab):
        bar = tk.Frame(tab, bg=COLOR_CARD)
        bar.pack(fill=tk.X, pady=(0, 8))
        self.btn_to_receipt = ttk.Button(bar, text="Lập phiếu nhập cho mục đã chọn →", style="Primary.TButton")
        self.btn_to_receipt.pack(side=tk.RIGHT)
        self.btn_quick_restock = ttk.Button(bar, text="Nhập nhanh")
        self.btn_quick_restock.pack(side=tk.RIGHT, padx=(0, GAP))
        self.low_table = DataTable(tab, columns=[
            ("sku", "SKU", 80, "center"), ("name", "Sản phẩm", 260, "w"), ("category", "Danh mục", 110, "center"),
            ("supplier", "Nhà cung cấp", 170, "w"), ("stock", "Tồn", 60, "center"), ("min", "Tối thiểu", 75, "center"),
            ("need", "Cần nhập thêm", 100, "center"), ("cost", "Giá vốn", 110, "e"),
        ], height=12, stretch="name", empty_text="Tất cả sản phẩm đều đủ hàng ✔")
        self.low_table.pack(fill=tk.BOTH, expand=True)

    # ------------------------------------------------------------------ tab 2
    def _build_receipt_tab(self, tab):
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        head = tk.Frame(tab, bg=COLOR_CARD)
        head.grid(row=0, column=0, sticky="ew")
        head.columnconfigure(3, weight=1)
        field_label(head, "Nhà cung cấp", True).grid(row=0, column=0, sticky="w")
        self.cbo_supplier = ttk.Combobox(head, state="readonly", width=30)
        self.cbo_supplier.grid(row=1, column=0, sticky="w", padx=(0, 12), pady=(2, 8))
        field_label(head, "Ghi chú phiếu").grid(row=0, column=1, columnspan=3, sticky="w")
        self.entry_note = ttk.Entry(head)
        self.entry_note.grid(row=1, column=1, columnspan=3, sticky="ew", pady=(2, 8))

        line = tk.Frame(tab, bg=COLOR_ACCENT_LIGHT, padx=10, pady=8)
        line.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        line.columnconfigure(0, weight=1)
        field_label(line, "Sản phẩm (gõ để lọc)").grid(row=0, column=0, sticky="w")
        field_label(line, "Số lượng").grid(row=0, column=1, sticky="w", padx=(8, 0))
        field_label(line, "Giá nhập / chiếc (đ)").grid(row=0, column=2, sticky="w", padx=(8, 0))
        self.cbo_product = ttk.Combobox(line)
        self.cbo_product.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        self.spin_qty = ttk.Spinbox(line, from_=1, to=10000, width=8, justify="center")
        self.spin_qty.set(1)
        self.spin_qty.grid(row=1, column=1, padx=(8, 0), pady=(2, 0))
        self.entry_unit_cost = ttk.Entry(line, width=16, justify="right")
        self.entry_unit_cost.grid(row=1, column=2, padx=(8, 0), pady=(2, 0))
        self.btn_add_line = ttk.Button(line, text="＋ Thêm dòng", style="Primary.TButton")
        self.btn_add_line.grid(row=1, column=3, padx=(8, 0), pady=(2, 0))
        self.lbl_product_hint = tk.Label(line, text="", font=FONT_SMALL, fg=COLOR_TEXT_MUTED, bg=COLOR_ACCENT_LIGHT)
        self.lbl_product_hint.grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 0))

        self.lines_table = DataTable(tab, columns=[
            ("sku", "SKU", 80, "center"), ("name", "Sản phẩm", 260, "w"), ("stock", "Tồn hiện tại", 90, "center"),
            ("qty", "SL nhập", 80, "center"), ("cost", "Giá nhập", 120, "e"), ("total", "Thành tiền", 130, "e"),
            ("new_cost", "Giá vốn sau nhập", 130, "e"),
        ], height=8, stretch="name", empty_text="Chưa có dòng nào")
        self.lines_table.grid(row=2, column=0, sticky="nsew")

        foot = tk.Frame(tab, bg=COLOR_CARD)
        foot.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.btn_remove_line = ttk.Button(foot, text="Bỏ dòng đã chọn")
        self.btn_remove_line.pack(side=tk.LEFT)
        self.btn_clear_lines = ttk.Button(foot, text="Xóa phiếu đang lập")
        self.btn_clear_lines.pack(side=tk.LEFT, padx=GAP)
        self.btn_create_receipt = ttk.Button(foot, text="TẠO PHIẾU NHẬP", style="Accent.TButton")
        self.btn_create_receipt.pack(side=tk.RIGHT)
        self.lbl_receipt_total = tk.Label(foot, text="0 đ", font=FONT_KPI_VAL, fg=COLOR_PRIMARY, bg=COLOR_CARD)
        self.lbl_receipt_total.pack(side=tk.RIGHT, padx=(0, 16))
        tk.Label(foot, text="Tổng tiền phiếu:", font=FONT_BOLD, fg=COLOR_TEXT_DARK, bg=COLOR_CARD).pack(side=tk.RIGHT, padx=6)

    # ------------------------------------------------------------------ tab 3
    def _build_history_tab(self, tab):
        bar = tk.Frame(tab, bg=COLOR_CARD)
        bar.pack(fill=tk.X)
        tk.Label(bar, text="Mã phiếu / NCC", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(side=tk.LEFT)
        self.entry_history_kw = ttk.Entry(bar, width=22)
        self.entry_history_kw.pack(side=tk.LEFT, padx=(6, 12))
        self.cbo_history_supplier = ttk.Combobox(bar, state="readonly", width=26)
        self.cbo_history_supplier.pack(side=tk.LEFT)
        self.btn_history_search = ttk.Button(bar, text="Lọc", style="SmallPrimary.TButton")
        self.btn_history_search.pack(side=tk.RIGHT)
        self.history_dates = DateRangeBar(tab)
        self.history_dates.pack(fill=tk.X, pady=(8, 8))
        self.history_table = DataTable(tab, columns=[
            ("code", "Mã phiếu", 190, "w"), ("date", "Thời gian", 130, "center"), ("supplier", "Nhà cung cấp", 200, "w"),
            ("qty", "Số máy", 80, "center"), ("total", "Tổng tiền", 140, "e"), ("staff", "Người lập", 150, "w"),
            ("note", "Ghi chú", 180, "w"),
        ], height=12, stretch="supplier", empty_text="Chưa có phiếu nhập phù hợp")
        self.history_table.pack(fill=tk.BOTH, expand=True)
        self.lbl_history_sum = tk.Label(tab, text="", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD)
        self.lbl_history_sum.pack(side=tk.BOTTOM, anchor="e", pady=(4, 0), before=self.history_table)

    # ================================================================== cập nhật dữ liệu
    def set_tiles(self, low: int, out: int, units: int, value):
        self.tile_low.set(str(low), "mặt hàng")
        self.tile_out.set(str(out), "mặt hàng")
        self.tile_units.set(f"{units:,}".replace(",", "."), "chiếc đang bán")
        self.tile_value.set(format_currency(value))

    def populate_low_stock(self, products: list[dict]):
        rows = []
        for p in products:
            need = max((p.get("min_stock") or 0) * 2 - p["stock_quantity"], 1)
            rows.append((p["product_id"], (
                p["sku"], p["product_name"], p["category_name"], p.get("supplier_name") or "", p["stock_quantity"],
                p.get("min_stock") or 0, need, format_currency(p["import_price"]),
            ), ("out",) if p["stock_quantity"] <= 0 else ("low",)))
        self.low_table.set_rows(rows)

    def set_suppliers(self, names: list[str]):
        self.cbo_supplier["values"] = names
        if names and self.cbo_supplier.get() not in names:
            self.cbo_supplier.set(names[0])
        self.cbo_history_supplier["values"] = ["Tất cả nhà cung cấp"] + names
        if self.cbo_history_supplier.get() not in self.cbo_history_supplier["values"]:
            self.cbo_history_supplier.set("Tất cả nhà cung cấp")

    def set_product_choices(self, labels: list[str]):
        self.cbo_product["values"] = labels

    def populate_lines(self, lines: list[dict]):
        rows = []
        total = 0
        for ln in lines:
            line_total = ln["quantity"] * ln["unit_cost"]
            total += line_total
            rows.append((ln["product_id"], (
                ln["sku"], ln["product_name"], ln["stock"], ln["quantity"], format_currency(ln["unit_cost"]),
                format_currency(line_total), format_currency(ln["new_cost"]),
            )))
        self.lines_table.set_rows(rows)
        self.lbl_receipt_total.config(text=format_currency(total))

    def populate_history(self, receipts: list[dict]):
        self.history_table.set_rows([(r["receipt_id"], (
            r["receipt_code"], format_datetime(r["created_at"]), r["supplier_name"], int(r.get("total_qty") or 0),
            format_currency(r["total_amount"]), r.get("staff_name") or "", r.get("note") or "",
        )) for r in receipts])
        total = sum(float(r["total_amount"]) for r in receipts)
        self.lbl_history_sum.config(text=f"{len(receipts)} phiếu · tổng nhập {format_currency(total)}")

    def show_receipt_details(self, receipt: dict, details: list[dict]):
        dlg, body = dialog_shell(self, f"Phiếu nhập {receipt['receipt_code']}", 720, 440)
        info = (f"Nhà cung cấp: {receipt['supplier_name']}   ·   Thời gian: {format_datetime(receipt['created_at'])}\n"
                f"Người lập: {receipt.get('staff_name') or ''}   ·   Ghi chú: {receipt.get('note') or '—'}")
        tk.Label(body, text=info, font=FONT_SMALL, fg=COLOR_TEXT_DARK, bg=COLOR_BG, justify="left").pack(anchor="w", pady=(0, 8))
        table = DataTable(body, columns=[("sku", "SKU", 90, "center"), ("name", "Sản phẩm", 280, "w"),
                                         ("qty", "SL", 60, "center"), ("cost", "Giá nhập", 120, "e"),
                                         ("total", "Thành tiền", 130, "e")], height=8, stretch="name")
        table.pack(fill=tk.BOTH, expand=True)
        table.set_rows([(d["detail_id"], (d["sku"], d["product_name"], d["quantity"], format_currency(d["unit_cost"]),
                                          format_currency(d["line_total"]))) for d in details])
        bar = tk.Frame(body, bg=COLOR_BG)
        bar.pack(fill=tk.X, pady=(GAP, 0))
        tk.Label(bar, text=f"Tổng: {format_currency(receipt['total_amount'])}", font=FONT_BOLD, fg=COLOR_PRIMARY,
                 bg=COLOR_BG).pack(side=tk.LEFT)
        ttk.Button(bar, text="Đóng", command=dlg.destroy).pack(side=tk.RIGHT)
