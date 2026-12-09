"""
Kiểm thử Bảo mật (test_security.py).
Bao gồm:
- Mã hóa mật khẩu một chiều SHA-256 kết hợp chuỗi muối (Salt).
- Phòng chống SQL Injection thông qua Parameterized Queries (%s).
"""
from utils.security import hash_password, verify_password
from models.user_model import UserModel
from models.product_model import ProductModel


def test_password_hashing():
    """Kiểm tra mật khẩu được băm một chiều với SHA-256 và chuỗi muối."""
    raw_pass = "my_secret_pass_2026"
    hashed = hash_password(raw_pass)

    # Đảm bảo hash không phải là plain text
    assert hashed != raw_pass
    # Độ dài chuẩn của chuỗi băm SHA-256 (hex) là 64 ký tự
    assert len(hashed) == 64

    # Xác minh đúng mật khẩu
    assert verify_password(raw_pass, hashed) is True
    # Xác minh sai mật khẩu
    assert verify_password("wrong_password", hashed) is False


def test_sql_injection_defense():
    """
    Kiểm tra phòng thủ SQL Injection.
    Đưa chuỗi tấn công cổ điển (' OR '1'='1) vào câu truy vấn.
    Nếu hệ thống dùng %s, chuỗi này sẽ được coi là ký tự văn bản thuần, không làm lộ dữ liệu.
    """
    user_model = UserModel()

    # Thử đăng nhập với chuỗi SQL Injection
    malicious_user = "' OR '1'='1"
    ok, msg, user = user_model.authenticate(malicious_user, "any_pass")
    assert ok is False
    assert user is None

    # Thử tìm kiếm sản phẩm với chuỗi Injection
    prod_model = ProductModel()
    malicious_search = "iPhone' OR 1=1 --"
    results = prod_model.search_products(keyword=malicious_search)
    # Không được trả về toàn bộ sản phẩm vì chuỗi được coi là ký tự tìm kiếm thuần
    assert len(results) == 0
