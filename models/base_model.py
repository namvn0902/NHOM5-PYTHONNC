"""
Tầng Model Cơ sở: Định nghĩa Lớp trừu tượng BaseModel và Protocol xuất dữ liệu.
Tuân thủ chuẩn bài giảng OOP: Abstract Base Classes (ABC) và Static Duck Typing (Protocol).
"""
from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable
from database.db_connection import get_connection


@runtime_checkable
class PrintableProtocol(Protocol):
    """
    Protocol quy định giao diện cho các đối tượng có khả năng xuất dữ liệu ra file Excel/CSV.
    Tuân thủ đúng bài giảng OOP: Static Duck Typing (Protocol) FIT-HaUI.
    """
    def to_row(self) -> list:
        """Chuyển đổi thông tin đối tượng thành danh sách các cột để ghi file."""
        ...

    def to_export_row(self) -> list:
        """Phương thức quy định trong slide bài giảng để xuất dòng báo cáo."""
        ...


# Alias để đảm bảo tương thích ngược 100% với ExportableProtocol
ExportableProtocol = PrintableProtocol


class BaseModel(ABC):
    """
    Lớp cơ sở trừu tượng cho tất cả các Model trong hệ thống.
    Bắt buộc các Model con phải cài đặt đầy đủ các thao tác CRUD cơ bản.
    """

    def __init__(self, table_name: str, primary_key: str):
        self.table_name = table_name
        self.primary_key = primary_key

    def _execute_query(self, query: str, params: tuple = None, fetch_one: bool = False, fetch_all: bool = False):
        """
        Hàm trợ giúp thực thi câu lệnh SQL có tham số hóa (%s).
        Tự động đóng kết nối và xử lý lỗi kết nối an toàn.
        """
        conn = get_connection()
        cursor = conn.cursor(dictionary=True, buffered=True)
        try:
            cursor.execute(query, params or ())
            if fetch_one:
                result = cursor.fetchone()
            elif fetch_all:
                result = cursor.fetchall()
            else:
                conn.commit()
                result = cursor.lastrowid
            return result
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
            conn.close()

    @abstractmethod
    def get_all(self) -> list[dict]:
        """Lấy toàn bộ danh sách bản ghi từ bảng."""
        pass

    @abstractmethod
    def get_by_id(self, item_id: int) -> dict | None:
        """Lấy thông tin một bản ghi theo khóa chính."""
        pass

    @abstractmethod
    def insert(self, data: dict) -> int:
        """Thêm mới một bản ghi và trả về ID vừa sinh."""
        pass

    @abstractmethod
    def update(self, item_id: int, data: dict) -> bool:
        """Cập nhật dữ liệu của bản ghi theo ID."""
        pass

    @abstractmethod
    def delete(self, item_id: int) -> bool:
        """Xóa hoặc ngừng hoạt động một bản ghi theo ID."""
        pass
