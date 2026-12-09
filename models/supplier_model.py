"""
Model quản lý Nhà cung cấp (suppliers).
"""
from models.base_model import BaseModel
from utils.validator import remove_accents, validate_email


class SupplierModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="suppliers", primary_key="supplier_id")

    def get_all(self) -> list[dict]:
        """Tất cả nhà cung cấp kèm số sản phẩm, số phiếu nhập và tổng tiền đã nhập."""
        query = """
            SELECT s.*,
                   (SELECT COUNT(*) FROM products p WHERE p.supplier_id = s.supplier_id) AS product_count,
                   (SELECT COUNT(*) FROM purchase_receipts r WHERE r.supplier_id = s.supplier_id) AS receipt_count,
                   (SELECT COALESCE(SUM(total_amount), 0) FROM purchase_receipts r
                     WHERE r.supplier_id = s.supplier_id) AS total_imported
            FROM suppliers s
            ORDER BY s.supplier_id ASC
        """
        return self._execute_query(query, fetch_all=True)

    def search(self, keyword: str) -> list[dict]:
        kw = remove_accents(keyword or "")
        rows = self.get_all()
        if not kw:
            return rows
        return [s for s in rows if kw in remove_accents(s["company_name"]) or kw in (s.get("phone") or "")
                or kw in remove_accents(s.get("email") or "")]

    def get_by_id(self, supplier_id: int) -> dict | None:
        return self._execute_query("SELECT * FROM suppliers WHERE supplier_id = %s", (supplier_id,), fetch_one=True)

    def get_by_name(self, company_name: str) -> dict | None:
        if not company_name:
            return None
        query = "SELECT * FROM suppliers WHERE LOWER(company_name) = LOWER(%s)"
        return self._execute_query(query, (company_name.strip(),), fetch_one=True)

    def _clean(self, data: dict, supplier_id: int | None = None) -> tuple:
        name = str(data.get("company_name", "")).strip()
        if not name:
            raise ValueError("Tên nhà cung cấp không được để trống!")
        existing = self.get_by_name(name)
        if existing and existing["supplier_id"] != supplier_id:
            raise ValueError(f"Nhà cung cấp '{name}' đã tồn tại!")
        phone = str(data.get("phone", "")).strip()
        if not phone or not phone.replace(" ", "").isdigit() or not 8 <= len(phone.replace(" ", "")) <= 15:
            raise ValueError("Số điện thoại nhà cung cấp phải gồm 8-15 chữ số!")
        email = str(data.get("email") or "").strip()
        if not validate_email(email):
            raise ValueError("Email nhà cung cấp không hợp lệ!")
        return (name, phone, email, str(data.get("address") or "").strip(), str(data.get("note") or "").strip())

    def insert(self, data: dict) -> int:
        query = "INSERT INTO suppliers (company_name, phone, email, address, note) VALUES (%s, %s, %s, %s, %s)"
        return self._execute_query(query, self._clean(data))

    def update(self, supplier_id: int, data: dict) -> bool:
        query = """
            UPDATE suppliers SET company_name = %s, phone = %s, email = %s, address = %s, note = %s
            WHERE supplier_id = %s
        """
        self._execute_query(query, self._clean(data, supplier_id) + (supplier_id,))
        return True

    def delete(self, supplier_id: int) -> bool:
        """Xóa nhà cung cấp. Chặn nếu còn sản phẩm gắn với NCC; phiếu nhập cũ vẫn giữ tên đã lưu."""
        res = self._execute_query("SELECT COUNT(*) AS cnt FROM products WHERE supplier_id = %s",
                                  (supplier_id,), fetch_one=True)
        if res and res["cnt"] > 0:
            raise ValueError(
                f"Nhà cung cấp đang gắn với {res['cnt']} sản phẩm.\n"
                "Hãy chuyển các sản phẩm sang nhà cung cấp khác trước khi xóa."
            )
        self._execute_query("DELETE FROM suppliers WHERE supplier_id = %s", (supplier_id,))
        return True
