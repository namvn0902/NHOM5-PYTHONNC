"""
Model quản lý Danh mục sản phẩm (categories).
Bảo vệ toàn vẹn dữ liệu: Chặn xóa danh mục nếu đang có sản phẩm liên kết.
"""
from models.base_model import BaseModel


class CategoryModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="categories", primary_key="category_id")

    def get_all(self) -> list[dict]:
        """Lấy tất cả danh mục cùng số lượng sản phẩm tương ứng."""
        query = """
            SELECT c.category_id, c.category_name, c.description,
                   COUNT(p.product_id) AS product_count
            FROM categories c
            LEFT JOIN products p ON c.category_id = p.category_id AND p.is_active = b'1'
            GROUP BY c.category_id, c.category_name, c.description
            ORDER BY c.category_id ASC
        """
        return self._execute_query(query, fetch_all=True)

    def get_by_id(self, category_id: int) -> dict | None:
        """Lấy thông tin danh mục theo ID."""
        query = "SELECT * FROM categories WHERE category_id = %s"
        return self._execute_query(query, (category_id,), fetch_one=True)

    def get_by_name(self, category_name: str) -> dict | None:
        """Tìm danh mục theo tên chính xác."""
        query = "SELECT * FROM categories WHERE LOWER(category_name) = LOWER(%s)"
        return self._execute_query(query, (category_name.strip(),), fetch_one=True)

    def has_products(self, category_id: int) -> bool:
        """Kiểm tra danh mục có chứa sản phẩm nào không."""
        query = "SELECT COUNT(*) as cnt FROM products WHERE category_id = %s"
        res = self._execute_query(query, (category_id,), fetch_one=True)
        return res["cnt"] > 0 if res else False

    def insert(self, data: dict) -> int:
        """Thêm danh mục mới. Chặn tên danh mục rỗng hoặc trùng lặp."""
        cat_name = data.get("category_name", "").strip()
        if not cat_name:
            raise ValueError("Tên danh mục không được để trống!")

        if self.get_by_name(cat_name):
            raise ValueError(f"Danh mục '{cat_name}' đã tồn tại trong hệ thống!")

        query = "INSERT INTO categories (category_name, description) VALUES (%s, %s)"
        params = (cat_name, data.get("description", "").strip())
        return self._execute_query(query, params)

    def update(self, category_id: int, data: dict) -> bool:
        """Cập nhật thông tin danh mục. Chặn rỗng hoặc trùng tên với danh mục khác."""
        cat_name = data.get("category_name", "").strip()
        if not cat_name:
            raise ValueError("Tên danh mục không được để trống!")

        existing = self.get_by_name(cat_name)
        if existing and existing["category_id"] != category_id:
            raise ValueError(f"Tên danh mục '{cat_name}' đã trùng với danh mục khác!")

        query = "UPDATE categories SET category_name = %s, description = %s WHERE category_id = %s"
        params = (cat_name, data.get("description", "").strip(), category_id)
        self._execute_query(query, params)
        return True

    def delete(self, category_id: int) -> bool:
        """
        Xóa danh mục. Nếu đang có sản phẩm thuộc danh mục thì chặn và ném ngoại lệ ValueError.
        """
        if self.has_products(category_id):
            raise ValueError("Không thể xóa danh mục đang có sản phẩm kinh doanh!")
        query = "DELETE FROM categories WHERE category_id = %s"
        self._execute_query(query, (category_id,))
        return True
