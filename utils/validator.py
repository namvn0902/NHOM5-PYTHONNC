"""
Module tiện ích kiểm tra tính hợp lệ dữ liệu và định dạng tiền tệ.
"""
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def validate_phone(phone: str) -> bool:
    """
    Kiểm tra số điện thoại Việt Nam hợp lệ (10 chữ số, bắt đầu bằng 03, 05, 07, 08, 09).
    """
    if not phone:
        return False
    pattern = r"^(03|05|07|08|09)\d{8}$"
    return bool(re.match(pattern, phone.strip()))


def validate_email(email: str) -> bool:
    """
    Kiểm tra địa chỉ email hợp lệ.
    """
    if not email:
        return True  # Cho phép để trống email
    pattern = r"^[\w\.-]+@[\w\.-]+\.\w{2,}$"
    return bool(re.match(pattern, email.strip()))


def parse_money(val: any) -> Decimal:
    """
    Đọc số tiền theo nhiều kiểu gõ: '29.990.000', '29,990,000', '29990000', '29990000.00', '1.500.000 đ'.
    :raise ValueError: khi chuỗi không phải số tiền hợp lệ.
    """
    if isinstance(val, Decimal):
        return val
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return Decimal(str(val))
    s = str(val if val is not None else "").strip()
    for token in ("đ", "VNĐ", "VND", "₫", " "):
        s = s.replace(token, "")
    if not s:
        raise ValueError("Số tiền đang để trống!")
    # Có nhóm 3 chữ số ngăn bởi dấu chấm hoặc phẩy => dấu ngăn cách hàng nghìn
    if re.fullmatch(r"-?\d{1,3}([.,]\d{3})+", s):
        s = s.replace(".", "").replace(",", "")
    else:
        s = s.replace(",", "")
    try:
        result = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"'{val}' không phải là số hợp lệ!")
    if not result.is_finite():
        raise ValueError(f"'{val}' không phải là số hợp lệ!")
    return result


def validate_positive_number(val: any, allow_zero: bool = False) -> tuple[bool, float]:
    """
    Kiểm tra một giá trị có phải là số dương hợp lệ không (chấp nhận kiểu gõ 1.500.000).
    :return: (True/False, giá trị float đã parse)
    """
    try:
        num = float(parse_money(val))
    except (ValueError, TypeError):
        return False, 0.0
    if allow_zero and num >= 0:
        return True, num
    if not allow_zero and num > 0:
        return True, num
    return False, 0.0


def format_currency(amount: any) -> str:
    """
    Định dạng tiền tệ theo chuẩn Việt Nam Đồng (VD: 25,990,000 đ).
    """
    try:
        if amount is None or amount == "":
            val = Decimal(0)
        elif isinstance(amount, (int, float, Decimal)):
            val = Decimal(str(amount))
        else:
            cleaned = str(amount).replace(",", "").replace("đ", "").replace("VND", "").strip()
            val = Decimal(cleaned) if cleaned else Decimal(0)
        # Định dạng dấu phẩy ngăn cách hàng nghìn
        return f"{val:,.0f} đ".replace(",", ".")
    except Exception:
        return "0 đ"


def remove_accents(text: str) -> str:
    """
    Chuyển đổi chuỗi tiếng Việt có dấu thành không dấu để hỗ trợ tìm kiếm linh hoạt.
    Ví dụ: 'Điện thoại' -> 'Dien thoai'
    """
    if not text:
        return ""
    # Chuyển ký tự 'Đ' và 'đ'
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    result = "".join([c for c in nfkd if not unicodedata.combining(c)])
    return result.lower().strip()


def format_datetime(value: any, with_time: bool = True) -> str:
    """Hiển thị ngày giờ theo kiểu Việt Nam: 25/12/2026 14:30."""
    if value is None or value == "":
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M" if with_time else "%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return str(value)


def parse_date(text: str) -> date | None:
    """Đọc ngày dạng dd/mm/yyyy hoặc yyyy-mm-dd. Chuỗi rỗng => None. Sai định dạng => ValueError."""
    s = (text or "").strip()
    if not s:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Ngày '{s}' không đúng định dạng dd/mm/yyyy!")
