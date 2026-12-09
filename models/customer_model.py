"""
Model quản lý Khách hàng (customers), Điểm tích lũy, hạng VIP và lịch sử mua hàng.
"""
from datetime import datetime
from models.base_model import BaseModel, ExportableProtocol
from utils.validator import validate_phone, validate_email, remove_accents


def _parse_birth_date(date_str: any) -> str | None:
    """Kiểm tra và chuẩn hóa chuỗi ngày sinh thành YYYY-MM-DD."""
    if not date_str:
        return None
    s = str(date_str).strip()
    if not s:
        return None

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError("Ngày sinh không đúng định dạng YYYY-MM-DD hoặc DD/MM/YYYY (Ví dụ: 1995-10-25)!")


def _parse_points(raw: any) -> int:
    try:
        points = int(str(raw if raw is not None else 0).strip() or 0)
    except (ValueError, TypeError):
        raise ValueError("Điểm tích lũy phải là số nguyên!")
    if points < 0:
        raise ValueError("Điểm tích lũy không được âm!")
    return points


class CustomerItem(ExportableProtocol):
    def __init__(self, data: dict):
        self.data = data

    def to_row(self) -> list:
        return [
            self.data.get("phone", ""),
            self.data.get("full_name", ""),
            str(self.data.get("birth_date") or ""),
            self.data.get("loyalty_points", 0)
        ]

    def to_export_row(self) -> list:
        return self.to_row()


_SELECT_CUSTOMER = """
    SELECT c.customer_id, c.phone, c.full_name, c.birth_date, c.email, c.address, c.note,
           CAST(c.is_vip AS UNSIGNED) AS is_vip, c.loyalty_points, c.created_at,
           COUNT(o.order_id) AS order_count,
           COALESCE(SUM(o.final_amount - o.refunded_amount), 0) AS total_spent,
           MAX(o.order_date) AS last_order_date
    FROM customers c
    LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.status = 'COMPLETED'
"""


class CustomerModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="customers", primary_key="customer_id")

    def get_all(self) -> list[dict]:
        """Lấy toàn bộ khách hàng kèm số đơn và tổng chi tiêu (không tính đơn đã hủy)."""
        query = f"{_SELECT_CUSTOMER} GROUP BY c.customer_id ORDER BY c.is_vip DESC, c.customer_id DESC"
        return self._execute_query(query, fetch_all=True)

    def get_by_id(self, customer_id: int) -> dict | None:
        """Lấy thông tin khách hàng theo ID."""
        query = f"{_SELECT_CUSTOMER} WHERE c.customer_id = %s GROUP BY c.customer_id"
        return self._execute_query(query, (customer_id,), fetch_one=True)

    def get_by_phone(self, phone: str) -> dict | None:
        """Tìm khách hàng theo số điện thoại (kèm số lần mua, tổng chi tiêu để nhận diện khách quen)."""
        if not phone:
            return None
        query = f"{_SELECT_CUSTOMER} WHERE c.phone = %s GROUP BY c.customer_id"
        return self._execute_query(query, (phone.strip(),), fetch_one=True)

    def search_customers(self, keyword: str, vip_only: bool = False) -> list[dict]:
        """Tìm khách hàng theo SĐT, tên (hỗ trợ không dấu) hoặc email."""
        customers = self.get_all()
        kw_norm = remove_accents(keyword or "")
        filtered = []
        for c in customers:
            if vip_only and not c.get("is_vip"):
                continue
            if kw_norm:
                haystack = " ".join([
                    c["phone"], remove_accents(c["full_name"]), remove_accents(c.get("email") or "")
                ])
                if kw_norm not in haystack:
                    continue
            filtered.append(c)
        return filtered

    def get_top_customers(self, limit: int = 10) -> list[dict]:
        """Khách hàng chi tiêu nhiều nhất."""
        query = f"{_SELECT_CUSTOMER} GROUP BY c.customer_id HAVING total_spent > 0 ORDER BY total_spent DESC LIMIT %s"
        return self._execute_query(query, (limit,), fetch_all=True)

    def _clean_payload(self, data: dict, customer_id: int | None = None) -> tuple:
        phone = str(data.get("phone", "")).strip()
        if not validate_phone(phone):
            raise ValueError("Số điện thoại không hợp lệ (Phải là 10 số, bắt đầu bằng 03/05/07/08/09)!")

        full_name = str(data.get("full_name", "")).strip()
        if not full_name:
            raise ValueError("Họ và tên khách hàng không được để trống!")

        existing = self.get_by_phone(phone)
        if existing and existing["customer_id"] != customer_id:
            raise ValueError(f"Số điện thoại '{phone}' đã được đăng ký cho khách hàng khác!")

        email = str(data.get("email") or "").strip()
        if not validate_email(email):
            raise ValueError("Email không hợp lệ (Ví dụ: ten@gmail.com)!")

        return (
            phone,
            full_name,
            _parse_birth_date(data.get("birth_date")),
            email,
            str(data.get("address") or "").strip(),
            str(data.get("note") or "").strip(),
            1 if data.get("is_vip") else 0,
            _parse_points(data.get("loyalty_points", 0)),
        )

    def insert(self, data: dict) -> int:
        """Thêm khách hàng mới. Kiểm tra số điện thoại hợp lệ và duy nhất."""
        params = self._clean_payload(data)
        query = """
            INSERT INTO customers (phone, full_name, birth_date, email, address, note, is_vip, loyalty_points)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        return self._execute_query(query, params)

    def update(self, customer_id: int, data: dict) -> bool:
        """Cập nhật thông tin khách hàng."""
        params = self._clean_payload(data, customer_id)
        query = """
            UPDATE customers
            SET phone = %s, full_name = %s, birth_date = %s, email = %s, address = %s,
                note = %s, is_vip = %s, loyalty_points = %s
            WHERE customer_id = %s
        """
        self._execute_query(query, params + (customer_id,))
        return True

    def has_orders(self, customer_id: int) -> bool:
        """Khách đã có hóa đơn (kể cả đơn đã hủy) hay chưa."""
        res = self._execute_query(
            "SELECT COUNT(*) AS cnt FROM orders WHERE customer_id = %s", (customer_id,), fetch_one=True
        )
        return bool(res and res["cnt"] > 0)

    def delete(self, customer_id: int) -> bool:
        """Xóa khách hàng. Khách đã có hóa đơn được giữ lại để bảo toàn lịch sử mua và bảo hành."""
        if self.has_orders(customer_id):
            raise ValueError(
                "Khách hàng này đã có hóa đơn trong hệ thống.\n"
                "Hồ sơ được giữ lại để bảo toàn lịch sử mua hàng và tra cứu bảo hành."
            )
        self._execute_query("DELETE FROM customers WHERE customer_id = %s", (customer_id,))
        return True
