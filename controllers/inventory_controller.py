"""
Controller Kho hàng (inventory_controller.py): cảnh báo tồn kho, nhập nhanh, lập phiếu nhập
(giá vốn bình quân gia quyền) và lịch sử nhập hàng.
"""
from decimal import Decimal
from tkinter import messagebox, simpledialog

from models.product_model import ProductModel
from models.purchase_model import PurchaseModel, weighted_average_cost
from models.supplier_model import SupplierModel
from utils.validator import format_currency, parse_date, parse_money, remove_accents
from views.inventory_view import InventoryView


class InventoryController:
    def __init__(self, view: InventoryView, ctx):
        self.view = view
        self.ctx = ctx
        self.product_model = ProductModel()
        self.purchase_model = PurchaseModel()
        self.supplier_model = SupplierModel()
        self.lines: list[dict] = []
        self._product_labels: dict[str, dict] = {}
        self._suppliers: list[dict] = []
        self._bind_events()

    def _bind_events(self):
        v = self.view
        v.btn_quick_restock.config(command=self.quick_restock)
        v.btn_to_receipt.config(command=self.prepare_receipt_from_low)
        v.low_table.tree.bind("<Double-1>", lambda e: self.prepare_receipt_from_low())
        v.cbo_product.bind("<<ComboboxSelected>>", lambda e: self.on_product_chosen())
        v.cbo_product.bind("<KeyRelease>", self.filter_product_choices)
        v.btn_add_line.config(command=self.add_line)
        v.entry_unit_cost.bind("<Return>", lambda e: self.add_line())
        v.btn_remove_line.config(command=self.remove_line)
        v.btn_clear_lines.config(command=self.clear_lines)
        v.btn_create_receipt.config(command=self.create_receipt)
        v.btn_history_search.config(command=self.load_history)
        v.entry_history_kw.bind("<Return>", lambda e: self.load_history())
        v.entry_history_kw.bind("<KeyRelease>", lambda e: self.load_history())   # gõ đến đâu lọc đến đó
        v.cbo_history_supplier.bind("<<ComboboxSelected>>", lambda e: self.load_history())
        v.history_dates.on_change = self.load_history
        v.history_table.tree.bind("<Double-1>", lambda e: self.show_history_details())

    # ------------------------------------------------------------------ nạp dữ liệu
    def load_data(self):
        products = self.product_model.get_all(include_inactive=False)
        low = [p for p in products if p["stock_quantity"] <= (p.get("min_stock") or 0)]
        out = [p for p in products if p["stock_quantity"] <= 0]
        units = sum(p["stock_quantity"] for p in products if p["stock_quantity"] > 0)
        value = sum((Decimal(str(p["import_price"])) * max(p["stock_quantity"], 0) for p in products), Decimal(0))
        self.view.set_tiles(len(low), len(out), units, value)
        self.view.populate_low_stock(self.product_model.get_low_stock())

        self._product_labels = {f"{p['sku']} · {p['product_name']}": p for p in products}
        self.view.set_product_choices(list(self._product_labels))
        self._suppliers = self.supplier_model.get_all()
        self.view.set_suppliers([s["company_name"] for s in self._suppliers])
        self.load_history()

    def on_navigate(self, product_id: int = None, **_):
        if product_id:
            self._prefill_product(product_id)

    # ------------------------------------------------------------------ tab sắp hết
    def quick_restock(self):
        prod_id = self.view.low_table.selected_id()
        if not prod_id:
            messagebox.showwarning("Chưa chọn", "Chọn sản phẩm trong danh sách sắp hết hàng!")
            return
        prod = self.product_model.get_by_id(prod_id)
        qty = simpledialog.askinteger("Nhập nhanh", f"'{prod['product_name']}' đang tồn {prod['stock_quantity']}.\n"
                                                    "Nhập nhanh chỉ cộng số lượng, không ghi phiếu.\n\nSố lượng:",
                                      minvalue=1, maxvalue=10000, parent=self.view)
        if not qty:
            return
        self.product_model.update_stock(prod_id, qty)
        self.ctx.log("Nhập nhanh tồn", f"{prod['sku']} +{qty}")
        self.ctx.notify(f"Đã cộng {qty} vào tồn kho {prod['sku']}")
        self.ctx.refresh_alerts()
        self.load_data()

    def prepare_receipt_from_low(self):
        prod_id = self.view.low_table.selected_id()
        if not prod_id:
            messagebox.showwarning("Chưa chọn", "Chọn sản phẩm cần lập phiếu nhập!")
            return
        self._prefill_product(prod_id)

    def _prefill_product(self, prod_id: int):
        prod = self.product_model.get_by_id(prod_id)
        if not prod:
            return
        label = f"{prod['sku']} · {prod['product_name']}"
        self.view.cbo_product.set(label)
        need = max((prod.get("min_stock") or 0) * 2 - prod["stock_quantity"], 1)
        self.view.spin_qty.set(need)
        self.view.entry_unit_cost.delete(0, "end")
        self.view.entry_unit_cost.insert(0, format_currency(prod["import_price"]).replace(" đ", ""))
        if prod.get("supplier_name") in self.view.cbo_supplier["values"]:
            self.view.cbo_supplier.set(prod["supplier_name"])
        self.on_product_chosen()
        self.view.notebook.select(self.view.tab_receipt)

    # ------------------------------------------------------------------ tab lập phiếu
    def filter_product_choices(self, event=None):
        if event is not None and event.keysym in ("Return", "Down", "Up", "Escape"):
            return
        kw = remove_accents(self.view.cbo_product.get())
        labels = [lbl for lbl in self._product_labels if kw in remove_accents(lbl)] if kw else list(self._product_labels)
        self.view.set_product_choices(labels)

    def on_product_chosen(self):
        prod = self._product_labels.get(self.view.cbo_product.get())
        if not prod:
            self.view.lbl_product_hint.config(text="")
            return
        prod = self.product_model.get_by_id(prod["product_id"]) or prod
        self.view.lbl_product_hint.config(
            text=f"Tồn hiện tại {prod['stock_quantity']} · giá vốn {format_currency(prod['import_price'])} · "
                 f"giá bán {format_currency(prod['selling_price'])} · NCC: {prod.get('supplier_name', '')}")
        if not self.view.entry_unit_cost.get().strip():
            self.view.entry_unit_cost.insert(0, format_currency(prod["import_price"]).replace(" đ", ""))

    def _refresh_lines(self):
        # Tính giá vốn dự kiến sau nhập (bình quân gia quyền) cho từng dòng để người lập phiếu thấy trước
        for ln in self.lines:
            prod = self.product_model.get_by_id(ln["product_id"])
            ln["stock"] = prod["stock_quantity"]
            ln["new_cost"] = weighted_average_cost(prod["stock_quantity"], prod["import_price"], ln["quantity"], ln["unit_cost"])
        self.view.populate_lines(self.lines)

    def add_line(self):
        prod = self._product_labels.get(self.view.cbo_product.get())
        if not prod:
            messagebox.showwarning("Chưa chọn sản phẩm", "Chọn sản phẩm từ danh sách gợi ý!")
            return
        try:
            qty = int(self.view.spin_qty.get())
            if qty <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Số lượng", "Số lượng nhập phải là số nguyên dương!")
            return
        try:
            unit_cost = parse_money(self.view.entry_unit_cost.get())
            if unit_cost <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Giá nhập", "Giá nhập phải là số dương (ví dụ 25.000.000)!")
            return

        existing = next((ln for ln in self.lines if ln["product_id"] == prod["product_id"]), None)
        if existing:
            existing["quantity"] += qty
            existing["unit_cost"] = unit_cost
        else:
            self.lines.append({"product_id": prod["product_id"], "sku": prod["sku"], "product_name": prod["product_name"],
                               "quantity": qty, "unit_cost": unit_cost})
        self._refresh_lines()
        self.view.cbo_product.set("")
        self.view.entry_unit_cost.delete(0, "end")
        self.view.spin_qty.set(1)
        self.view.lbl_product_hint.config(text="")
        self.view.cbo_product.focus_set()

    def remove_line(self):
        pid = self.view.lines_table.selected_id()
        if pid:
            self.lines = [ln for ln in self.lines if ln["product_id"] != pid]
            self._refresh_lines()

    def clear_lines(self):
        if self.lines and messagebox.askyesno("Xác nhận", "Xóa toàn bộ các dòng của phiếu đang lập?"):
            self.lines.clear()
            self.view.entry_note.delete(0, "end")
            self._refresh_lines()

    def create_receipt(self):
        if not self.lines:
            messagebox.showwarning("Phiếu trống", "Thêm ít nhất một dòng sản phẩm trước khi tạo phiếu!")
            return
        sup = next((s for s in self._suppliers if s["company_name"] == self.view.cbo_supplier.get()), None)
        if not sup:
            messagebox.showwarning("Nhà cung cấp", "Chọn nhà cung cấp cho phiếu nhập!")
            return
        total = sum((ln["quantity"] * ln["unit_cost"] for ln in self.lines), Decimal(0))
        if not messagebox.askyesno("Xác nhận tạo phiếu nhập",
                                   f"Nhà cung cấp: {sup['company_name']}\nSố dòng: {len(self.lines)} · "
                                   f"Số máy: {sum(ln['quantity'] for ln in self.lines)}\nTổng tiền: {format_currency(total)}\n\n"
                                   "Tồn kho sẽ được cộng và giá vốn tính lại theo bình quân gia quyền."):
            return
        ok, msg, receipt_id = self.purchase_model.create_receipt(sup["supplier_id"], self.ctx.user_id, self.lines,
                                                                 self.view.entry_note.get())
        if not ok:
            messagebox.showerror("Lỗi", msg)
            return
        warn = [ln["product_name"] for ln in self.lines
                if (p := self.product_model.get_by_id(ln["product_id"])) and p["import_price"] > p["selling_price"]]
        receipt = self.purchase_model.get_by_id(receipt_id)
        self.ctx.log("Lập phiếu nhập", f"{receipt['receipt_code']} · {sup['company_name']} · {format_currency(total)}")
        self.ctx.notify(msg)
        if warn:
            messagebox.showwarning("Giá vốn cao hơn giá bán",
                                   "Sau khi nhập, giá vốn đã cao hơn giá bán của:\n• " + "\n• ".join(warn) +
                                   "\n\nHãy cập nhật lại giá bán ở màn Sản phẩm.")
        self.lines.clear()
        self.view.entry_note.delete(0, "end")
        self.ctx.refresh_alerts()
        self.load_data()
        self.view.populate_lines([])
        self.view.notebook.select(self.view.tab_history)

    # ------------------------------------------------------------------ tab lịch sử
    def load_history(self):
        try:
            start = parse_date(self.view.history_dates.get_texts()[0])
            end = parse_date(self.view.history_dates.get_texts()[1])
        except ValueError as e:
            messagebox.showwarning("Ngày không hợp lệ", str(e))
            return
        sup_name = self.view.cbo_history_supplier.get()
        sup = next((s for s in self._suppliers if s["company_name"] == sup_name), None)
        receipts = self.purchase_model.get_all(from_date=start, to_date=end, keyword=self.view.entry_history_kw.get(),
                                               supplier_id=sup["supplier_id"] if sup else None)
        self.view.populate_history(receipts)

    def show_history_details(self):
        rid = self.view.history_table.selected_id()
        if not rid:
            return
        receipt = self.purchase_model.get_by_id(rid)
        if receipt:
            self.view.show_receipt_details(receipt, self.purchase_model.get_details(rid))
