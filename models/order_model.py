"""
Model quản lý Đơn hàng (orders) và Chi tiết hóa đơn (order_details).
Áp dụng MySQL Transaction (COMMIT / ROLLBACK) cho các nghiệp vụ ghi nhiều bảng:
thanh toán, hủy đơn và hoàn trả sản phẩm.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from models.base_model import BaseModel, ExportableProtocol
from database.db_connection import get_connection

POINT_UNIT = Decimal(100000)  # 100.000 đ thực trả = 1 điểm

STATUS_COMPLETED = "COMPLETED"
STATUS_CANCELLED = "CANCELLED"
STATUS_LABELS = {STATUS_COMPLETED: "Hoàn tất", STATUS_CANCELLED: "Đã hủy"}


def earned_points(net_amount) -> int:
    """Số điểm tích lũy tương ứng số tiền khách thực trả."""
    net = Decimal(str(net_amount or 0))
    return int(net // POINT_UNIT) if net > 0 else 0


class OrderItem(ExportableProtocol):
    def __init__(self, data: dict):
        self.data = data

    def to_row(self) -> list:
        return [
            self.data.get("order_code", ""),
            str(self.data.get("order_date") or ""),
            self.data.get("customer_name") or "Khách lẻ",
            self.data.get("customer_phone") or "-",
            float(self.data.get("final_amount", 0)),
            self.data.get("payment_method", "Tiền mặt")
        ]

    def to_export_row(self) -> list:
        return self.to_row()


_SELECT_ORDER = """
    SELECT o.order_id, o.order_code, o.customer_id, o.user_id,
           o.order_date, o.total_amount, o.discount_amount, o.final_amount,
           o.refunded_amount, o.payment_method, o.status, o.cancelled_at,
           c.full_name AS customer_name, c.phone AS customer_phone,
           u.full_name AS staff_name
    FROM orders o
    LEFT JOIN customers c ON o.customer_id = c.customer_id
    JOIN users u ON o.user_id = u.user_id
