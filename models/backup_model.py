"""
Sao lưu & khôi phục toàn bộ dữ liệu MySQL ra/vào một file JSON.
- Sao lưu: SELECT * từng bảng, đổi Decimal/datetime/BIT sang kiểu JSON được.
- Khôi phục: GHI ĐÈ toàn bộ dữ liệu trong một transaction (tắt kiểm tra khóa ngoại tạm thời).
"""
import json
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from config import BACKUP_DIR
from database.db_connection import get_connection

# Thứ tự bảng: bảng cha trước bảng con
BACKUP_TABLES = [
    "users", "categories", "suppliers", "products", "customers",
    "orders", "order_details", "purchase_receipts", "purchase_details", "audit_logs",
]
FORMAT_TAG = "techstore-mysql-backup"


def _to_json_value(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, (bytes, bytearray)):  # cột BIT(1)
        return int.from_bytes(value, "big")
    return value


class BackupModel:
    """Lớp tiện ích sao lưu/khôi phục (không kế thừa BaseModel vì làm việc trên nhiều bảng)."""

    def export_to_file(self, file_path: str | Path | None = None) -> Path:
        """Xuất toàn bộ dữ liệu ra file JSON. Trả về đường dẫn file."""
        if file_path is None:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            file_path = BACKUP_DIR / f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        file_path = Path(file_path)

        data = {"format": FORMAT_TAG, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tables": {}}
        with get_connection() as conn, conn.cursor(dictionary=True) as cursor:
            for table in BACKUP_TABLES:
                cursor.execute(f"SELECT * FROM `{table}`")
                rows = cursor.fetchall()
                data["tables"][table] = [{k: _to_json_value(v) for k, v in row.items()} for row in rows]

        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return file_path

    @staticmethod
    def read_backup(file_path: str | Path) -> dict:
        """Đọc và kiểm tra file sao lưu."""
        data = json.loads(Path(file_path).read_text(encoding="utf-8"))
        if data.get("format") != FORMAT_TAG or not isinstance(data.get("tables"), dict):
            raise ValueError("File không phải bản sao lưu của ứng dụng này!")
        # Thiếu bảng mà vẫn khôi phục thì bảng đó bị xóa trắng, nên phải từ chối ngay từ đầu.
        missing = [t for t in BACKUP_TABLES if not isinstance(data["tables"].get(t), list)]
        if missing:
            raise ValueError("File sao lưu thiếu dữ liệu của bảng: " + ", ".join(missing))
        # Tên cột được ghép vào câu INSERT nên chỉ chấp nhận chữ, số và gạch dưới.
        for rows in data["tables"].values():
            for row in rows:
                if not isinstance(row, dict) or not all(re.fullmatch(r"\w+", c) for c in row):
                    raise ValueError("File sao lưu có dòng dữ liệu không hợp lệ!")
        return data

    def restore_from_file(self, file_path: str | Path) -> dict:
        """
        Ghi đè toàn bộ dữ liệu bằng nội dung file sao lưu (một transaction).
        :return: số dòng đã khôi phục của từng bảng.
        """
        data = self.read_backup(file_path)
        counts = {}
        conn = get_connection()
        try:
            conn.start_transaction()
            cursor = conn.cursor()
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
            for table in reversed(BACKUP_TABLES):
                cursor.execute(f"DELETE FROM `{table}`")
            for table in BACKUP_TABLES:
                rows = data["tables"].get(table, [])
                counts[table] = len(rows)
                for row in rows:
                    cols = list(row.keys())
                    col_sql = ", ".join(f"`{c}`" for c in cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    cursor.execute(f"INSERT INTO `{table}` ({col_sql}) VALUES ({placeholders})",
                                   tuple(row[c] for c in cols))
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
            conn.commit()
            cursor.close()
        except Exception:
            conn.rollback()
            try:
                with conn.cursor() as c2:
                    c2.execute("SET FOREIGN_KEY_CHECKS = 1")
            except Exception:
                pass
            raise
        finally:
            conn.close()
        return counts
