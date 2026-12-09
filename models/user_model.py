"""
Model quản lý Tài khoản Người dùng (users).
Thực hiện đăng nhập, phân quyền (ADMIN, SALES, WAREHOUSE) và quản lý người dùng.
"""
from models.base_model import BaseModel
from utils.security import hash_password, verify_password


class UserModel(BaseModel):
    def __init__(self):
        super().__init__(table_name="users", primary_key="user_id")

    def get_all(self) -> list[dict]:
        """Lấy danh sách tất cả người dùng (không trả về hash mật khẩu)."""
        query = """
            SELECT user_id, username, full_name, role, 
                   CAST(is_active AS UNSIGNED) AS is_active, created_at 
            FROM users 
            ORDER BY user_id ASC
        """
        return self._execute_query(query, fetch_all=True)

    def get_by_id(self, user_id: int) -> dict | None:
        """Lấy thông tin tài khoản theo user_id."""
        query = """
            SELECT user_id, username, full_name, role, 
                   CAST(is_active AS UNSIGNED) AS is_active, created_at 
            FROM users 
            WHERE user_id = %s
        """
        return self._execute_query(query, (user_id,), fetch_one=True)

    def get_by_username(self, username: str) -> dict | None:
        """Lấy thông tin tài khoản theo username."""
        query = """
            SELECT user_id, username, password_hash, full_name, role, 
                   CAST(is_active AS UNSIGNED) AS is_active, created_at 
            FROM users 
            WHERE username = %s
        """
        return self._execute_query(query, (username,), fetch_one=True)

    def authenticate(self, username: str, plain_password: str) -> tuple[bool, str, dict | None]:
        """
        Xác thực đăng nhập người dùng.
        :return: (thành công, thông báo, thông tin người dùng nếu thành công)
        """
        user = self.get_by_username(username.strip())
        if not user:
            return False, "Tài khoản không tồn tại trên hệ thống.", None

        if not user.get("is_active"):
            return False, "Tài khoản này đã bị tạm khóa.", None

        if not verify_password(plain_password, user["password_hash"]):
            return False, "Mật khẩu không chính xác.", None

        # Trả về thông tin không chứa mật khẩu
        user_info = {
            "user_id": user["user_id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"]
        }
        return True, "Đăng nhập thành công.", user_info

    ROLES = ("ADMIN", "SALES", "WAREHOUSE")

    def insert(self, data: dict) -> int:
        """
        Thêm tài khoản mới, tự động băm mật khẩu bằng SHA-256.
        Kiểm tra: tên đăng nhập 3-50 ký tự, không trùng; mật khẩu >= 6 ký tự; vai trò hợp lệ.
        """
        username = str(data.get("username", "")).strip()
        if len(username) < 3 or not username.replace("_", "").replace(".", "").isalnum():
            raise ValueError("Tên đăng nhập phải từ 3 ký tự, chỉ gồm chữ, số, dấu chấm hoặc gạch dưới!")
        if self.get_by_username(username):
            raise ValueError(f"Tên đăng nhập '{username}' đã tồn tại!")
        if len(str(data.get("password", ""))) < 6:
            raise ValueError("Mật khẩu phải có ít nhất 6 ký tự!")
        if not str(data.get("full_name", "")).strip():
            raise ValueError("Họ tên hiển thị không được để trống!")
        if data.get("role", "SALES") not in self.ROLES:
            raise ValueError("Vai trò không hợp lệ!")
        hashed = hash_password(data["password"])
        query = """
            INSERT INTO users (username, password_hash, full_name, role, is_active)
            VALUES (%s, %s, %s, %s, b'1')
        """
        params = (
            data["username"].strip(),
            hashed,
            data["full_name"].strip(),
            data.get("role", "SALES")
        )
        return self._execute_query(query, params)

    def update(self, user_id: int, data: dict) -> bool:
        """Cập nhật thông tin họ tên, vai trò và trạng thái người dùng."""
        query = """
            UPDATE users 
            SET full_name = %s, role = %s, is_active = %s
            WHERE user_id = %s
        """
        is_active_bit = 1 if data.get("is_active", 1) else 0
        params = (data["full_name"].strip(), data["role"], is_active_bit, user_id)
        self._execute_query(query, params)
        return True

    def set_active(self, user_id: int, active: bool) -> bool:
        """Khóa / mở khóa tài khoản."""
        self._execute_query("UPDATE users SET is_active = %s WHERE user_id = %s", (1 if active else 0, user_id))
        return True

    def change_password(self, user_id: int, new_password: str) -> bool:
        """Đổi mật khẩu người dùng."""
        if len(str(new_password or "")) < 6:
            raise ValueError("Mật khẩu phải có ít nhất 6 ký tự!")
        hashed = hash_password(new_password)
        query = "UPDATE users SET password_hash = %s WHERE user_id = %s"
        self._execute_query(query, (hashed, user_id))
        return True

    def delete(self, user_id: int) -> bool:
        """Khóa mềm tài khoản người dùng."""
        query = "UPDATE users SET is_active = b'0' WHERE user_id = %s"
        self._execute_query(query, (user_id,))
        return True
