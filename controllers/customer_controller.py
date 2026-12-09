"""
Controller Quản lý Khách hàng (customer_controller.py).
"""
from datetime import datetime
from tkinter import messagebox

from models.customer_model import CustomerModel
from models.order_model import OrderModel
from utils import exporter
from utils.validator import format_datetime
from views.customer_view import CustomerView
from views.order_history_view import show_receipt_dialog


class CustomerController:
    def __init__(self, view: CustomerView, ctx):
        self.view = view
        self.ctx = ctx
        self.customer_model = CustomerModel()
        self.order_model = OrderModel()
        self._bind_events()

    def _bind_events(self):
        v = self.view
        v.btn_search.config(command=self.search_customers)
        v.entry_search.bind("<Return>", lambda e: self.search_customers())
        v.entry_search.bind("<KeyRelease>", lambda e: self.search_customers())   # gõ đến đâu lọc đến đó
        v.chk_vip.config(command=self.search_customers)
        v.btn_refresh.config(command=self.load_data)
        v.tree.bind("<<TreeviewSelect>>", self.on_customer_selected)
        v.tree.bind("<Double-1>", lambda e: self.show_history())
        v.btn_add.config(command=self.add_customer)
        v.btn_update.config(command=self.update_customer)
        v.btn_delete.config(command=self.delete_customer)
        v.btn_clear.config(command=self.clear_form)
        v.btn_history.config(command=self.show_history)
        v.btn_export.config(command=self.export_file)

    def load_data(self):
        self.search_customers()

    def search_customers(self):
        self.view.populate_table(self.customer_model.search_customers(self.view.get_search_keyword(),
                                                                      vip_only=self.view.var_vip_only.get()))

    def on_customer_selected(self, event=None):
        cust_id = self.view.get_selected_customer_id()
        cust = self.customer_model.get_by_id(cust_id) if cust_id else None
        if cust:
            self.view.set_form_data(cust)

    def _reselect(self, cust_id: int):
        self.search_customers()
        if self.view.tree.exists(str(cust_id)):
            self.view.tree.selection_set(str(cust_id))
            self.view.tree.see(str(cust_id))

    def add_customer(self):
        data = self.view.get_form_data()
        if not data["phone"] or not data["full_name"]:
            messagebox.showwarning("Thiếu dữ liệu", "Số điện thoại và Họ tên không được để trống!")
            return
        try:
            cust_id = self.customer_model.insert(data)
        except ValueError as e:
            messagebox.showerror("Dữ liệu chưa hợp lệ", str(e))
            return
        except Exception as e:
            messagebox.showerror("Lỗi hệ thống", str(e))
            return
        self.ctx.log("Thêm khách hàng", f"{data['full_name']} - {data['phone']}")
        self.ctx.notify(f"Đã thêm khách hàng {data['full_name']}")
        self._reselect(cust_id)

    def update_customer(self):
        cust_id = self.view.get_selected_customer_id()
        if not cust_id:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn khách hàng trong bảng để sửa!")
            return
        data = self.view.get_form_data()
        try:
            self.customer_model.update(cust_id, data)
        except ValueError as e:
            messagebox.showerror("Dữ liệu chưa hợp lệ", str(e))
            return
        except Exception as e:
            messagebox.showerror("Lỗi hệ thống", str(e))
            return
        self.ctx.log("Sửa khách hàng", f"{data['full_name']} - {data['phone']}")
        self.ctx.notify("Đã lưu hồ sơ khách hàng")
        self._reselect(cust_id)

    def delete_customer(self):
        cust_id = self.view.get_selected_customer_id()
        if not cust_id:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn khách hàng cần xóa!")
            return
        cust = self.customer_model.get_by_id(cust_id)
        if not messagebox.askyesno("Xác nhận", f"Xóa hồ sơ khách hàng '{cust['full_name']}'?"):
            return
        try:
            self.customer_model.delete(cust_id)
        except ValueError as e:
            messagebox.showwarning("Không thể xóa khách hàng", str(e))
            return
        except Exception as e:
            messagebox.showerror("Lỗi", f"Không thể xóa khách hàng: {e}")
            return
        self.ctx.log("Xóa khách hàng", f"{cust['full_name']} - {cust['phone']}")
        self.ctx.notify("Đã xóa khách hàng")
        self.load_data()
        self.view.clear_form()

    def clear_form(self):
        self.view.clear_form()

    def show_history(self):
        cust_id = self.view.get_selected_customer_id()
        if not cust_id:
            messagebox.showwarning("Chưa chọn", "Chọn một khách hàng để xem lịch sử mua!")
            return
        cust = self.customer_model.get_by_id(cust_id)
        orders = self.order_model.get_all(customer_id=cust_id)

        def open_order(order_id, parent):
            info = self.order_model.get_by_id(order_id)
            if info:
                show_receipt_dialog(parent, info, self.order_model.get_order_details(order_id))

        navigate = None
        if "order" in getattr(self.ctx, "available_tabs", ("order",)):
            navigate = lambda: self.ctx.navigate("order", keyword=cust["phone"])
        self.view.show_history_dialog(cust, orders, open_order, navigate)

    def export_file(self):
        path = exporter.ask_save_path("Xuất danh sách khách hàng", f"KhachHang_{datetime.now():%Y%m%d}")
        if not path:
            return
        customers = self.customer_model.get_all()
        headers = ["Số điện thoại", "Họ và tên", "Ngày sinh", "Email", "Địa chỉ", "VIP", "Số đơn",
                   "Tổng chi tiêu", "Điểm tích lũy", "Mua gần nhất", "Ghi chú"]
        rows = [[c["phone"], c["full_name"], format_datetime(c.get("birth_date"), with_time=False), c.get("email") or "",
                 c.get("address") or "", "Có" if c.get("is_vip") else "", int(c.get("order_count") or 0),
                 float(c.get("total_spent") or 0), c.get("loyalty_points", 0),
                 format_datetime(c.get("last_order_date")), c.get("note") or ""] for c in customers]
        try:
            exporter.export_sheets(path, [("Khách hàng", headers, rows)], title="DANH SÁCH KHÁCH HÀNG")
            self.ctx.notify(f"Đã xuất {len(customers)} khách hàng")
        except Exception as e:
            messagebox.showerror("Lỗi xuất file", str(e))
