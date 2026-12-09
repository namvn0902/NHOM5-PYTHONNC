"""
Controller Hóa đơn & Bảo hành (order_controller.py):
lọc hóa đơn, xem chi tiết, in, hủy đơn, hoàn trả một phần, tra cứu bảo hành và xuất danh sách.
"""
from datetime import datetime
from decimal import Decimal
from tkinter import messagebox, simpledialog

from models.order_model import STATUS_CANCELLED, STATUS_COMPLETED, STATUS_LABELS, OrderModel
from utils import exporter
from utils.validator import format_currency, format_datetime, parse_date
from views.order_history_view import OrderHistoryView

STATUS_MAP = {"Tất cả": None, "Hoàn tất": STATUS_COMPLETED, "Đã hủy": STATUS_CANCELLED}
REFUND_ROLES = ("ADMIN", "SALES")   # chỉ quản trị và thu ngân được hủy đơn, hoàn trả (thủ kho chỉ xem)


class OrderController:
    def __init__(self, view: OrderHistoryView, ctx):
        self.view = view
        self.ctx = ctx
        self.order_model = OrderModel()
        self._orders: list[dict] = []
        self._bind_events()
        if ctx.role not in REFUND_ROLES:
            # Ẩn nút Hủy đơn và Hoàn trả với thủ kho
            self.view.btn_cancel_order.pack_forget()
            self.view.btn_return_item.pack_forget()

    def _can_refund(self) -> bool:
        """Kiểm tra quyền thêm một lần nữa trước khi hủy đơn / hoàn trả."""
        if self.ctx.role in REFUND_ROLES:
            return True
        messagebox.showwarning("Không có quyền", "Thủ kho chỉ được xem hóa đơn, không được hủy đơn hay hoàn trả.")
        return False

    def _bind_events(self):
        v = self.view
        v.btn_search.config(command=self.search_orders)
        v.btn_refresh.config(command=self.search_orders)
        v.entry_keyword.bind("<Return>", lambda e: self.search_orders())
        v.entry_keyword.bind("<KeyRelease>", lambda e: self.search_orders())   # gõ đến đâu lọc đến đó
        v.status_choice.command = lambda _value: self.search_orders()
        v.date_bar.on_change = self.search_orders
        v.tree_orders.bind("<<TreeviewSelect>>", self.on_order_selected)
        v.tree_orders.bind("<Double-1>", lambda e: self.view_receipt())
        v.btn_view_receipt.config(command=self.view_receipt)
        v.btn_cancel_order.config(command=self.cancel_order)
        v.btn_return_item.config(command=self.return_item)
        v.btn_check_warranty.config(command=self.check_warranty)
        v.entry_warranty.bind("<Return>", lambda e: self.check_warranty())
        v.btn_export.config(command=self.export_orders)

    def load_data(self):
        self.search_orders()

    def on_navigate(self, keyword: str = "", **_):
        """Được gọi khi màn khác chuyển sang (ví dụ mở đơn của một khách)."""
        if keyword:
            self.view.entry_keyword.delete(0, "end")
            self.view.entry_keyword.insert(0, keyword)
            self.view.date_bar.apply_preset("all", notify=False)
            self.search_orders()

    def _date_range(self):
        start_text, end_text = self.view.date_bar.get_texts()
        return parse_date(start_text), parse_date(end_text)

    def search_orders(self):
        try:
            start, end = self._date_range()
        except ValueError as e:
            messagebox.showwarning("Ngày không hợp lệ", str(e))
            return
        self._orders = self.order_model.get_all(from_date=start, to_date=end, keyword=self.view.get_search_keyword(),
                                                status=STATUS_MAP.get(self.view.get_status_filter()))
        self.view.populate_orders(self._orders)
        done = [o for o in self._orders if o["status"] == STATUS_COMPLETED]
        revenue = sum((Decimal(str(o["final_amount"])) - Decimal(str(o["refunded_amount"])) for o in done), Decimal(0))
        self.view.set_summary(f"{len(self._orders)} hóa đơn · {len(done)} hoàn tất · thực thu {format_currency(revenue)}")
        self.view.populate_details([])

    def on_order_selected(self, event=None):
        order_id = self.view.get_selected_order_id()
        if not order_id:
            return
        self.view.populate_details(self.order_model.get_order_details(order_id), self.order_model.get_by_id(order_id))

    def view_receipt(self):
        order_id = self.view.get_selected_order_id()
        if not order_id:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn một hóa đơn để xem!")
            return
        order_info = self.order_model.get_by_id(order_id)
        if order_info:
            self.view.show_receipt_dialog(order_info, self.order_model.get_order_details(order_id))

    def _reload_keep_selection(self, order_id: int):
        self.search_orders()
        if self.view.tree_orders.exists(str(order_id)):
            self.view.tree_orders.selection_set(str(order_id))
            self.view.tree_orders.see(str(order_id))
            self.on_order_selected()

    def cancel_order(self):
        if not self._can_refund():
            return
        order_id = self.view.get_selected_order_id()
        if not order_id:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn hóa đơn cần hủy!")
            return
        order = self.order_model.get_by_id(order_id)
        if order["status"] == STATUS_CANCELLED:
            messagebox.showinfo("Đã hủy", "Hóa đơn này đã được hủy trước đó.")
            return
        if not messagebox.askyesno(
                "Xác nhận hủy hóa đơn",
                f"Hủy hóa đơn {order['order_code']} ({format_currency(order['final_amount'])})?\n\n"
                "• Tồn kho các sản phẩm (phần chưa hoàn trả) được cộng trả lại.\n"
                "• Điểm tích lũy của khách được trừ tương ứng.\n"
                "• Hóa đơn vẫn được lưu với trạng thái 'Đã hủy' và không tính vào doanh thu."):
            return
        ok, msg = self.order_model.cancel_order(order_id)
        if not ok:
            messagebox.showerror("Không thể hủy", msg)
            return
        self.ctx.log("Hủy hóa đơn", f"{order['order_code']} · {format_currency(order['final_amount'])}")
        self.ctx.notify(msg)
        self.ctx.refresh_alerts()
        self._reload_keep_selection(order_id)

    def return_item(self):
        if not self._can_refund():
            return
        order_id = self.view.get_selected_order_id()
        detail_id = self.view.get_selected_detail_id()
        if not order_id or not detail_id:
            messagebox.showwarning("Chưa chọn", "Chọn hóa đơn, sau đó chọn dòng sản phẩm cần hoàn trả ở bảng chi tiết.")
            return
        order = self.order_model.get_by_id(order_id)
        if order["status"] != STATUS_COMPLETED:
            messagebox.showwarning("Không thể hoàn trả", "Hóa đơn đã hủy, không thể hoàn trả.")
            return
        line = next((d for d in self.order_model.get_order_details(order_id) if d["detail_id"] == detail_id), None)
        if not line:
            return
        remain = line["quantity"] - line["returned_qty"]
        if remain <= 0:
            messagebox.showinfo("Đã hoàn hết", "Dòng sản phẩm này đã được hoàn trả toàn bộ.")
            return
        qty = simpledialog.askinteger("Hoàn trả sản phẩm",
                                      f"{line['product_name']}\nĐã mua {line['quantity']}, còn có thể trả {remain}.\n\n"
                                      "Số lượng khách trả lại:", initialvalue=remain, minvalue=1, maxvalue=remain,
                                      parent=self.view)
        if not qty:
            return
        ok, msg, refund = self.order_model.return_item(order_id, detail_id, qty)
        if not ok:
            messagebox.showerror("Hoàn trả thất bại", msg)
            return
        self.ctx.log("Hoàn trả hàng", f"{order['order_code']} · {qty} x {line['product_name']} · hoàn {format_currency(refund)}")
        messagebox.showinfo("Hoàn trả thành công", f"{msg}\nSố tiền hoàn cho khách: {format_currency(refund)}\n"
                                                   "(đã chia theo tỷ lệ giảm giá của hóa đơn)")
        self.ctx.refresh_alerts()
        self._reload_keep_selection(order_id)

    def check_warranty(self):
        ident = self.view.get_warranty_search()
        if not ident:
            messagebox.showwarning("Thiếu thông tin", "Nhập số điện thoại khách hoặc mã hóa đơn để tra cứu bảo hành!")
            return
        self.view.populate_warranty(self.order_model.check_warranty_by_identifier(ident), ident)

    def export_orders(self):
        if not self._orders:
            messagebox.showinfo("Không có dữ liệu", "Danh sách đang lọc không có hóa đơn nào để xuất.")
            return
        path = exporter.ask_save_path("Xuất danh sách hóa đơn", f"DanhSachHoaDon_{datetime.now():%Y%m%d}")
        if not path:
            return
        headers = ["Mã hóa đơn", "Thời gian", "Khách hàng", "SĐT", "Thu ngân", "Tổng tiền hàng", "Giảm giá",
                   "Thanh toán", "Đã hoàn", "Thực thu", "Hình thức", "Trạng thái"]
        rows = []
        for o in self._orders:
            net = float(o["final_amount"]) - float(o["refunded_amount"]) if o["status"] == STATUS_COMPLETED else 0
            rows.append([o["order_code"], format_datetime(o["order_date"]), o.get("customer_name") or "Khách lẻ",
                         o.get("customer_phone") or "", o.get("staff_name") or "", float(o["total_amount"]),
                         float(o["discount_amount"]), float(o["final_amount"]), float(o["refunded_amount"]), net,
                         o.get("payment_method"), STATUS_LABELS.get(o["status"], o["status"])])
        rows.append(["TỔNG", "", "", "", "", "", "", "", "", sum(r[9] for r in rows), "", ""])
        try:
            exporter.export_sheets(path, [("Hóa đơn", headers, rows)], title="DANH SÁCH HÓA ĐƠN")
            self.ctx.notify(f"Đã xuất {len(self._orders)} hóa đơn")
        except Exception as e:
            messagebox.showerror("Lỗi xuất file", str(e))
