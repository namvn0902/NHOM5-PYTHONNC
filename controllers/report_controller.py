"""
Controller Báo cáo (report_controller.py): nạp số liệu theo khoảng ngày vào ô chỉ số và biểu đồ,
xuất báo cáo nhiều phần (Excel nhiều sheet hoặc CSV).
"""
from datetime import datetime
from tkinter import messagebox

from config import APP_NAME
from models.report_model import ReportModel
from utils import exporter
from utils.validator import parse_date
from views.report_view import ReportView


class ReportController:
    def __init__(self, view: ReportView, ctx):
        self.view = view
        self.ctx = ctx
        self.report_model = ReportModel()
        self.view.btn_refresh.config(command=self.load_data)
        self.view.btn_export_csv.config(command=self.export_csv)
        self.view.date_bar.on_change = self.load_data
        self.view.group_choice.command = lambda _v: self.load_data()

    def _range(self):
        start_text, end_text = self.view.date_bar.get_texts()
        return parse_date(start_text), parse_date(end_text)

    def load_data(self):
        try:
            start, end = self._range()
        except ValueError as e:
            messagebox.showwarning("Ngày không hợp lệ", str(e))
            return
        self.view.update_kpis(self.report_model.get_kpis(start, end))
        self.view.render_time_chart(self.report_model.get_revenue_series(start, end, self.view.get_group_by()))
        self.view.render_category_chart(self.report_model.get_revenue_by_category(start, end))
        self.view.render_top_products(self.report_model.get_top_selling_products(8, start, end))
        self.view.render_top_customers(self.report_model.get_top_customers(6, start, end))

    def export_csv(self):
        """Xuất báo cáo: Tổng quan, Theo thời gian, Theo danh mục, Top sản phẩm, Top khách hàng."""
        try:
            start, end = self._range()
        except ValueError as e:
            messagebox.showwarning("Ngày không hợp lệ", str(e))
            return
        path = exporter.ask_save_path("Lưu báo cáo doanh thu", f"BaoCao_{datetime.now():%Y%m%d}")
        if not path:
            return

        kpi = self.report_model.get_kpis(start, end)
        group = self.view.get_group_by()
        series = self.report_model.get_revenue_series(start, end, group)
        by_cat = self.report_model.get_revenue_by_category(start, end)
        top = self.report_model.get_top_selling_products(20, start, end)
        customers = self.report_model.get_top_customers(20, start, end)
        period = f"{start:%d/%m/%Y}" if start else "đầu kỳ"
        period += f" - {end:%d/%m/%Y}" if end else " - nay"

        sheets = [
            ("Tổng quan", ["Chỉ số", "Giá trị"], [
                ["Khoảng thời gian", period],
                ["Doanh thu (đ)", float(kpi["total_revenue"])],
                ["Giá vốn hàng bán (đ)", float(kpi["total_cost"])],
                ["Lợi nhuận (đ)", float(kpi["total_profit"])],
                ["Số hóa đơn hoàn tất", kpi["total_orders"]],
                ["Số sản phẩm bán ra", kpi["items_sold"]],
                ["Trung bình mỗi đơn (đ)", round(float(kpi["avg_order_value"]))],
                ["Sản phẩm đang kinh doanh", kpi["total_products"]],
                ["Sản phẩm dưới mức tồn tối thiểu", kpi["low_stock_count"]],
            ]),
            ("Theo thời gian", ["Kỳ", "Số đơn", "Doanh thu (đ)", "Lợi nhuận (đ)"],
             [[s["label"], s["order_count"], float(s["revenue"] or 0), float(s["profit"] or 0)] for s in series]),
            ("Theo danh mục", ["Danh mục", "Doanh số (đ)"],
             [[c["category_name"], float(c["category_revenue"])] for c in by_cat]),
            ("Top sản phẩm", ["SKU", "Sản phẩm", "Danh mục", "SL bán", "Doanh số (đ)", "Lãi gộp (đ)"],
             [[p["sku"], p["product_name"], p["category_name"], int(p["total_sold"]), float(p["total_sales"]),
               float(p["gross_profit"])] for p in top]),
            ("Top khách hàng", ["Khách hàng", "SĐT", "Số đơn", "Chi tiêu (đ)"],
             [[c["full_name"], c["phone"], c["order_count"], float(c["total_spent"])] for c in customers]),
        ]
        try:
            exporter.export_sheets(path, sheets, title=f"BÁO CÁO KINH DOANH - {APP_NAME.upper()} ({period})")
        except Exception as e:
            messagebox.showerror("Lỗi xuất báo cáo", str(e))
            return
        self.ctx.log("Xuất báo cáo", f"{period} → {path}")
        self.ctx.notify("Đã xuất báo cáo doanh thu")
