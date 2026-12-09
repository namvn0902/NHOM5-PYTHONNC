"""
Model Báo cáo Thống kê Doanh thu & Lợi nhuận (reports).
Mọi phép cộng chạy trên MySQL (SUM / GROUP BY). Đơn đã hủy bị loại, phần hoàn trả được trừ ra.
- Doanh thu = tiền khách thực trả = final_amount - refunded_amount.
- Giá vốn = (số lượng - số lượng hoàn) x giá vốn lưu tại thời điểm bán.
- Lợi nhuận = Doanh thu - Giá vốn.
"""
from decimal import Decimal
from models.base_model import BaseModel


def _range_clause(from_date, to_date, alias: str = "o") -> tuple[str, list]:
    """Điều kiện lọc đơn hoàn tất trong khoảng ngày (bao trọn ngày kết thúc)."""
    clause = [f"{alias}.status = 'COMPLETED'"]
    params = []
    if from_date:
        clause.append(f"DATE({alias}.order_date) >= %s")
        params.append(from_date)
    if to_date:
        clause.append(f"DATE({alias}.order_date) <= %s")
        params.append(to_date)
    return " AND ".join(clause), params


class ReportModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="orders", primary_key="order_id")

    def get_all(self) -> list[dict]:
        """Trả về danh sách bản ghi tổng hợp báo cáo."""
        kpi = self.get_kpis()
        return [{
            "report_name": "Tổng quan kinh doanh",
            "total_revenue": float(kpi["total_revenue"]),
            "total_orders": kpi["total_orders"],
            "total_products": kpi["total_products"],
            "low_stock_count": kpi["low_stock_count"]
        }]

    def get_by_id(self, item_id: int) -> dict | None:
        """Lấy thông số KPI theo ID chu kỳ báo cáo."""
        return self.get_kpis()

    def insert(self, data: dict) -> int:
        raise NotImplementedError("Báo cáo là dữ liệu thống kê tổng hợp chỉ đọc, không hỗ trợ thao tác thêm trực tiếp.")

    def update(self, item_id: int, data: dict) -> bool:
        raise NotImplementedError("Báo cáo là dữ liệu thống kê tổng hợp chỉ đọc, không hỗ trợ thao tác cập nhật trực tiếp.")

    def delete(self, item_id: int) -> bool:
        raise NotImplementedError("Báo cáo là dữ liệu thống kê tổng hợp chỉ đọc, không hỗ trợ thao tác xóa trực tiếp.")

    def get_kpis(self, from_date=None, to_date=None) -> dict:
        """
        Chỉ số chính trong khoảng ngày: doanh thu, giá vốn, lợi nhuận, số hóa đơn, số sản phẩm bán ra,
        trung bình mỗi đơn; cùng số sản phẩm đang kinh doanh và số sản phẩm dưới mức tồn tối thiểu.
        """
        where, params = _range_clause(from_date, to_date)
        rev = self._execute_query(
            f"SELECT COALESCE(SUM(o.final_amount - o.refunded_amount), 0) AS total_revenue, "
            f"COUNT(*) AS total_orders FROM orders o WHERE {where}",
            tuple(params), fetch_one=True
        )
        items = self._execute_query(
            f"""SELECT COALESCE(SUM(d.quantity - d.returned_qty), 0) AS items_sold,
                       COALESCE(SUM((d.quantity - d.returned_qty) * d.cost_price), 0) AS total_cost
                FROM order_details d JOIN orders o ON d.order_id = o.order_id
                WHERE {where}""",
            tuple(params), fetch_one=True
        )
        prod = self._execute_query("""
            SELECT COUNT(*) AS total_products,
                   COALESCE(SUM(CASE WHEN stock_quantity <= min_stock THEN 1 ELSE 0 END), 0) AS low_stock_count
            FROM products WHERE is_active = b'1'
        """, fetch_one=True)

        revenue = Decimal(str(rev["total_revenue"] or 0))
        orders = int(rev["total_orders"] or 0)
        cost = Decimal(str(items["total_cost"] or 0))
        return {
            "total_revenue": revenue,
            "total_cost": cost,
            "total_profit": revenue - cost,
            "total_orders": orders,
            "items_sold": int(items["items_sold"] or 0),
            "avg_order_value": (revenue / orders) if orders else Decimal(0),
            "total_products": int(prod["total_products"] or 0),
            "low_stock_count": int(prod["low_stock_count"] or 0),
        }

    def get_revenue_series(self, from_date=None, to_date=None, group_by: str = "day") -> list[dict]:
        """
        Doanh thu và lợi nhuận theo thời gian, nhóm theo ngày / tháng / năm.
        :return: [{label, revenue, profit, order_count}]
        """
        formats = {"day": ("%d/%m/%Y", "DATE(o.order_date)"),
                   "month": ("%m/%Y", "DATE_FORMAT(o.order_date, '%Y-%m')"),
                   "year": ("%Y", "YEAR(o.order_date)")}
        label_fmt, sort_key = formats.get(group_by, formats["day"])
        where, params = _range_clause(from_date, to_date)
        query = f"""
            SELECT DATE_FORMAT(MIN(o.order_date), '{label_fmt}') AS label,
                   SUM(o.final_amount - o.refunded_amount) AS revenue,
                   SUM(o.final_amount - o.refunded_amount) - COALESCE(SUM(dc.cost), 0) AS profit,
                   COUNT(*) AS order_count
            FROM orders o
            LEFT JOIN (
                SELECT order_id, SUM((quantity - returned_qty) * cost_price) AS cost
                FROM order_details GROUP BY order_id
            ) dc ON dc.order_id = o.order_id
            WHERE {where}
            GROUP BY {sort_key}
            ORDER BY {sort_key}
        """
        return self._execute_query(query, tuple(params), fetch_all=True)

    def get_revenue_by_category(self, from_date=None, to_date=None) -> list[dict]:
        """Doanh số theo danh mục (theo giá bán của phần không hoàn trả)."""
        where, params = _range_clause(from_date, to_date)
        query = f"""
            SELECT c.category_name,
                   SUM((d.quantity - d.returned_qty) * d.unit_price) AS category_revenue
            FROM order_details d
            JOIN orders o ON d.order_id = o.order_id
            JOIN products p ON d.product_id = p.product_id
            JOIN categories c ON p.category_id = c.category_id
            WHERE {where}
            GROUP BY c.category_id, c.category_name
            HAVING category_revenue > 0
            ORDER BY category_revenue DESC
        """
        return self._execute_query(query, tuple(params), fetch_all=True)

    def get_top_selling_products(self, limit: int = 5, from_date=None, to_date=None) -> list[dict]:
        """Sản phẩm bán chạy nhất theo số lượng thực bán (đã trừ hoàn trả)."""
        where, params = _range_clause(from_date, to_date)
        query = f"""
            SELECT p.product_name, p.sku, c.category_name,
                   SUM(d.quantity - d.returned_qty) AS total_sold,
                   SUM((d.quantity - d.returned_qty) * d.unit_price) AS total_sales,
                   SUM((d.quantity - d.returned_qty) * (d.unit_price - d.cost_price)) AS gross_profit
            FROM order_details d
            JOIN orders o ON d.order_id = o.order_id
            JOIN products p ON d.product_id = p.product_id
            JOIN categories c ON p.category_id = c.category_id
            WHERE {where}
            GROUP BY p.product_id, p.product_name, p.sku, c.category_name
            HAVING total_sold > 0
            ORDER BY total_sold DESC, total_sales DESC
            LIMIT %s
        """
        return self._execute_query(query, tuple(params) + (limit,), fetch_all=True)

    def get_top_customers(self, limit: int = 5, from_date=None, to_date=None) -> list[dict]:
        """Khách hàng chi tiêu nhiều nhất trong khoảng ngày."""
        where, params = _range_clause(from_date, to_date)
        query = f"""
            SELECT c.full_name, c.phone, COUNT(*) AS order_count,
                   SUM(o.final_amount - o.refunded_amount) AS total_spent
            FROM orders o JOIN customers c ON o.customer_id = c.customer_id
            WHERE {where}
            GROUP BY c.customer_id, c.full_name, c.phone
            HAVING total_spent > 0
            ORDER BY total_spent DESC
            LIMIT %s
        """
        return self._execute_query(query, tuple(params) + (limit,), fetch_all=True)
