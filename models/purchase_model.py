"""
Model Phiếu nhập hàng (purchase_receipts, purchase_details).
Lập phiếu nhập trong một transaction: cộng tồn kho và tính lại giá vốn theo bình quân gia quyền:
    giá vốn mới = (tồn cũ x giá vốn cũ + SL nhập x giá nhập) / (tồn cũ + SL nhập)
"""
import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from database.db_connection import get_connection
from models.base_model import BaseModel


def weighted_average_cost(old_stock: int, old_cost, add_qty: int, add_cost) -> Decimal:
    """Giá vốn bình quân gia quyền sau khi nhập thêm hàng (làm tròn đến đồng)."""
    old_stock = max(int(old_stock or 0), 0)
    old_cost = Decimal(str(old_cost or 0))
    add_cost = Decimal(str(add_cost))
    if old_stock + add_qty <= 0:
        return add_cost
    value = (old_stock * old_cost + add_qty * add_cost) / Decimal(old_stock + add_qty)
    return value.quantize(Decimal("1"), ROUND_HALF_UP)


class PurchaseModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="purchase_receipts", primary_key="receipt_id")

    def get_all(self, from_date=None, to_date=None, keyword: str = "", supplier_id: int = None) -> list[dict]:
        """Lịch sử phiếu nhập, lọc theo mã phiếu / tên NCC, nhà cung cấp và khoảng ngày."""
        conditions, params = [], []
        if from_date:
            conditions.append("DATE(r.created_at) >= %s")
            params.append(from_date)
        if to_date:
            conditions.append("DATE(r.created_at) <= %s")
            params.append(to_date)
        if keyword and keyword.strip():
            conditions.append("(r.receipt_code LIKE %s OR r.supplier_name LIKE %s)")
            kw = f"%{keyword.strip()}%"
            params.extend([kw, kw])
        if supplier_id:
            conditions.append("r.supplier_id = %s")
            params.append(supplier_id)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"""
            SELECT r.receipt_id, r.receipt_code, r.supplier_id, r.supplier_name, r.created_at,
                   r.total_amount, r.note, u.full_name AS staff_name,
                   (SELECT COALESCE(SUM(quantity), 0) FROM purchase_details WHERE receipt_id = r.receipt_id) AS total_qty
            FROM purchase_receipts r
            JOIN users u ON r.user_id = u.user_id
            {where}
            ORDER BY r.created_at DESC, r.receipt_id DESC
        """
        return self._execute_query(query, tuple(params), fetch_all=True)

    def get_by_id(self, receipt_id: int) -> dict | None:
        query = """
            SELECT r.*, u.full_name AS staff_name FROM purchase_receipts r
            JOIN users u ON r.user_id = u.user_id WHERE r.receipt_id = %s
        """
        return self._execute_query(query, (receipt_id,), fetch_one=True)

    def get_details(self, receipt_id: int) -> list[dict]:
        query = """
            SELECT d.detail_id, d.product_id, d.quantity, d.unit_cost,
                   (d.quantity * d.unit_cost) AS line_total, p.sku, p.product_name
            FROM purchase_details d JOIN products p ON d.product_id = p.product_id
            WHERE d.receipt_id = %s ORDER BY d.detail_id
        """
        return self._execute_query(query, (receipt_id,), fetch_all=True)

    def create_receipt(self, supplier_id: int, user_id: int, items: list[dict], note: str = "") -> tuple[bool, str, int | None]:
        """
        Lập phiếu nhập trong một transaction. items: [{product_id, quantity, unit_cost}].
        Lỗi ở bất kỳ dòng nào -> ROLLBACK, không cộng tồn dở dang.
        """
        if not items:
            return False, "Phiếu nhập chưa có sản phẩm nào!", None

        conn = get_connection()
        try:
            conn.start_transaction()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT company_name FROM suppliers WHERE supplier_id = %s", (supplier_id,))
            sup = cursor.fetchone()
            if not sup:
                raise ValueError("Nhà cung cấp không tồn tại!")

            code = f"PN{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
            total = sum((Decimal(str(i["unit_cost"])) * int(i["quantity"]) for i in items), Decimal(0))
            cursor.execute("""
                INSERT INTO purchase_receipts (receipt_code, supplier_id, supplier_name, user_id, created_at, total_amount, note)
                VALUES (%s, %s, %s, %s, NOW(), %s, %s)
            """, (code, supplier_id, sup["company_name"], user_id, total, (note or "").strip()))
            receipt_id = cursor.lastrowid

            for item in items:
                qty = int(item["quantity"])
                unit_cost = Decimal(str(item["unit_cost"]))
                if qty <= 0:
                    raise ValueError("Số lượng nhập phải lớn hơn 0!")
                if unit_cost <= 0:
                    raise ValueError("Giá nhập phải lớn hơn 0!")
                cursor.execute(
                    "SELECT product_name, stock_quantity, import_price FROM products WHERE product_id = %s FOR UPDATE",
                    (item["product_id"],)
                )
                prod = cursor.fetchone()
                if not prod:
                    raise ValueError(f"Sản phẩm ID {item['product_id']} không còn tồn tại!")
                new_cost = weighted_average_cost(prod["stock_quantity"], prod["import_price"], qty, unit_cost)
                cursor.execute(
                    "UPDATE products SET stock_quantity = stock_quantity + %s, import_price = %s WHERE product_id = %s",
                    (qty, new_cost, item["product_id"])
                )
                cursor.execute(
                    "INSERT INTO purchase_details (receipt_id, product_id, quantity, unit_cost) VALUES (%s, %s, %s, %s)",
                    (receipt_id, item["product_id"], qty, unit_cost)
                )

            conn.commit()
            cursor.close()
            return True, f"Đã lập phiếu nhập {code}.", receipt_id
        except Exception as e:
            conn.rollback()
            return False, f"Lập phiếu nhập thất bại (Đã ROLLBACK): {e}", None
        finally:
            conn.close()

    def insert(self, data: dict) -> int:
        ok, msg, receipt_id = self.create_receipt(data["supplier_id"], data["user_id"], data["items"], data.get("note", ""))
        if not ok:
            raise ValueError(msg)
        return receipt_id

    def update(self, item_id: int, data: dict) -> bool:
        """Chỉ cho sửa ghi chú: số lượng/giá đã cộng vào kho nên không sửa lại."""
        self._execute_query("UPDATE purchase_receipts SET note = %s WHERE receipt_id = %s",
                            (str(data.get("note", "")).strip(), item_id))
        return True

    def delete(self, item_id: int) -> bool:
        raise NotImplementedError("Phiếu nhập là chứng từ kho, không xóa được sau khi đã cộng tồn.")