"""


def _warranty_info(order_date, warranty_months) -> dict:
    """Tính hạn bảo hành xấp xỉ 30 ngày/tháng kể từ ngày mua."""
    if warranty_months is None or warranty_months <= 0:
        return {"warranty_status": "Không áp dụng BH", "is_warranty_valid": False,
                "warranty_expire_date": order_date}
    if not order_date:
        return {"warranty_status": "Không rõ", "is_warranty_valid": False, "warranty_expire_date": None}
    expire_date = order_date + timedelta(days=warranty_months * 30)
    now = datetime.now()
    if now <= expire_date:
        return {"warranty_status": f"Còn hạn ({(expire_date - now).days} ngày)", "is_warranty_valid": True,
                "warranty_expire_date": expire_date}
    return {"warranty_status": "Hết hạn bảo hành", "is_warranty_valid": False,
            "warranty_expire_date": expire_date}


class OrderModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="orders", primary_key="order_id")

    # ------------------------------------------------------------------ đọc dữ liệu
    def get_all(self, from_date=None, to_date=None, keyword: str = None, status: str = None,
                customer_id: int = None) -> list[dict]:
        """
        Lấy danh sách hóa đơn, lọc theo khoảng ngày (bao trọn ngày kết thúc), mã đơn/SĐT/tên khách,
        trạng thái và khách hàng.
        """
        conditions, params = [], []
        if from_date:
            conditions.append("DATE(o.order_date) >= %s")
            params.append(from_date)
        if to_date:
            conditions.append("DATE(o.order_date) <= %s")
            params.append(to_date)
        if keyword and keyword.strip():
            conditions.append("(o.order_code LIKE %s OR c.phone LIKE %s OR c.full_name LIKE %s)")
            kw_param = f"%{keyword.strip()}%"
            params.extend([kw_param, kw_param, kw_param])
        if status:
            conditions.append("o.status = %s")
            params.append(status)
        if customer_id:
            conditions.append("o.customer_id = %s")
            params.append(customer_id)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"{_SELECT_ORDER} {where_clause} ORDER BY o.order_date DESC, o.order_id DESC"
        return self._execute_query(query, tuple(params), fetch_all=True)

    def get_by_id(self, order_id: int) -> dict | None:
        """Lấy thông tin tổng quan hóa đơn theo ID."""
        return self._execute_query(f"{_SELECT_ORDER} WHERE o.order_id = %s", (order_id,), fetch_one=True)

    def get_recent(self, limit: int = 5) -> list[dict]:
        """Các hóa đơn mới nhất (dùng cho trợ lý)."""
        return self._execute_query(f"{_SELECT_ORDER} ORDER BY o.order_date DESC LIMIT %s", (limit,), fetch_all=True)

    def get_order_details(self, order_id: int) -> list[dict]:
        """Lấy chi tiết sản phẩm đã mua, số lượng đã hoàn trả và trạng thái bảo hành."""
        query = """
            SELECT d.detail_id, d.order_id, d.product_id, d.quantity, d.returned_qty,
                   d.unit_price, d.cost_price,
                   (d.quantity * d.unit_price) AS line_total,
                   p.product_name, p.sku, p.warranty_months, o.order_date
            FROM order_details d
            JOIN products p ON d.product_id = p.product_id
            JOIN orders o ON d.order_id = o.order_id
            WHERE d.order_id = %s
            ORDER BY d.detail_id
        """
        details = self._execute_query(query, (order_id,), fetch_all=True)
        for item in details:
            item.update(_warranty_info(item.get("order_date"), item.get("warranty_months", 12)))
        return details

    # ------------------------------------------------------------------ thanh toán
    def create_order_transaction(self, order_data: dict, cart_items: list[dict]) -> tuple[bool, str, int | None]:
        """
        Tạo đơn hàng trong một MySQL Transaction:
        1. Insert orders
        2. Với từng dòng giỏ: khóa dòng sản phẩm (FOR UPDATE), chặn bán vượt tồn / hàng ngừng KD,
           trừ tồn, lưu chi tiết kèm giá vốn tại thời điểm bán.
        3. Tích điểm (100.000 đ = 1 điểm) nếu có khách hàng.
        4. COMMIT. Gặp lỗi bất kỳ -> ROLLBACK toàn bộ.
        """
        if not cart_items:
            return False, "Giỏ hàng rỗng, không thể tạo đơn hàng!", None

        conn = get_connection()
        try:
            conn.start_transaction()
            cursor = conn.cursor(dictionary=True)

            order_code = order_data["order_code"].strip()
            customer_id = order_data.get("customer_id")
            total_amount = Decimal(str(order_data["total_amount"]))
            discount_amount = Decimal(str(order_data.get("discount_amount", 0)))
            final_amount = Decimal(str(order_data["final_amount"]))
            if discount_amount < 0 or discount_amount > total_amount:
                raise ValueError("Số tiền giảm giá không hợp lệ (không âm và không vượt tổng tiền hàng)!")

            cursor.execute("""
                INSERT INTO orders (order_code, customer_id, user_id, order_date,
                                    total_amount, discount_amount, final_amount, payment_method, status)
                VALUES (%s, %s, %s, NOW(), %s, %s, %s, %s, %s)
            """, (order_code, customer_id, order_data["user_id"], total_amount, discount_amount,
                  final_amount, order_data.get("payment_method", "Tiền mặt"), STATUS_COMPLETED))
            order_id = cursor.lastrowid

            for item in cart_items:
                product_id = item["product_id"]
                qty = int(item["quantity"])
                unit_price = Decimal(str(item["unit_price"]))
                if qty <= 0:
                    raise ValueError("Số lượng sản phẩm mua phải lớn hơn 0!")

                cursor.execute(
                    "SELECT stock_quantity, product_name, import_price, CAST(is_active AS UNSIGNED) AS is_active "
                    "FROM products WHERE product_id = %s FOR UPDATE", (product_id,)
                )
                prod = cursor.fetchone()
                if not prod:
                    raise ValueError(f"Sản phẩm ID {product_id} không tồn tại!")
                if not prod["is_active"]:
                    raise ValueError(f"Sản phẩm '{prod['product_name']}' đã ngừng kinh doanh!")
                if prod["stock_quantity"] < qty:
                    raise ValueError(
                        f"Sản phẩm '{prod['product_name']}' chỉ còn tồn {prod['stock_quantity']} chiếc, "
                        f"không đủ số lượng mua ({qty})!"
                    )

                cursor.execute("UPDATE products SET stock_quantity = stock_quantity - %s WHERE product_id = %s",
                               (qty, product_id))
                cursor.execute("""
                    INSERT INTO order_details (order_id, product_id, quantity, unit_price, cost_price)
                    VALUES (%s, %s, %s, %s, %s)
                """, (order_id, product_id, qty, unit_price, prod["import_price"]))

            if customer_id:
                points = earned_points(final_amount)
                if points > 0:
                    cursor.execute("UPDATE customers SET loyalty_points = loyalty_points + %s WHERE customer_id = %s",
                                   (points, customer_id))

            conn.commit()
            cursor.close()
            return True, f"Thanh toán thành công hóa đơn {order_code}!", order_id
        except Exception as e:
            conn.rollback()
            return False, f"Giao dịch thất bại (Đã ROLLBACK): {str(e)}", None
        finally:
            conn.close()

    # ------------------------------------------------------------------ hủy đơn
    def cancel_order(self, order_id: int) -> tuple[bool, str]:
        """
        Hủy hóa đơn trong một transaction:
        - Chỉ hủy được đơn đang 'Hoàn tất' (khóa dòng đơn bằng FOR UPDATE nên hai người bấm cùng lúc
          thì chỉ một người thành công).
        - Cộng trả tồn kho phần CHƯA hoàn trả của từng dòng.
        - Trừ lại điểm đã tích cho phần tiền khách còn giữ (không xuống dưới 0).
        """
        conn = get_connection()
        try:
            conn.start_transaction()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT order_code, customer_id, final_amount, refunded_amount, status "
                "FROM orders WHERE order_id = %s FOR UPDATE", (order_id,)
            )
            order = cursor.fetchone()
            if not order:
                raise ValueError("Không tìm thấy hóa đơn!")
            if order["status"] != STATUS_COMPLETED:
                raise ValueError(f"Hóa đơn {order['order_code']} đã bị hủy trước đó!")

            cursor.execute(
                "SELECT detail_id, product_id, quantity, returned_qty FROM order_details "
                "WHERE order_id = %s FOR UPDATE", (order_id,)
            )
            for d in cursor.fetchall():
                remain = d["quantity"] - d["returned_qty"]
                if remain > 0:
                    cursor.execute("UPDATE products SET stock_quantity = stock_quantity + %s WHERE product_id = %s",
                                   (remain, d["product_id"]))

            if order["customer_id"]:
                points = earned_points(order["final_amount"] - order["refunded_amount"])
                if points > 0:
                    cursor.execute(
                        "UPDATE customers SET loyalty_points = GREATEST(loyalty_points - %s, 0) WHERE customer_id = %s",
                        (points, order["customer_id"])
                    )

            cursor.execute("UPDATE orders SET status = %s, cancelled_at = NOW() WHERE order_id = %s",
                           (STATUS_CANCELLED, order_id))
            conn.commit()
            cursor.close()
            return True, f"Đã hủy hóa đơn {order['order_code']}, tồn kho đã được cộng trả."
        except Exception as e:
            conn.rollback()
            return False, f"Không thể hủy đơn: {e}"
        finally:
            conn.close()

    # ------------------------------------------------------------------ hoàn trả
    def return_item(self, order_id: int, detail_id: int, return_qty: int) -> tuple[bool, str, Decimal]:
        """
        Hoàn trả một phần hoặc toàn bộ số lượng của MỘT dòng sản phẩm:
        - Tiền hoàn = đơn giá x số lượng hoàn, chia theo tỷ lệ giảm giá của đơn (không hoàn dư).
        - Cộng trả tồn kho, tăng returned_qty, tăng refunded_amount của đơn.
        - Trừ điểm chênh lệch giữa điểm trước và sau khi hoàn.
        """
        conn = get_connection()
        try:
            return_qty = int(return_qty)
            if return_qty <= 0:
                raise ValueError("Số lượng hoàn trả phải lớn hơn 0!")
            conn.start_transaction()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT order_code, customer_id, total_amount, discount_amount, final_amount, refunded_amount, status "
                "FROM orders WHERE order_id = %s FOR UPDATE", (order_id,)
            )
            order = cursor.fetchone()
            if not order:
                raise ValueError("Không tìm thấy hóa đơn!")
            if order["status"] != STATUS_COMPLETED:
                raise ValueError("Hóa đơn đã hủy, không thể hoàn trả!")

            cursor.execute(
                "SELECT d.product_id, d.quantity, d.returned_qty, d.unit_price, p.product_name "
                "FROM order_details d JOIN products p ON d.product_id = p.product_id "
                "WHERE d.detail_id = %s AND d.order_id = %s FOR UPDATE", (detail_id, order_id)
            )
            line = cursor.fetchone()
            if not line:
                raise ValueError("Dòng sản phẩm không thuộc hóa đơn này!")
            remain = line["quantity"] - line["returned_qty"]
            if return_qty > remain:
                raise ValueError(f"Chỉ còn {remain} chiếc '{line['product_name']}' có thể hoàn trả!")

            total = Decimal(str(order["total_amount"]))
            ratio = (Decimal(str(order["final_amount"])) / total) if total > 0 else Decimal(1)
            refund = (Decimal(str(line["unit_price"])) * return_qty * ratio).quantize(Decimal("1"), ROUND_HALF_UP)
            # Không bao giờ hoàn vượt số tiền khách còn giữ trong đơn
            refund = min(refund, Decimal(str(order["final_amount"])) - Decimal(str(order["refunded_amount"])))

            cursor.execute("UPDATE order_details SET returned_qty = returned_qty + %s WHERE detail_id = %s",
                           (return_qty, detail_id))
            cursor.execute("UPDATE products SET stock_quantity = stock_quantity + %s WHERE product_id = %s",
                           (return_qty, line["product_id"]))
            new_refunded = Decimal(str(order["refunded_amount"])) + refund
            cursor.execute("UPDATE orders SET refunded_amount = %s WHERE order_id = %s", (new_refunded, order_id))

            if order["customer_id"]:
                final_amount = Decimal(str(order["final_amount"]))
                lost = earned_points(final_amount - Decimal(str(order["refunded_amount"]))) - \
                    earned_points(final_amount - new_refunded)
                if lost > 0:
                    cursor.execute(
                        "UPDATE customers SET loyalty_points = GREATEST(loyalty_points - %s, 0) WHERE customer_id = %s",
                        (lost, order["customer_id"])
                    )

            conn.commit()
            cursor.close()
            return True, f"Đã hoàn trả {return_qty} x '{line['product_name']}'.", refund
        except Exception as e:
            conn.rollback()
            return False, f"Không thể hoàn trả: {e}", Decimal(0)
        finally:
            conn.close()

    # ------------------------------------------------------------------ bảo hành
    def check_warranty_by_identifier(self, identifier: str) -> list[dict]:
        """Tra cứu bảo hành bằng số điện thoại khách hàng hoặc mã hóa đơn (bỏ qua đơn đã hủy)."""
        if not identifier or not identifier.strip():
            return []
        id_clean = identifier.strip()
        query = """
            SELECT d.quantity, d.returned_qty, p.product_name, p.sku, p.warranty_months,
                   o.order_code, o.order_date, c.full_name AS customer_name, c.phone AS customer_phone
            FROM order_details d
            JOIN orders o ON d.order_id = o.order_id
            JOIN products p ON d.product_id = p.product_id
            LEFT JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.status = 'COMPLETED'
              AND (o.order_code = %s OR (c.phone != '' AND c.phone = %s))
            ORDER BY o.order_date DESC
        """
        results = self._execute_query(query, (id_clean, id_clean), fetch_all=True)
        for r in results:
            info = _warranty_info(r["order_date"], r.get("warranty_months", 12))
            r["status_str"] = info["warranty_status"]
            r["is_valid"] = info["is_warranty_valid"]
            r["warranty_expire_date"] = info["warranty_expire_date"]
        return results

    # ------------------------------------------------------------------ CRUD cơ bản (BaseModel)
    def insert(self, data: dict) -> int:
        """Thêm đơn hàng cơ bản (tuân thủ giao diện BaseModel)."""
        query = """
            INSERT INTO orders (order_code, customer_id, user_id, order_date,
                                total_amount, discount_amount, final_amount, payment_method)
            VALUES (%s, %s, %s, NOW(), %s, %s, %s, %s)
        """
        params = (
            data["order_code"].strip(), data.get("customer_id"), data["user_id"],
            Decimal(str(data["total_amount"])), Decimal(str(data.get("discount_amount", 0))),
            Decimal(str(data["final_amount"])), data.get("payment_method", "Tiền mặt")
        )
        return self._execute_query(query, params)

    def update(self, order_id: int, data: dict) -> bool:
        """Cập nhật phương thức thanh toán của đơn hàng."""
        self._execute_query("UPDATE orders SET payment_method = %s WHERE order_id = %s",
                            (data.get("payment_method", "Tiền mặt"), order_id))
        return True

    def delete(self, order_id: int) -> bool:
        """Không xóa cứng hóa đơn: chuyển sang nghiệp vụ hủy đơn để giữ lịch sử."""
        ok, msg = self.cancel_order(order_id)
        if not ok:
            raise ValueError(msg)
        return True


def to_date(value) -> date | None:
    """Tiện ích chuyển datetime/date thành date."""
    if isinstance(value, datetime):
        return value.date()
    return value
