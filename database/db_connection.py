"""Kết nối MySQL, khởi tạo schema và tự nâng cấp CSDL tạo từ phiên bản cũ."""
from pathlib import Path

from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

import mysql.connector
from mysql.connector import Error

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Các cột được thêm ở phiên bản này. CSDL cũ (tạo bằng schema trước đây) sẽ được ALTER bổ sung.
UPGRADE_COLUMNS = [
    ("products", "min_stock", "INT NOT NULL DEFAULT 5"),
    ("products", "is_favorite", "BIT(1) DEFAULT b'0'"),
    ("customers", "email", "VARCHAR(100) DEFAULT ''"),
    ("customers", "address", "VARCHAR(255) DEFAULT ''"),
    ("customers", "note", "VARCHAR(255) DEFAULT ''"),
    ("customers", "is_vip", "BIT(1) DEFAULT b'0'"),
    ("customers", "created_at", "DATETIME DEFAULT CURRENT_TIMESTAMP"),
    ("suppliers", "note", "VARCHAR(255) DEFAULT ''"),
    ("orders", "refunded_amount", "DECIMAL(15, 2) NOT NULL DEFAULT 0.00"),
    ("orders", "status", "VARCHAR(20) NOT NULL DEFAULT 'COMPLETED'"),
    ("orders", "cancelled_at", "DATETIME NULL"),
    ("order_details", "cost_price", "DECIMAL(15, 2) NOT NULL DEFAULT 0.00"),
    ("order_details", "returned_qty", "INT NOT NULL DEFAULT 0"),
]

_schema_checked = False


def get_connection(use_database: bool = True):
    """Mở kết nối MySQL, chọn schema từ DB_NAME khi được yêu cầu."""
    options = {
        "host": DB_HOST,
        "port": DB_PORT,
        "user": DB_USER,
        "password": DB_PASSWORD,
        "charset": "utf8mb4",
        "autocommit": False,
        "connection_timeout": 5,
    }
    if use_database:
        options["database"] = DB_NAME
    return mysql.connector.connect(**options)


def _run_schema_script(conn) -> None:
    """Chạy toàn bộ các lệnh CREATE TABLE IF NOT EXISTS trong schema.sql."""
    sql_script = SCHEMA_PATH.read_text(encoding="utf-8")
    with conn.cursor() as cursor:
        cursor.execute(sql_script)
        for _ in cursor.fetchsets():
            pass


def _add_missing_columns(conn) -> list[str]:
    """Bổ sung các cột còn thiếu (CSDL tạo từ phiên bản cũ). Trả về danh sách cột đã thêm."""
    added = []
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s",
            (DB_NAME,),
        )
        existing = {(t.lower(), c.lower()) for t, c in cursor.fetchall()}
        for table, column, ddl in UPGRADE_COLUMNS:
            if (table, column) not in existing:
                cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {ddl}")
                added.append(f"{table}.{column}")
        if "order_details.cost_price" in added:
            # Đơn cũ chưa có giá vốn lúc bán: lấy giá nhập hiện tại làm giá vốn gần đúng.
            cursor.execute(
                "UPDATE order_details d JOIN products p ON d.product_id = p.product_id "
                "SET d.cost_price = p.import_price WHERE d.cost_price = 0"
            )
    conn.commit()
    return added


def upgrade_schema() -> list[str]:
    """Tạo các bảng mới và bổ sung cột còn thiếu trên schema DB_NAME đã có."""
    with get_connection() as conn:
        _run_schema_script(conn)
        return _add_missing_columns(conn)


def ensure_schema_ready() -> None:
    """
    Gọi một lần khi đăng nhập: nếu CSDL đã có bảng users (đã seed) thì tự nâng cấp schema.
    Nếu chưa có bảng nào thì bỏ qua để lỗi 'thiếu bảng' được báo rõ ở form đăng nhập.
    """
    global _schema_checked
    if _schema_checked:
        return
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'users'",
            (DB_NAME,),
        )
        has_users, = cursor.fetchone()
    if has_users:
        upgrade_schema()
        _schema_checked = True


def init_database() -> tuple[bool, str]:
    """Tạo schema DB_NAME (nếu chưa có), các bảng còn thiếu và cột còn thiếu."""
    try:
        # Tên schema là định danh SQL, nên phải quote bằng dấu backtick.
        schema_identifier = "`" + DB_NAME.replace("`", "``") + "`"
        with get_connection(use_database=False) as conn, conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS {schema_identifier} "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        added = upgrade_schema()
        extra = f" Đã bổ sung cột: {', '.join(added)}." if added else ""
        return True, f"Khởi tạo cơ sở dữ liệu {DB_NAME} thành công.{extra}"
    except (Error, OSError) as exc:
        return False, f"Lỗi khi khởi tạo schema {DB_NAME}: {exc}"
