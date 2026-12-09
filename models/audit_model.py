"""
Model Nhật ký hoạt động (audit_logs): ai làm gì, lúc nào. Chỉ ghi thêm, không sửa/xóa từ giao diện.
"""
from models.base_model import BaseModel


class AuditModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="audit_logs", primary_key="log_id")

    def log(self, user: dict | None, action: str, detail: str = "") -> None:
        """
        Ghi một dòng nhật ký. Lỗi khi ghi nhật ký bị bỏ qua để không làm hỏng thao tác chính
        vừa thực hiện thành công.
        """
        try:
            user = user or {}
            self._execute_query(
                "INSERT INTO audit_logs (user_id, username, role, action, detail) VALUES (%s, %s, %s, %s, %s)",
                (user.get("user_id"), user.get("username", ""), user.get("role", ""), action[:50], (detail or "")[:500])
            )
        except Exception:
            pass

    def search(self, keyword: str = "", limit: int = 500) -> list[dict]:
        """Tìm theo người dùng / hành động / nội dung; trả về các hoạt động gần nhất."""
        if keyword and keyword.strip():
            kw = f"%{keyword.strip()}%"
            query = """
                SELECT * FROM audit_logs
                WHERE username LIKE %s OR action LIKE %s OR detail LIKE %s
                ORDER BY created_at DESC, log_id DESC LIMIT %s
            """
            return self._execute_query(query, (kw, kw, kw, limit), fetch_all=True)
        return self._execute_query("SELECT * FROM audit_logs ORDER BY created_at DESC, log_id DESC LIMIT %s",
                                   (limit,), fetch_all=True)

    def get_all(self) -> list[dict]:
        return self.search()

    def get_by_id(self, item_id: int) -> dict | None:
        return self._execute_query("SELECT * FROM audit_logs WHERE log_id = %s", (item_id,), fetch_one=True)

    def insert(self, data: dict) -> int:
        return self._execute_query(
            "INSERT INTO audit_logs (user_id, username, role, action, detail) VALUES (%s, %s, %s, %s, %s)",
            (data.get("user_id"), data.get("username", ""), data.get("role", ""), data["action"], data.get("detail", ""))
        )

    def update(self, item_id: int, data: dict) -> bool:
        raise NotImplementedError("Nhật ký hoạt động chỉ được ghi thêm, không sửa.")

    def delete(self, item_id: int) -> bool:
        raise NotImplementedError("Nhật ký hoạt động chỉ được ghi thêm, không xóa.")
