"""
Module bảo mật hệ thống: Băm mật khẩu bằng SHA-256 kèm chuỗi muối (Salt).
Tuân thủ tiêu chuẩn an toàn thông tin, tuyệt đối không lưu plain-text mật khẩu.
"""
import hashlib

# Chuỗi muối mặc định của hệ thống
DEFAULT_SALT = "FIT_HaUI_TechStore_2026"


def hash_password(password: str, salt: str = DEFAULT_SALT) -> str:
    """
    Băm mật khẩu người dùng với SHA-256 kết hợp chuỗi muối.
    :param password: Mật khẩu dạng chuỗi thường.
    :param salt: Chuỗi muối bảo mật.
    :return: Chuỗi mã băm hexadecimal 64 ký tự.
    """
    salted = f"{salt}${password}".encode("utf-8")
    return hashlib.sha256(salted).hexdigest()


def verify_password(plain_password: str, hashed_password: str, salt: str = DEFAULT_SALT) -> bool:
    """
    Xác minh mật khẩu người dùng nhập vào có trùng khớp với bản băm trong CSDL không.
    :param plain_password: Mật khẩu người dùng nhập.
    :param hashed_password: Chuỗi băm lưu trong CSDL.
    :param salt: Chuỗi muối đã dùng khi băm.
    :return: True nếu đúng mật khẩu, ngược lại False.
    """
    computed = hash_password(plain_password, salt)
    return computed == hashed_password
