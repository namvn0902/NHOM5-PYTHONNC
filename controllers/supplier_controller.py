"""
Controller Nhà cung cấp (supplier_controller.py): tìm kiếm, thêm, sửa, xóa có kiểm tra ràng buộc.
"""
from tkinter import messagebox

from models.supplier_model import SupplierModel
from views.supplier_view import SupplierView


class SupplierController:
    def __init__(self, view: SupplierView, ctx):
        self.view = view
        self.ctx = ctx
        self.model = SupplierModel()
        v = self.view
        v.entry_search.bind("<KeyRelease>", lambda e: self.load_data())   # gõ đến đâu lọc đến đó
        v.entry_search.bind("<Return>", lambda e: self.load_data())
        v.table.tree.bind("<<TreeviewSelect>>", self.on_selected)
        v.btn_add.config(command=self.add)
        v.btn_update.config(command=self.update)
        v.btn_delete.config(command=self.delete)
        v.btn_clear.config(command=self.view.clear_form)

    def load_data(self):
        self.view.populate_table(self.model.search(self.view.entry_search.get()))

    def on_selected(self, event=None):
        sid = self.view.get_selected_id()
        sup = self.model.get_by_id(sid) if sid else None
        if sup:
            self.view.set_form_data(sup)

    def _reselect(self, sid):
        self.load_data()
        if self.view.table.tree.exists(str(sid)):
            self.view.table.tree.selection_set(str(sid))

    def add(self):
        data = self.view.get_form_data()
        try:
            sid = self.model.insert(data)
        except ValueError as e:
            messagebox.showerror("Dữ liệu chưa hợp lệ", str(e))
            return
        self.ctx.log("Thêm nhà cung cấp", data["company_name"])
        self.ctx.notify(f"Đã thêm nhà cung cấp {data['company_name']}")
        self._reselect(sid)

    def update(self):
        sid = self.view.get_selected_id()
        if not sid:
            messagebox.showwarning("Chưa chọn", "Chọn nhà cung cấp trong bảng để sửa!")
            return
        data = self.view.get_form_data()
        try:
            self.model.update(sid, data)
        except ValueError as e:
            messagebox.showerror("Dữ liệu chưa hợp lệ", str(e))
            return
        self.ctx.log("Sửa nhà cung cấp", data["company_name"])
        self.ctx.notify("Đã lưu thông tin nhà cung cấp")
        self._reselect(sid)

    def delete(self):
        sid = self.view.get_selected_id()
        if not sid:
            messagebox.showwarning("Chưa chọn", "Chọn nhà cung cấp cần xóa!")
            return
        sup = self.model.get_by_id(sid)
        if not messagebox.askyesno("Xác nhận", f"Xóa nhà cung cấp '{sup['company_name']}'?"):
            return
        try:
            self.model.delete(sid)
        except ValueError as e:
            messagebox.showwarning("Không thể xóa", str(e))
            return
        self.ctx.log("Xóa nhà cung cấp", sup["company_name"])
        self.ctx.notify("Đã xóa nhà cung cấp")
        self.view.clear_form()
        self.load_data()
