"""
Controller Màn hình Bán hàng tại quầy - POS (pos_controller.py).
Xử lý tìm kiếm/quét SKU, giỏ hàng, kiểm tra tồn kho mới nhất, khách hàng tích điểm,
giảm giá theo %, tiền thừa và gọi Transaction lưu đơn hàng.
"""
import uuid
from datetime import datetime
from decimal import Decimal
from tkinter import messagebox, simpledialog

from config import BANK_ACCOUNT_NAME, BANK_ACCOUNT_NO, BANK_BIN, BANK_NAME
from models.category_model import CategoryModel
from models.customer_model import CustomerModel
from models.order_model import OrderModel
from models.product_model import ProductModel
from utils.qr_helper import build_vietqr_text, make_qr_image
from utils.validator import format_currency, parse_money, validate_phone
from views.pos_sales_view import PosSalesView, show_qr_dialog


class PosController:
    def __init__(self, view: PosSalesView, ctx):
        self.view = view
        self.ctx = ctx
        self.product_model = ProductModel()
        self.category_model = CategoryModel()
        self.customer_model = CustomerModel()
        self.order_model = OrderModel()

        self.cart: list[dict] = []
        self.current_customer: dict | None = None
        self._bind_events()

    def _bind_events(self):
        v = self.view
        v.entry_search.bind("<KeyRelease>", lambda e: self.search_products())   # gõ đến đâu lọc đến đó
        v.entry_search.bind("<Return>", lambda e: self.handle_search_enter())
        v.bind_category_change(self.search_products)
        v.chk_in_stock.config(command=self.search_products)
        v.btn_refresh_prods.config(command=self.load_data)
        v.bind_product_actions(on_select=lambda pid: None, on_add=self.add_to_cart)

        v.btn_qty_plus.config(command=self.increase_quantity)
        v.btn_qty_minus.config(command=self.decrease_quantity)
        v.btn_set_qty.config(command=self.set_quantity)
        v.btn_remove_cart_item.config(command=self.remove_cart_item)
        v.btn_clear_cart.config(command=self.clear_cart)
        v.tree_cart.bind("<Delete>", lambda e: self.remove_cart_item())

        v.btn_find_cust.config(command=self.lookup_customer)
        v.entry_cust_phone.bind("<Return>", lambda e: self.lookup_customer())
        v.entry_cust_phone.bind("<KeyRelease>", self.on_customer_phone_changed)
        v.entry_discount.bind("<KeyRelease>", lambda e: self.recalculate_totals())
        v.entry_cash.bind("<KeyRelease>", lambda e: self.recalculate_totals())
        v.on_payment_change = self.recalculate_totals
        v.btn_checkout.config(command=self.handle_checkout)

    # ------------------------------------------------------------------ sản phẩm
    def load_data(self):
        categories = [c["category_name"] for c in self.category_model.get_all()]
        self.view.populate_categories(categories)
        self.search_products()

    def focus_search(self):
        self.view.focus_search()

    def search_products(self):
        kw, cat_name = self.view.get_search_criteria()
        cat_id = None
        if cat_name and cat_name != "Tất cả":
            cat = self.category_model.get_by_name(cat_name)
            cat_id = cat["category_id"] if cat else None
        products = self.product_model.search_products(keyword=kw, category_id=cat_id,
                                                      in_stock_only=self.view.var_in_stock.get())
        self.view.populate_products(products)

    def handle_search_enter(self):
        """Máy quét mã vạch gõ SKU + Enter: nếu khớp đúng một SKU thì thêm thẳng vào giỏ."""
        kw, _ = self.view.get_search_criteria()
        product = self.product_model.get_by_sku(kw) if kw else None
        if product and product.get("is_active"):
            if self.add_to_cart(product["product_id"]):
                self.view.clear_search()
                self.search_products()
            return
        self.search_products()

    # ------------------------------------------------------------------ giỏ hàng
    def _find_cart_item(self, product_id: int) -> dict | None:
        return next((i for i in self.cart if i["product_id"] == product_id), None)

    def _latest_stock(self, product_id: int) -> int:
        prod = self.product_model.get_by_id(product_id)
        return prod["stock_quantity"] if prod else 0

    def add_to_cart(self, product_id: int) -> bool:
        """Thêm 1 chiếc vào giỏ, kiểm tra tồn kho mới nhất trong CSDL."""
        product = self.product_model.get_by_id(product_id)
        if not product or not product.get("is_active"):
            messagebox.showwarning("Không bán được", "Sản phẩm không tồn tại hoặc đã ngừng kinh doanh!")
            return False
        stock = product["stock_quantity"]
        item = self._find_cart_item(product_id)
        current_qty = item["quantity"] if item else 0
        if stock <= 0:
            messagebox.showerror("Hết hàng", f"'{product['product_name']}' đã hết hàng trong kho!")
            return False
        if current_qty + 1 > stock:
            messagebox.showerror("Không đủ tồn kho", f"Kho chỉ còn {stock} chiếc '{product['product_name']}'!")
            return False

        if item:
            item["quantity"] += 1
            item["stock_quantity"] = stock
        else:
            self.cart.append({
                "product_id": product_id,
                "sku": product["sku"],
                "product_name": product["product_name"],
                "unit_price": Decimal(str(product["selling_price"])),
                "quantity": 1,
                "stock_quantity": stock,
            })
        self._update_cart_display()
        self.view.tree_cart.selection_set(str(product_id))
        return True

    def _change_quantity(self, product_id: int, new_qty: int):
        item = self._find_cart_item(product_id)
        if not item:
            return
        if new_qty <= 0:
            self.cart.remove(item)
        else:
            stock = self._latest_stock(product_id)
            if new_qty > stock:
                messagebox.showerror("Chặn vượt tồn kho", f"'{item['product_name']}' chỉ còn {stock} chiếc trong kho!")
                return
            item["quantity"] = new_qty
            item["stock_quantity"] = stock
        self._update_cart_display()

    def increase_quantity(self):
        pid = self.view.get_selected_cart_product_id()
        item = self._find_cart_item(pid) if pid else None
        if item:
            self._change_quantity(pid, item["quantity"] + 1)

    def decrease_quantity(self):
        pid = self.view.get_selected_cart_product_id()
        item = self._find_cart_item(pid) if pid else None
        if item:
            self._change_quantity(pid, item["quantity"] - 1)

    def set_quantity(self):
        pid = self.view.get_selected_cart_product_id()
        item = self._find_cart_item(pid) if pid else None
        if not item:
            messagebox.showinfo("Hướng dẫn", "Chọn một dòng trong giỏ hàng để đổi số lượng.")
            return
        qty = simpledialog.askinteger("Đổi số lượng", f"Số lượng '{item['product_name']}':",
                                      initialvalue=item["quantity"], minvalue=0, maxvalue=9999, parent=self.view)
        if qty is not None:
            self._change_quantity(pid, qty)

    def remove_cart_item(self):
        pid = self.view.get_selected_cart_product_id()
        if pid:
            self.cart = [i for i in self.cart if i["product_id"] != pid]
            self._update_cart_display()

    def clear_cart(self):
        if self.cart and messagebox.askyesno("Xác nhận", "Xóa toàn bộ giỏ hàng hiện tại?"):
            self.cart.clear()
            self.view.reset_discount()
            self._update_cart_display()

    # ------------------------------------------------------------------ khách hàng
    def on_customer_phone_changed(self, event=None):
        """Sửa SĐT khác khách đã tra cứu thì bỏ liên kết khách cũ (tránh ghi đơn nhầm khách)."""
        if self.current_customer and self.view.get_customer_phone_input() != self.current_customer.get("phone", ""):
            self.current_customer = None
            self.view.clear_customer_link()

    def _show_customer(self, cust: dict):
        self.current_customer = cust
        self.view.set_customer_info(cust["full_name"], cust.get("loyalty_points", 0),
                                    int(cust.get("order_count") or 0), cust.get("total_spent") or 0,
                                    bool(cust.get("is_vip")))

    def lookup_customer(self):
        phone = self.view.get_customer_phone_input()
        if not phone:
            self.current_customer = None
            self.view.reset_customer_info()
            return
        if not validate_phone(phone):
            messagebox.showwarning("Số điện thoại không hợp lệ",
                                   "Vui lòng nhập số điện thoại Việt Nam gồm 10 chữ số (Ví dụ: 0988123456)!")
            return
        cust = self.customer_model.get_by_phone(phone)
        if cust:
            self._show_customer(cust)
            return
        if messagebox.askyesno("Khách hàng mới", f"SĐT '{phone}' chưa có trong hệ thống.\nĐăng ký khách hàng mới?"):
            name = simpledialog.askstring("Đăng ký khách mới", "Họ và tên khách hàng:", parent=self.view)
            if name and name.strip():
                try:
                    cust_id = self.customer_model.insert({"phone": phone, "full_name": name.strip(), "loyalty_points": 0})
                    self._show_customer(self.customer_model.get_by_id(cust_id))
                    self.ctx.log("Thêm khách hàng", f"{name.strip()} - {phone} (tại quầy)")
                    self.ctx.notify(f"Đã đăng ký khách hàng {name.strip()}")
                except Exception as e:
                    messagebox.showerror("Lỗi", str(e))
        else:
            self.current_customer = None
            self.view.clear_customer_link()

    # ------------------------------------------------------------------ tiền
    def get_discount_percent(self):
        """Đọc % giảm giá. Trả về None nếu nhập sai (không phải số hoặc ngoài 0-100)."""
        raw = self.view.get_discount_input().replace(",", ".") or "0"
        try:
            percent = float(raw)
        except ValueError:
            return None
        if percent < 0 or percent > 100:
            return None
        return percent

    def recalculate_totals(self):
        """Tính tạm tính, tiền giảm = tạm tính x % giảm, tổng phải trả và tiền thừa."""
        subtotal = sum((i["quantity"] * i["unit_price"] for i in self.cart), Decimal(0))
        percent = self.get_discount_percent()
        if percent is None:
            discount = Decimal(0)
        else:
            # làm tròn tới đồng
            discount = (subtotal * Decimal(str(percent)) / 100).quantize(Decimal("1"))
        final_total = subtotal - discount
        self.view.update_totals(float(subtotal), float(discount), float(final_total))
        if percent is None:
            self.view.set_discount_error("Nhập 0-100")

        cash_raw = self.view.get_cash_input()
        if self.view.get_payment_method() == "Tiền mặt" and cash_raw:
            try:
                cash = parse_money(cash_raw)
                diff = cash - final_total
                if diff >= 0:
                    self.view.set_change_text(f"Tiền thừa {format_currency(diff)}", ok=True)
                else:
                    self.view.set_change_text(f"Còn thiếu {format_currency(-diff)}", ok=False)
            except ValueError:
                self.view.set_change_text("Số tiền không hợp lệ", ok=False)
        else:
            self.view.set_change_text("")
        return subtotal, discount, final_total

    def _update_cart_display(self):
        self.view.populate_cart(self.cart)
        self.recalculate_totals()

    # ------------------------------------------------------------------ thanh toán
    def handle_checkout(self):
        if not self.cart:
            messagebox.showwarning("Giỏ hàng rỗng", "Vui lòng thêm sản phẩm vào giỏ hàng trước khi thanh toán!")
            return
        if self.get_discount_percent() is None:
            messagebox.showwarning("Giảm giá không hợp lệ", "Giảm giá phải là số từ 0 đến 100 (%).")
            return
        subtotal, discount, final_total = self.recalculate_totals()

        payment = self.view.get_payment_method()
        cash_given = None   # tiền khách đưa, chỉ có khi trả tiền mặt
        if payment == "Tiền mặt":
            cash_raw = self.view.get_cash_input()
            try:
                # Để trống nghĩa là khách đưa vừa đủ
                cash_given = parse_money(cash_raw) if cash_raw else final_total
            except ValueError:
                messagebox.showwarning("Tiền khách đưa", "Số tiền khách đưa không hợp lệ.")
                return
            if cash_given < final_total:
                messagebox.showwarning("Thiếu tiền", "Số tiền khách đưa chưa đủ để thanh toán đơn hàng.")
                return

        customer_text = self.current_customer["full_name"] if self.current_customer else "Khách lẻ"
        order_code = f"HD{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"

        if payment == "Chuyển khoản QR":
            # Hiện mã QR, chỉ lưu đơn khi thu ngân xác nhận đã nhận được tiền
            qr_text = build_vietqr_text(BANK_BIN, BANK_ACCOUNT_NO, final_total, order_code)
            paid = show_qr_dialog(self.view, make_qr_image(qr_text), format_currency(final_total),
                                  BANK_NAME, BANK_ACCOUNT_NO, BANK_ACCOUNT_NAME, order_code)
            if not paid:
                return
        else:
            message = (f"Khách hàng: {customer_text}\nSố mặt hàng: {sum(i['quantity'] for i in self.cart)}\n"
                       f"Hình thức: {payment}\n\nTổng thanh toán: {format_currency(final_total)}")
            if cash_given is not None:
                message += (f"\nKhách đưa: {format_currency(cash_given)}"
                            f"\nTiền thừa trả khách: {format_currency(cash_given - final_total)}")
            if not messagebox.askyesno("Xác nhận thanh toán", message):
                return

        order_data = {
            "order_code": order_code,
            "customer_id": self.current_customer["customer_id"] if self.current_customer else None,
            "user_id": self.ctx.user_id,
            "total_amount": subtotal,
            "discount_amount": discount,
            "final_amount": final_total,
            "payment_method": payment,
        }
        ok, msg, order_id = self.order_model.create_order_transaction(order_data, self.cart)
        if not ok:
            messagebox.showerror("Lỗi thanh toán", msg)
            self.search_products()
            return

        self.ctx.log("Thanh toán", f"{order_code} · {customer_text} · {format_currency(final_total)}")
        self.ctx.notify(f"Đã thanh toán {order_code} · {format_currency(final_total)}")
        self.ctx.refresh_alerts()

        if messagebox.askyesno("Thanh toán thành công", f"Đã lưu hóa đơn {order_code}.\nXem và in hóa đơn ngay?"):
            order_info = self.order_model.get_by_id(order_id)
            details = self.order_model.get_order_details(order_id)
            if order_info:
                if cash_given is not None:
                    order_info["cash_given"] = cash_given   # để in "Khách đưa / Tiền thừa" lên hóa đơn
                from views.order_history_view import show_receipt_dialog
                show_receipt_dialog(self.view, order_info, details)

        self.cart.clear()
        self.view.reset_discount()
        self.view.reset_payment_method()
        self._update_cart_display()
        self.current_customer = None
        self.view.reset_customer_info()
        self.search_products()
