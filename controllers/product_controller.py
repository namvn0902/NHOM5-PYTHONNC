"""
Controller Quản lý Sản phẩm (product_controller.py):
- Kiểm tra dữ liệu (giá bán >= giá nhập > 0, SKU / tên duy nhất).
- Thêm, sửa (giữ nguyên tồn kho mới nhất), xóa mềm, đánh dấu yêu thích, nhập nhanh tồn kho.
- Quản lý danh mục và xuất danh sách sản phẩm.
"""
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, simpledialog, ttk

from models.category_model import CategoryModel
from models.product_model import ProductModel
from models.supplier_model import SupplierModel
from utils import exporter
from utils.image_helper import save_uploaded_image
from utils.validator import parse_money
from views.product_view import ProductView
from views.style_config import COLOR_BG, GAP
from views.widgets import DataTable, dialog_shell, field_label


class ProductController:
    def __init__(self, view: ProductView, ctx):
        self.view = view
        self.ctx = ctx
        self.product_model = ProductModel()
        self.category_model = CategoryModel()
        self.supplier_model = SupplierModel()
        self._bind_events()

    def _bind_events(self):
        v = self.view
        v.btn_filter.config(command=self.search_and_filter)
        v.btn_refresh.config(command=self.reset_filters)
        v.btn_manage_category.config(command=self.open_category_dialog)
        v.entry_search.bind("<Return>", lambda e: self.search_and_filter())
        v.entry_search.bind("<KeyRelease>", lambda e: self.search_and_filter())   # gõ đến đâu lọc đến đó
        for e in (v.entry_min_price, v.entry_max_price):
            e.bind("<Return>", lambda _e: self.search_and_filter())
        v.cbo_filter_cat.bind("<<ComboboxSelected>>", lambda e: self.search_and_filter())
        v.chk_low.config(command=self.search_and_filter)
        v.chk_inactive.config(command=self.search_and_filter)
        v.tree.bind("<<TreeviewSelect>>", self.on_product_selected)
        v.btn_add.config(command=self.add_product)
        v.btn_update.config(command=self.update_product)
        v.btn_restock.config(command=self.restock_product)
        v.btn_delete.config(command=self.delete_product)
        v.btn_clear.config(command=self.clear_form)
        v.btn_export.config(command=self.export_file)
        v.btn_choose_image.config(command=self.choose_product_image)
        v.btn_favorite.config(command=self.toggle_favorite)

    def load_data(self):
        cat_names = [c["category_name"] for c in self.category_model.get_all()]
        self.view.populate_filter_categories(cat_names)
        self.view.populate_form_categories(cat_names)
        self.view.populate_form_suppliers([s["company_name"] for s in self.supplier_model.get_all()])
        self.search_and_filter()

    def reset_filters(self):
        self.view.reset_filters()
        self.search_and_filter()

    def search_and_filter(self):
        crit = self.view.get_filter_criteria()
        cat_id = None
        if crit["category"] and crit["category"] != "Tất cả danh mục":
            cat = self.category_model.get_by_name(crit["category"])
            cat_id = cat["category_id"] if cat else None
        try:
            min_price = parse_money(crit["min_price"]) if crit["min_price"] else None
            max_price = parse_money(crit["max_price"]) if crit["max_price"] else None
        except ValueError:
            messagebox.showwarning("Khoảng giá", "Khoảng giá phải là số (ví dụ 5.000.000).")
            return
        products = self.product_model.search_products(
            keyword=crit["keyword"], category_id=cat_id, include_inactive=crit["include_inactive"],
            min_price=min_price, max_price=max_price, low_stock_only=crit["low_only"])
        selected = self.view.table.selected_iid()
        self.view.populate_table(products)
        if selected and self.view.tree.exists(selected):
            self.view.tree.selection_set(selected)

    def on_product_selected(self, event=None):
        prod_id = self.view.get_selected_product_id()
        prod = self.product_model.get_by_id(prod_id) if prod_id else None
        if prod:
            self.view.set_form_data(prod)

    def _resolve_refs(self, data: dict) -> bool:
        cat = self.category_model.get_by_name(data["category_name"])
        sup = self.supplier_model.get_by_name(data["supplier_name"])
        if not cat or not sup:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng chọn danh mục và nhà cung cấp hợp lệ!")
            return False
        data["category_id"] = cat["category_id"]
        data["supplier_id"] = sup["supplier_id"]
        return True

    def _select(self, prod_id: int):
        self.search_and_filter()
        if self.view.tree.exists(str(prod_id)):
            self.view.tree.selection_set(str(prod_id))
            self.view.tree.see(str(prod_id))

    def add_product(self):
        data = self.view.get_form_data()
        if not data["sku"] or not data["product_name"]:
            messagebox.showwarning("Thiếu dữ liệu", "Mã SKU và Tên sản phẩm không được để trống!")
            return
        if not self._resolve_refs(data):
            return
        try:
            prod_id = self.product_model.insert(data)
        except ValueError as e:
            messagebox.showerror("Dữ liệu chưa hợp lệ", str(e))
            return
        except Exception as e:
            messagebox.showerror("Lỗi hệ thống", f"Không thể thêm sản phẩm: {e}")
            return
        self.ctx.log("Thêm sản phẩm", f"{data['sku'].upper()} - {data['product_name']}")
        self.ctx.notify(f"Đã thêm sản phẩm {data['product_name']}")
        self.ctx.refresh_alerts()
        self._select(prod_id)

    def update_product(self):
        prod_id = self.view.get_selected_product_id()
        if not prod_id:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn sản phẩm trong bảng để cập nhật!")
            return
        data = self.view.get_form_data()
        if not self._resolve_refs(data):
            return
        existing = self.product_model.get_by_id(prod_id)
        if existing:
            # Giữ tồn kho mới nhất trong CSDL: form mở sẵn không được ghi đè số tồn vừa bán / nhập
            data["stock_quantity"] = existing["stock_quantity"]
            data["is_favorite"] = existing["is_favorite"]
        try:
            self.product_model.update(prod_id, data)
        except ValueError as e:
            messagebox.showerror("Dữ liệu chưa hợp lệ", str(e))
            return
        except Exception as e:
            messagebox.showerror("Lỗi hệ thống", f"Không thể cập nhật sản phẩm: {e}")
            return
        self.ctx.log("Sửa sản phẩm", f"{data['sku'].upper()} - {data['product_name']}")
        self.ctx.notify("Đã lưu thay đổi sản phẩm")
        self.ctx.refresh_alerts()
        self._select(prod_id)

    def toggle_favorite(self):
        prod_id = self.view.get_selected_product_id()
        if not prod_id:
            messagebox.showwarning("Chưa chọn", "Chọn sản phẩm cần đánh dấu yêu thích!")
            return
        state = self.product_model.toggle_favorite(prod_id)
        self.view.set_favorite_state(state)
        self.ctx.notify("Đã thêm vào yêu thích ★" if state else "Đã bỏ yêu thích", "info")
        self._select(prod_id)

    def delete_product(self):
        prod_id = self.view.get_selected_product_id()
        if not prod_id:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn sản phẩm cần xóa!")
            return
        prod = self.product_model.get_by_id(prod_id)
        if not prod:
            return
        if self.product_model.is_in_orders(prod_id):
            msg = (f"'{prod['product_name']}' đã có trong hóa đơn hoặc phiếu nhập.\n"
                   "Sản phẩm sẽ chuyển sang 'Ngừng kinh doanh' (xóa mềm) để giữ lịch sử. Tiếp tục?")
        else:
            msg = f"Xóa vĩnh viễn sản phẩm '{prod['product_name']}'?"
        if not messagebox.askyesno("Xác nhận", msg):
            return
        try:
            self.product_model.delete(prod_id)
        except Exception as e:
            messagebox.showerror("Lỗi", str(e))
            return
        self.ctx.log("Xóa sản phẩm", f"{prod['sku']} - {prod['product_name']}")
        self.ctx.notify("Đã cập nhật trạng thái sản phẩm")
        self.ctx.refresh_alerts()
        self.search_and_filter()
        self.view.clear_form()

    def clear_form(self):
        self.view.clear_form()

    def restock_product(self):
        prod_id = self.view.get_selected_product_id()
        if not prod_id:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn sản phẩm cần nhập thêm hàng!")
            return
        prod = self.product_model.get_by_id(prod_id)
        qty = simpledialog.askinteger(
            "Nhập nhanh tồn kho",
            f"'{prod['product_name']}' (tồn hiện tại: {prod['stock_quantity']})\n\n"
            "Nhập nhanh chỉ cộng số lượng, không ghi phiếu và không đổi giá vốn.\n"
            "Muốn ghi nhà cung cấp/giá nhập, dùng 'Lập phiếu nhập' ở màn Kho hàng.\n\nSố lượng nhập thêm:",
            minvalue=1, maxvalue=10000, parent=self.view)
        if not qty:
            return
        try:
            self.product_model.update_stock(prod_id, qty)
        except Exception as e:
            messagebox.showerror("Lỗi nhập kho", str(e))
            return
        self.ctx.log("Nhập nhanh tồn", f"{prod['sku']} +{qty} (tồn {prod['stock_quantity']} → {prod['stock_quantity'] + qty})")
        self.ctx.notify(f"Đã cộng {qty} vào tồn kho {prod['sku']}")
        self.ctx.refresh_alerts()
        self._select(prod_id)
        self.on_product_selected()

    def choose_product_image(self):
        filepath = filedialog.askopenfilename(
            title="Chọn hình ảnh sản phẩm",
            filetypes=[("Hình ảnh", "*.png;*.jpg;*.jpeg;*.webp;*.gif"), ("Tất cả tập tin", "*.*")])
        if not filepath:
            return
        sku = self.view.entry_sku.get().strip() or "prod"
        saved_name = save_uploaded_image(filepath, sku)
        if saved_name:
            self.view.update_image_preview(saved_name)
            self.ctx.notify("Đã chọn ảnh - bấm 'Lưu thay đổi' hoặc 'Thêm mới' để lưu", "info")

    def export_file(self):
        path = exporter.ask_save_path("Xuất danh sách sản phẩm", f"SanPham_{datetime.now():%Y%m%d}")
        if not path:
            return
        products = self.product_model.get_all(include_inactive=True)
        headers = ["SKU", "Tên sản phẩm", "Danh mục", "Nhà cung cấp", "Hãng", "Giá vốn", "Giá bán", "Tồn kho",
                   "Tồn tối thiểu", "BH (tháng)", "Yêu thích", "Trạng thái"]
        rows = [[p["sku"], p["product_name"], p["category_name"], p.get("supplier_name", ""), p.get("brand") or "",
                 float(p["import_price"]), float(p["selling_price"]), p["stock_quantity"], p.get("min_stock", 0),
                 p.get("warranty_months", 12), "★" if p.get("is_favorite") else "",
                 "Đang bán" if p.get("is_active") else "Ngừng KD"] for p in products]
        try:
            exporter.export_sheets(path, [("Sản phẩm", headers, rows)], title="DANH SÁCH SẢN PHẨM")
            self.ctx.notify(f"Đã xuất {len(products)} sản phẩm")
        except Exception as e:
            messagebox.showerror("Lỗi xuất file", str(e))

    # ------------------------------------------------------------------ danh mục
    def open_category_dialog(self):
        """Hộp thoại Quản lý Danh mục (Thêm, Sửa, Xóa)."""
        dlg, body = dialog_shell(self.view, "Quản lý danh mục sản phẩm", 600, 500)
        table = DataTable(body, columns=[("name", "Tên danh mục", 160, "w"), ("desc", "Mô tả", 290, "w"),
                                         ("count", "Số SP", 60, "center")], height=8, stretch="desc")
        table.pack(fill=tk.BOTH, expand=True)

        form = tk.Frame(body, bg=COLOR_BG)
        form.pack(fill=tk.X, pady=(GAP, 0))
        form.columnconfigure(1, weight=1)
        field_label(form, "Tên danh mục", True).grid(row=0, column=0, sticky="w", padx=(0, 8))
        entry_name = ttk.Entry(form)
        entry_name.grid(row=0, column=1, sticky="ew", pady=3)
        field_label(form, "Mô tả").grid(row=1, column=0, sticky="w", padx=(0, 8))
        entry_desc = ttk.Entry(form)
        entry_desc.grid(row=1, column=1, sticky="ew", pady=3)

        def reload():
            table.set_rows([(c["category_id"], (c["category_name"], c.get("description") or "", c.get("product_count", 0)))
                            for c in self.category_model.get_all()])

        def on_select(_e=None):
            c_id = table.selected_id()
            cat = self.category_model.get_by_id(c_id) if c_id else None
            if cat:
                entry_name.delete(0, tk.END)
                entry_name.insert(0, cat["category_name"])
                entry_desc.delete(0, tk.END)
                entry_desc.insert(0, cat.get("description") or "")

        table.tree.bind("<<TreeviewSelect>>", on_select)

        def run(action):
            try:
                action()
            except ValueError as ve:
                messagebox.showerror("Không hợp lệ", str(ve), parent=dlg)
                return
            except Exception as ex:
                messagebox.showerror("Lỗi hệ thống", str(ex), parent=dlg)
                return
            reload()
            self.load_data()

        def add():
            name = entry_name.get().strip()
            self.category_model.insert({"category_name": name, "description": entry_desc.get().strip()})
            self.ctx.log("Thêm danh mục", name)
            self.ctx.notify(f"Đã thêm danh mục {name}")

        def update():
            c_id = table.selected_id()
            if not c_id:
                raise ValueError("Chọn danh mục trong bảng để sửa!")
            name = entry_name.get().strip()
            self.category_model.update(c_id, {"category_name": name, "description": entry_desc.get().strip()})
            self.ctx.log("Sửa danh mục", name)
            self.ctx.notify("Đã cập nhật danh mục")

        def delete():
            c_id = table.selected_id()
            if not c_id:
                raise ValueError("Chọn danh mục cần xóa!")
            if messagebox.askyesno("Xác nhận", "Xóa danh mục này?", parent=dlg):
                self.category_model.delete(c_id)
                self.ctx.log("Xóa danh mục", f"ID {c_id}")
                entry_name.delete(0, tk.END)
                entry_desc.delete(0, tk.END)

        bar = tk.Frame(body, bg=COLOR_BG)
        bar.pack(fill=tk.X, pady=(GAP, 0))
        ttk.Button(bar, text="＋ Thêm", style="Primary.TButton", command=lambda: run(add)).pack(side=tk.LEFT)
        ttk.Button(bar, text="Lưu sửa", command=lambda: run(update)).pack(side=tk.LEFT, padx=GAP)
        ttk.Button(bar, text="Xóa", style="Danger.TButton", command=lambda: run(delete)).pack(side=tk.LEFT)
        ttk.Button(bar, text="Đóng", command=dlg.destroy).pack(side=tk.RIGHT)
        reload()
