"""
Ngữ cảnh dùng chung cho các controller con (app_context.py):
người dùng đang đăng nhập, ghi nhật ký hoạt động, thông báo nổi và chuyển màn hình.
"""
from models.audit_model import AuditModel
from views.widgets import toast


class AppContext:
    def __init__(self, root, get_current_user, navigate=None, refresh_alerts=None):
        self.root = root
        self._get_current_user = get_current_user
        self.navigate = navigate or (lambda tab_id, **kwargs: None)
        self.refresh_alerts = refresh_alerts or (lambda: None)
        self.audit = AuditModel()

    @property
    def user(self) -> dict:
        return self._get_current_user() or {}

    @property
    def user_id(self) -> int:
        return self.user.get("user_id", 1)

    @property
    def role(self) -> str:
        return self.user.get("role", "")

    def log(self, action: str, detail: str = ""):
        """Ghi nhật ký hoạt động (lỗi ghi log không làm hỏng thao tác chính)."""
        self.audit.log(self.user, action, detail)

    def notify(self, message: str, kind: str = "success"):
        toast(self.root, message, kind)
