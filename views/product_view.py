"""
Màn hình Sản phẩm (product_view.py):
- Thanh lọc: từ khóa (gõ là lọc), danh mục, khoảng giá, chỉ hàng sắp hết, hiện cả hàng ngừng KD.
- Bảng sản phẩm tô màu tồn kho (vàng: dưới mức tối thiểu, đỏ: hết hàng), ★ = yêu thích.
- Bảng chi tiết bên phải có ảnh xem trước. Số tồn chỉ đổi qua Nhập kho / Phiếu nhập / bán hàng.
"""
import tkinter as tk
from tkinter import ttk

from utils.image_helper import get_product_thumbnail
from utils.validator import format_currency
from views.style_config import COLOR_BG, COLOR_CARD, COLOR_SAND, COLOR_TEXT_MUTED, FONT_SMALL, FONT_SMALL_BOLD, GAP
from views.widgets import Card, DataTable, PageHeader, ScrollableFrame, field_label, set_entry


class ProductView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self.current_image_filename = ""
        self._build_ui()
        self.update_image_preview("no_image.png")

    def _build_ui(self):
        header = PageHeader(self, "Sản phẩm")
        header.pack(fill=tk.X, pady=(0, 10))
        self.btn_export = ttk.Button(header.actions, text="⭳ Xuất danh sách")
        self.btn_export.pack(side=tk.RIGHT)
        self.btn_manage_category = ttk.Button(header.actions, text="Danh mục…")
        self.btn_manage_category.pack(side=tk.RIGHT, padx=(0, GAP))

        body = tk.Frame(self, bg=COLOR_BG)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        # ---------------- bảng + bộ lọc
        left = Card(body, padx=12, pady=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, GAP * 2))
        f1 = tk.Frame(left.body, bg=COLOR_CARD)
        f1.pack(fill=tk.X)
        tk.Label(f1, text="🔍", bg=COLOR_CARD, fg=COLOR_TEXT_MUTED).pack(side=tk.LEFT)
        self.entry_search = ttk.Entry(f1, width=26)
        self.entry_search.pack(side=tk.LEFT, padx=(6, 10), ipady=2)
        self.cbo_filter_cat = ttk.Combobox(f1, state="readonly", width=16)
        self.cbo_filter_cat.pack(side=tk.LEFT, padx=(0, 10))
        tk.Label(f1, text="Giá", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(side=tk.LEFT)
        self.entry_min_price = ttk.Entry(f1, width=11)
        self.entry_min_price.pack(side=tk.LEFT, padx=4)
        tk.Label(f1, text="–", bg=COLOR_CARD).pack(side=tk.LEFT)
        self.entry_max_price = ttk.Entry(f1, width=11)
        self.entry_max_price.pack(side=tk.LEFT, padx=4)
        self.btn_filter = ttk.Button(f1, text="Lọc", style="SmallPrimary.TButton")
        self.btn_filter.pack(side=tk.LEFT, padx=(6, 4))
        self.btn_refresh = ttk.Button(f1, text="Xóa lọc", style="Small.TButton")
        self.btn_refresh.pack(side=tk.LEFT)

        f2 = tk.Frame(left.body, bg=COLOR_CARD)
        f2.pack(fill=tk.X, pady=(6, 8))
        self.var_low_only = tk.BooleanVar(value=False)
        self.chk_low = ttk.Checkbutton(f2, text="Chỉ hàng sắp hết", variable=self.var_low_only)
        self.chk_low.pack(side=tk.LEFT)
        self.var_show_inactive = tk.BooleanVar(value=True)
        self.chk_inactive = ttk.Checkbutton(f2, text="Hiện cả hàng ngừng kinh doanh", variable=self.var_show_inactive)
        self.chk_inactive.pack(side=tk.LEFT, padx=(12, 0))
        legend = tk.Frame(f2, bg=COLOR_CARD)
        legend.pack(side=tk.RIGHT)
        for text, color in (("Sắp hết", "#FFF1D6"), ("Hết hàng", "#FBE1DC")):
            tk.Label(legend, text="  ", bg=color, highlightthickness=1, highlightbackground="#E2D9C8").pack(side=tk.LEFT)
            tk.Label(legend, text=text, font=FONT_SMALL, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(side=tk.LEFT, padx=(3, 10))

        self.table = DataTable(left.body, columns=[
            ("sku", "SKU", 70, "center"),
            ("name", "Tên sản phẩm", 210, "w"),
            ("category", "Danh mục", 95, "center"),
            ("brand", "Hãng", 75, "center"),
            ("cost", "Giá vốn", 105, "e"),
            ("price", "Giá bán", 105, "e"),
            ("margin", "Lãi gộp", 65, "center"),
            ("stock", "Tồn", 55, "center"),
            ("min", "Tối thiểu", 70, "center"),
            ("status", "Trạng thái", 90, "center"),
        ], height=16, stretch="name", empty_text="Không tìm thấy sản phẩm", xscroll=True)
        self.table.pack(fill=tk.BOTH, expand=True)
        self.tree = self.table.tree
        self.lbl_count = tk.Label(left.body, text="", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD)
        self.lbl_count.pack(side=tk.BOTTOM, anchor="e", pady=(4, 0), before=self.table)

        # ---------------- form chi tiết (cuộn được)
        right = Card(body, title="Chi tiết sản phẩm", padx=4, pady=6)
        right.grid(row=0, column=1, sticky="nsew")
        scroll = ScrollableFrame(right.body, bg=COLOR_CARD)
        scroll.pack(fill=tk.BOTH, expand=True)
        scroll.configure(width=340)
        scroll.canvas.configure(width=330)
        form = tk.Frame(scroll.inner, bg=COLOR_CARD, padx=10)
        form.pack(fill=tk.BOTH, expand=True)
        form.columnconfigure((0, 1), weight=1)

        img_row = tk.Frame(form, bg=COLOR_CARD)
        img_row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.lbl_image_preview = tk.Label(img_row, bg=COLOR_SAND, bd=0)
        self.lbl_image_preview.pack(side=tk.LEFT)
        img_side = tk.Frame(img_row, bg=COLOR_CARD)
        img_side.pack(side=tk.LEFT, fill=tk.Y, padx=(12, 0))
        self.btn_choose_image = ttk.Button(img_side, text="Chọn ảnh…", style="Small.TButton")
        self.btn_choose_image.pack(anchor="w")
        self.btn_favorite = ttk.Button(img_side, text="☆ Đánh dấu yêu thích", style="Small.TButton")
        self.btn_favorite.pack(anchor="w", pady=(6, 0))
        self.lbl_stock_info = tk.Label(img_side, text="", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD,
                                       justify="left")
        self.lbl_stock_info.pack(anchor="w", pady=(8, 0))

        def add(row, col, label, widget, required=False, span=1):
            field_label(form, label, required).grid(row=row, column=col, columnspan=span, sticky="w", padx=(0, 6))
            widget.grid(row=row + 1, column=col, columnspan=span, sticky="ew", padx=(0, 6), pady=(2, 7))

        self.entry_sku = ttk.Entry(form, width=12)
        add(1, 0, "Mã SKU", self.entry_sku, True)
        self.entry_brand = ttk.Entry(form, width=12)
        add(1, 1, "Thương hiệu", self.entry_brand)
        self.entry_name = ttk.Entry(form)
        add(3, 0, "Tên sản phẩm", self.entry_name, True, span=2)
        self.cbo_cat = ttk.Combobox(form, state="readonly")
        add(5, 0, "Danh mục", self.cbo_cat, True)
        self.cbo_supplier = ttk.Combobox(form, state="readonly")
        add(5, 1, "Nhà cung cấp", self.cbo_supplier, True)
        self.entry_import_price = ttk.Entry(form, justify="right")
        add(7, 0, "Giá vốn / giá nhập (đ)", self.entry_import_price, True)
        self.entry_selling_price = ttk.Entry(form, justify="right")
        add(7, 1, "Giá bán (đ)", self.entry_selling_price, True)
        self.entry_stock = ttk.Entry(form, justify="center")
        add(9, 0, "Tồn ban đầu", self.entry_stock)
        self.entry_min_stock = ttk.Entry(form, justify="center")
        add(9, 1, "Tồn tối thiểu", self.entry_min_stock)
        self.entry_warranty = ttk.Entry(form, justify="center")
        add(11, 0, "Bảo hành (tháng)", self.entry_warranty)
        self.var_is_active = tk.BooleanVar(value=True)
        self.chk_active = ttk.Checkbutton(form, text="Đang kinh doanh", variable=self.var_is_active)
        self.chk_active.grid(row=12, column=1, sticky="w", pady=(2, 7))
        self.entry_specs = ttk.Entry(form)
        add(13, 0, "Thông số ngắn", self.entry_specs, span=2)

        btns = tk.Frame(form, bg=COLOR_CARD)
        btns.grid(row=16, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        btns.columnconfigure((0, 1), weight=1)
        self.btn_add = ttk.Button(btns, text="＋ Thêm mới", style="Primary.TButton")
        self.btn_add.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))
        self.btn_update = ttk.Button(btns, text="Lưu thay đổi", style="Primary.TButton")
        self.btn_update.grid(row=0, column=1, sticky="ew", pady=(0, 6))
        self.btn_restock = ttk.Button(btns, text="Nhập nhanh tồn")
        self.btn_restock.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))
        self.btn_clear = ttk.Button(btns, text="Làm mới form")
        self.btn_clear.grid(row=1, column=1, sticky="ew", pady=(0, 6))
        self.btn_delete = ttk.Button(btns, text="Xóa / Ngừng kinh doanh", style="Danger.TButton")
        self.btn_delete.grid(row=2, column=0, columnspan=2, sticky="ew")

    # --- Các hàm thao tác dữ liệu dành cho Controller ---
    def populate_filter_categories(self, categories: list[str]):
        current = self.cbo_filter_cat.get()
        self.cbo_filter_cat["values"] = ["Tất cả danh mục"] + categories
        self.cbo_filter_cat.set(current if current in categories else "Tất cả danh mục")

    def populate_form_categories(self, categories: list[str]):
        self.cbo_cat["values"] = categories
        if categories and not self.cbo_cat.get():
            self.cbo_cat.current(0)

    def populate_form_suppliers(self, suppliers: list[str]):
        self.cbo_supplier["values"] = suppliers
        if suppliers and not self.cbo_supplier.get():
            self.cbo_supplier.current(0)

    def populate_table(self, products: list[dict]):
        rows = []
        for p in products:
            stock, min_stock = p["stock_quantity"], p.get("min_stock") or 0
            tags = []
            if p.get("is_active"):
                if stock <= 0:
                    tags.append("out")
                elif stock <= min_stock:
                    tags.append("low")
            else:
                tags.append("muted")
            price, cost = float(p["selling_price"]), float(p["import_price"])
            margin = f"{(price - cost) / price * 100:.0f}%" if price else "—"
            rows.append((p["product_id"], (
                p["sku"], ("★ " if p.get("is_favorite") else "") + p["product_name"], p["category_name"],
                p.get("brand") or "", format_currency(cost), format_currency(price), margin, stock, min_stock,
                "Đang bán" if p.get("is_active") else "Ngừng KD",
            ), tags))
        self.table.set_rows(rows)
        self.lbl_count.config(text=f"{len(products)} sản phẩm")

    def get_selected_product_id(self) -> int | None:
        return self.table.selected_id()

    def set_form_data(self, product: dict):
        set_entry(self.entry_sku, product.get("sku", ""))
        set_entry(self.entry_name, product.get("product_name", ""))
        if product.get("category_name"):
            self.cbo_cat.set(product["category_name"])
        if product.get("supplier_name"):
            self.cbo_supplier.set(product["supplier_name"])
        set_entry(self.entry_brand, product.get("brand") or "")
        set_entry(self.entry_import_price, format_currency(product.get("import_price")).replace(" đ", ""))
        set_entry(self.entry_selling_price, format_currency(product.get("selling_price")).replace(" đ", ""))
        set_entry(self.entry_stock, product.get("stock_quantity", 0), readonly_after=True)
        set_entry(self.entry_min_stock, product.get("min_stock", 5))
        set_entry(self.entry_warranty, product.get("warranty_months", 12))
        set_entry(self.entry_specs, product.get("specs") or "")
        self.var_is_active.set(bool(product.get("is_active", 1)))
        self.set_favorite_state(bool(product.get("is_favorite")))
        self.lbl_stock_info.config(text=f"Tồn hiện tại: {product.get('stock_quantity', 0)}\n"
                                        f"Nhà cung cấp: {product.get('supplier_name', '')}")
        self.update_image_preview(product.get("image_path") or "no_image.png")

    def set_favorite_state(self, is_favorite: bool):
        self.btn_favorite.config(text="★ Bỏ yêu thích" if is_favorite else "☆ Đánh dấu yêu thích")

    def update_image_preview(self, image_name: str):
        self.current_image_filename = image_name or "no_image.png"
        photo = get_product_thumbnail(self.current_image_filename, size=(104, 104), master=self)
        self.lbl_image_preview.config(image=photo)
        self.lbl_image_preview.image = photo

    def clear_form(self):
        for e in (self.entry_sku, self.entry_name, self.entry_brand, self.entry_import_price, self.entry_selling_price,
                  self.entry_specs, self.entry_stock):
            set_entry(e, "")
        set_entry(self.entry_min_stock, 5)
        set_entry(self.entry_warranty, 12)
        self.var_is_active.set(True)
        self.set_favorite_state(False)
        self.lbl_stock_info.config(text="Sản phẩm mới")
        self.update_image_preview("no_image.png")
        self.table.clear_selection()
        self.entry_sku.focus_set()

    def get_form_data(self) -> dict:
        return {
            "sku": self.entry_sku.get().strip(),
            "product_name": self.entry_name.get().strip(),
            "category_name": self.cbo_cat.get().strip(),
            "supplier_name": self.cbo_supplier.get().strip(),
            "brand": self.entry_brand.get().strip(),
            "import_price": self.entry_import_price.get().strip(),
            "selling_price": self.entry_selling_price.get().strip(),
            "stock_quantity": self.entry_stock.get().strip(),
            "min_stock": self.entry_min_stock.get().strip(),
            "warranty_months": self.entry_warranty.get().strip(),
            "specs": self.entry_specs.get().strip(),
            "image_path": self.current_image_filename,
            "is_active": 1 if self.var_is_active.get() else 0,
        }

    def get_filter_criteria(self) -> dict:
        return {
            "keyword": self.entry_search.get().strip(),
            "category": self.cbo_filter_cat.get().strip(),
            "min_price": self.entry_min_price.get().strip(),
            "max_price": self.entry_max_price.get().strip(),
            "low_only": self.var_low_only.get(),
            "include_inactive": self.var_show_inactive.get(),
        }

    def reset_filters(self):
        for e in (self.entry_search, self.entry_min_price, self.entry_max_price):
            set_entry(e, "")
        self.cbo_filter_cat.set("Tất cả danh mục")
        self.var_low_only.set(False)
        self.var_show_inactive.set(True)
