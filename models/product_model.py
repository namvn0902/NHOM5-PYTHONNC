"""
Model quản lý Sản phẩm Công nghệ (products).
Bao gồm quản lý tồn kho, tồn tối thiểu, sản phẩm yêu thích, tìm kiếm đa tiêu chí,
bảo toàn giá bán và xóa mềm (Soft Delete).
"""
from decimal import Decimal
from models.base_model import BaseModel, ExportableProtocol
from utils.validator import remove_accents, validate_positive_number


class ProductItem(ExportableProtocol):
    """Lớp biểu diễn đối tượng sản phẩm tuân thủ PrintableProtocol/ExportableProtocol."""
    def __init__(self, data: dict):
        self.data = data

    def to_row(self) -> list:
        return [
            self.data.get("sku", ""),
            self.data.get("product_name", ""),
            self.data.get("category_name", ""),
            self.data.get("brand", ""),
            float(self.data.get("selling_price", 0)),
            self.data.get("stock_quantity", 0),
            self.data.get("warranty_months", 12),
            "Đang bán" if self.data.get("is_active") else "Ngừng KD"
        ]

    def to_export_row(self) -> list:
        """Tuân thủ đặc tả PrintableProtocol trong slide bài giảng."""
        return self.to_row()


_SELECT_PRODUCT = """
    SELECT p.product_id, p.sku, p.product_name, p.category_id, p.supplier_id,
           c.category_name, s.company_name AS supplier_name,
           p.brand, p.specs, p.import_price, p.selling_price,
           p.stock_quantity, p.min_stock, p.warranty_months, p.image_path,
           CAST(p.is_favorite AS UNSIGNED) AS is_favorite,
           CAST(p.is_active AS UNSIGNED) AS is_active
    FROM products p
    JOIN categories c ON p.category_id = c.category_id
    JOIN suppliers s ON p.supplier_id = s.supplier_id
"""


def _parse_int(value, field_label: str, default: int, minimum: int = 0) -> int:
    """Đọc số nguyên không âm từ form, báo lỗi tiếng Việt rõ ràng."""
    raw = str(value if value is not None else "").strip()
    if raw == "":
        return default
    try:
        number = int(raw)
    except (ValueError, TypeError):
        raise ValueError(f"{field_label} phải là số nguyên không âm!")
    if number < minimum:
        raise ValueError(f"{field_label} không được âm!")
    return number


class ProductModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="products", primary_key="product_id")

    def get_all(self, include_inactive: bool = False) -> list[dict]:
        """Lấy toàn bộ sản phẩm kèm tên danh mục và nhà cung cấp. Sản phẩm yêu thích nổi lên đầu."""
        where_clause = "" if include_inactive else "WHERE p.is_active = b'1'"
        query = f"{_SELECT_PRODUCT} {where_clause} ORDER BY p.is_favorite DESC, p.product_id DESC"
        return self._execute_query(query, fetch_all=True)

    def get_by_id(self, product_id: int) -> dict | None:
        """Lấy chi tiết sản phẩm theo ID."""
        query = f"{_SELECT_PRODUCT} WHERE p.product_id = %s"
        return self._execute_query(query, (product_id,), fetch_one=True)

    def get_by_sku(self, sku: str) -> dict | None:
        """Tìm sản phẩm theo mã SKU duy nhất (không phân biệt hoa thường)."""
        if not sku:
            return None
        query = f"{_SELECT_PRODUCT} WHERE p.sku = %s"
        return self._execute_query(query, (sku.strip().upper(),), fetch_one=True)

    def get_by_name(self, product_name: str) -> dict | None:
        """Tìm sản phẩm theo tên chính xác (chống trùng lặp)."""
        if not product_name:
            return None
        query = f"{_SELECT_PRODUCT} WHERE LOWER(TRIM(p.product_name)) = LOWER(TRIM(%s))"
        return self._execute_query(query, (product_name.strip(),), fetch_one=True)

    def search_products(self, keyword: str = "", category_id: int = None, in_stock_only: bool = False,
                        include_inactive: bool = False, min_price=None, max_price=None,
                        low_stock_only: bool = False) -> list[dict]:
        """
        Tìm kiếm sản phẩm hỗ trợ tiếng Việt không dấu, lọc theo danh mục, khoảng giá,
        tồn kho và trạng thái kinh doanh.
        """
        products = self.get_all(include_inactive=include_inactive)
        kw_norm = remove_accents(keyword)

        filtered = []
        for p in products:
            if category_id and p["category_id"] != category_id:
                continue
            if in_stock_only and p["stock_quantity"] <= 0:
                continue
            if low_stock_only and p["stock_quantity"] > (p.get("min_stock") or 0):
                continue
            price = Decimal(str(p["selling_price"]))
            if min_price is not None and price < Decimal(str(min_price)):
                continue
            if max_price is not None and price > Decimal(str(max_price)):
                continue
            if kw_norm:
                name_norm = remove_accents(p["product_name"])
                sku_norm = remove_accents(p["sku"])
                brand_norm = remove_accents(p.get("brand") or "")
                if kw_norm not in name_norm and kw_norm not in sku_norm and kw_norm not in brand_norm:
                    continue
            filtered.append(p)

        return filtered

    def get_low_stock(self) -> list[dict]:
        """Danh sách sản phẩm đang bán có tồn kho <= mức tồn tối thiểu."""
        query = f"""{_SELECT_PRODUCT}
            WHERE p.is_active = b'1' AND p.stock_quantity <= p.min_stock
            ORDER BY p.stock_quantity ASC, p.product_name ASC
        """
        return self._execute_query(query, fetch_all=True)

    def count_low_stock(self) -> int:
        """Đếm số sản phẩm sắp hết hàng (dùng cho chấm cảnh báo trên thanh điều hướng)."""
        query = "SELECT COUNT(*) AS cnt FROM products WHERE is_active = b'1' AND stock_quantity <= min_stock"
        res = self._execute_query(query, fetch_one=True)
        return int(res["cnt"]) if res else 0

    def _validate_prices(self, import_raw, selling_raw) -> tuple[Decimal, Decimal]:
        ok_imp, imp_val = validate_positive_number(import_raw, allow_zero=False)
        if not ok_imp:
            raise ValueError("Giá nhập sản phẩm phải lớn hơn 0 và là số hợp lệ!")
        ok_sell, sell_val = validate_positive_number(selling_raw, allow_zero=False)
        if not ok_sell:
            raise ValueError("Giá bán sản phẩm phải lớn hơn 0 và là số hợp lệ!")
        import_price = Decimal(str(imp_val))
        selling_price = Decimal(str(sell_val))
        if selling_price < import_price:
            raise ValueError("Giá bán không được nhỏ hơn giá nhập!")
        return import_price, selling_price

    def insert(self, data: dict) -> int:
        """
        Thêm sản phẩm mới.
        Kiểm tra: SKU duy nhất & không rỗng, Tên không rỗng & không trùng lặp,
        Giá bán >= Giá nhập > 0, Số lượng tồn kho không âm.
        """
        sku = str(data.get("sku", "")).strip().upper()
        if not sku:
            raise ValueError("Mã SKU sản phẩm không được để trống!")
        if self.get_by_sku(sku):
            raise ValueError(f"Mã SKU '{sku}' đã tồn tại trong hệ thống!")

        product_name = str(data.get("product_name", "")).strip()
        if not product_name:
            raise ValueError("Tên sản phẩm không được để trống!")
        if self.get_by_name(product_name):
            raise ValueError(f"Tên sản phẩm '{product_name}' đã tồn tại trong hệ thống!")

        import_price, selling_price = self._validate_prices(data.get("import_price"), data.get("selling_price"))
        stock = _parse_int(data.get("stock_quantity", 0), "Số lượng tồn kho", 0)
        min_stock = _parse_int(data.get("min_stock", 5), "Tồn tối thiểu", 5)
        warranty = _parse_int(data.get("warranty_months", 12), "Số tháng bảo hành", 12)

        query = """
            INSERT INTO products (sku, product_name, category_id, supplier_id, brand,
                                  specs, import_price, selling_price, stock_quantity, min_stock,
                                  warranty_months, image_path, is_favorite, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, b'1')
        """
        params = (
            sku,
            product_name,
            data["category_id"],
            data["supplier_id"],
            str(data.get("brand", "")).strip(),
            str(data.get("specs", "")).strip(),
            import_price,
            selling_price,
            stock,
            min_stock,
            warranty,
            str(data.get("image_path", "")).strip(),
            1 if data.get("is_favorite") else 0,
        )
        return self._execute_query(query, params)

    def update(self, product_id: int, data: dict) -> bool:
        """Cập nhật sản phẩm, kiểm tra tính hợp lệ của SKU, tên, giá và số lượng."""
        existing_prod = self.get_by_id(product_id)
        if not existing_prod:
            raise ValueError(f"Không tìm thấy sản phẩm với ID {product_id}!")

        sku = str(data.get("sku", "")).strip().upper()
        if sku:
            existing_sku = self.get_by_sku(sku)
            if existing_sku and existing_sku["product_id"] != product_id:
                raise ValueError(f"Mã SKU '{sku}' đã tồn tại ở sản phẩm khác!")
        else:
            sku = existing_prod.get("sku", "")

        product_name = str(data.get("product_name", "")).strip() or existing_prod.get("product_name", "")
        if not product_name:
            raise ValueError("Tên sản phẩm không được để trống!")
        existing_name = self.get_by_name(product_name)
        if existing_name and existing_name["product_id"] != product_id:
            raise ValueError(f"Tên sản phẩm '{product_name}' đã trùng với sản phẩm khác!")

        import_price, selling_price = self._validate_prices(
            data.get("import_price", existing_prod.get("import_price")),
            data.get("selling_price", existing_prod.get("selling_price")),
        )

        stock = _parse_int(data.get("stock_quantity", existing_prod.get("stock_quantity", 0)),
                           "Số lượng tồn kho", existing_prod.get("stock_quantity", 0))
        min_stock = _parse_int(data.get("min_stock", existing_prod.get("min_stock", 5)),
                               "Tồn tối thiểu", existing_prod.get("min_stock", 5))
        warranty = _parse_int(data.get("warranty_months", existing_prod.get("warranty_months", 12)),
                              "Số tháng bảo hành", existing_prod.get("warranty_months", 12) or 12)

        query = """
            UPDATE products
            SET sku = %s, product_name = %s, category_id = %s, supplier_id = %s,
                brand = %s, specs = %s, import_price = %s, selling_price = %s,
                stock_quantity = %s, min_stock = %s, warranty_months = %s, image_path = %s,
                is_favorite = %s, is_active = %s
            WHERE product_id = %s
        """
        params = (
            sku,
            product_name,
            data.get("category_id", existing_prod.get("category_id")),
            data.get("supplier_id", existing_prod.get("supplier_id")),
            str(data.get("brand", existing_prod.get("brand")) or "").strip(),
            str(data.get("specs", existing_prod.get("specs")) or "").strip(),
            import_price,
            selling_price,
            stock,
            min_stock,
            warranty,
            str(data.get("image_path", existing_prod.get("image_path")) or "").strip(),
            1 if data.get("is_favorite", existing_prod.get("is_favorite", 0)) else 0,
            1 if data.get("is_active", existing_prod.get("is_active", 1)) else 0,
            product_id
        )
        self._execute_query(query, params)
        return True

    def toggle_favorite(self, product_id: int) -> bool:
        """Đảo trạng thái yêu thích (★). Trả về trạng thái mới."""
        self._execute_query(
            "UPDATE products SET is_favorite = IF(is_favorite = b'1', b'0', b'1') WHERE product_id = %s",
            (product_id,)
        )
        prod = self.get_by_id(product_id)
        return bool(prod and prod.get("is_favorite"))

    def update_stock(self, product_id: int, delta: int) -> bool:
        """Cập nhật số lượng tồn kho (delta có thể âm khi bán hoặc dương khi nhập nhanh)."""
        query = "UPDATE products SET stock_quantity = stock_quantity + %s WHERE product_id = %s"
        self._execute_query(query, (delta, product_id))
        return True

    def is_in_orders(self, product_id: int) -> bool:
        """Kiểm tra sản phẩm đã từng phát sinh trong hóa đơn bán hàng hoặc phiếu nhập hay chưa."""
        query = """
            SELECT (SELECT COUNT(*) FROM order_details WHERE product_id = %s)
                 + (SELECT COUNT(*) FROM purchase_details WHERE product_id = %s) AS cnt
        """
        res = self._execute_query(query, (product_id, product_id), fetch_one=True)
        return res["cnt"] > 0 if res else False

    def delete(self, product_id: int) -> bool:
        """
        Xóa sản phẩm tuân thủ Business Rule 3:
        Nếu sản phẩm đã từng bán / nhập -> Xóa mềm (is_active = 0).
        Nếu chưa từng phát sinh chứng từ -> Xóa cứng khỏi CSDL.
        """
        if self.is_in_orders(product_id):
            query = "UPDATE products SET is_active = b'0' WHERE product_id = %s"
        else:
            query = "DELETE FROM products WHERE product_id = %s"
        self._execute_query(query, (product_id,))
        return True
