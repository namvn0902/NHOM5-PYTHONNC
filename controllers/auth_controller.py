"""
Controller Quản lý Xác thực Đăng nhập & Phiên làm việc (auth_controller.py).
Kết nối MySQL được kiểm tra lúc bấm đăng nhập; lỗi được báo ngay trên form để thử lại.
"""
from database.db_connection import ensure_schema_ready
from models.audit_model import AuditModel
from models.user_model import UserModel
from views.login_view import LoginView


def describe_db_error(err_text: str) -> str:
    """Chuyển lỗi MySQL thành hướng dẫn tiếng Việt dễ hiểu."""
    lower = err_text.lower()
    if "1146" in err_text or "doesn't exist" in lower:
        return ("Cơ sở dữ liệu chưa có đủ bảng (ví dụ bảng users). "
                "Hãy chạy: python database/seed_data.py để khởi tạo dữ liệu.")
    if "1049" in err_text or "unknown database" in lower:
        return ("Không tìm thấy cơ sở dữ liệu khai báo trong file .env. "
                "Kiểm tra DB_NAME hoặc chạy: python database/seed_data.py.")
    if "1045" in err_text or "access denied" in lower:
        return "MySQL từ chối truy cập: kiểm tra DB_USER / DB_PASSWORD trong file .env."
    return f"Không kết nối được MySQL Server ({err_text}). Kiểm tra dịch vụ MySQL và file .env."


class AuthController:
    def __init__(self, view: LoginView, on_login_success_callback):
        self.view = view
        self.model = UserModel()
        self.audit = AuditModel()
        self.on_login_success = on_login_success_callback
        self.view.bind_login_action(self.handle_login)

    def handle_login(self):
        """Xử lý sự kiện đăng nhập."""
        username = self.view.get_username()
        password = self.view.get_password()
        if not username or not password:
            self.view.show_error("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu!")
            return

        self.view.set_busy(True)
        try:
            ensure_schema_ready()
            ok, message, user_info = self.model.authenticate(username, password)
        except Exception as e:
            self.view.set_busy(False)
            self.view.show_error(describe_db_error(str(e)))
            return
        self.view.set_busy(False)

        if not ok:
            self.view.show_error(message)
            return

        self.audit.log(user_info, "Đăng nhập", f"{user_info['full_name']} vào ca làm việc")
        self.view.clear_inputs()
        self.on_login_success(user_info)
