"""
Script nạp dữ liệu mẫu vào CSDL MySQL (seed_data.py).
Quy tắc:
- Sử dụng random.seed(20260713) cố định để báo cáo và biểu đồ đồng nhất.
- Đọc dữ liệu từ thư mục data/ (categories.json, suppliers_sample.csv, products_sample.csv, customers_sample.csv).
- Tạo các tài khoản chuẩn (admin, sales, kho) với mật khẩu băm SHA-256.
"""
import csv
import json
import random
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

# Thêm thư mục gốc vào sys.path để import các module
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config import DATA_DIR, RANDOM_SEED
from mysql.connector import Error
from database.db_connection import get_connection, init_database
from utils.security import hash_password

# Mức tồn tối thiểu theo danh mục và các sản phẩm yêu thích mẫu (★ nổi lên đầu màn Bán hàng)
MIN_STOCK_BY_CATEGORY = {"Điện thoại": 6, "Laptop": 6, "Máy tính bảng": 5, "Tai nghe": 8, "Phụ kiện": 10}
FAVORITE_SKUS = {"DT001", "DT002", "TN001", "PK001"}
VIP_MIN_POINTS = 200
SAMPLE_DAYS = 120


def seed_users(cursor):
    """Tạo các tài khoản mặc định nếu chưa có."""
    default_users = [
        ("admin", "admin123", "Quản trị viên Hệ thống", "ADMIN"),
        ("sales", "sales123", "Nguyễn Văn Thu Ngân", "SALES"),
        ("kho", "kho123", "Trần Văn Thủ Kho", "WAREHOUSE")
    ]
    query = """
        INSERT INTO users (username, password_hash, full_name, role, is_active)
        VALUES (%s, %s, %s, %s, b'1')
        ON DUPLICATE KEY UPDATE full_name = VALUES(full_name), role = VALUES(role)
    """
    for uname, pwd, fname, role in default_users:
        hashed = hash_password(pwd)
        cursor.execute(query, (uname, hashed, fname, role))
    print("-> Đã nạp tài khoản người dùng: admin/admin123, sales/sales123, kho/kho123")


def seed_categories(cursor):
    """Nạp danh mục sản phẩm từ file data/categories.json."""
    cat_file = DATA_DIR / "categories.json"

    with open(cat_file, "r", encoding="utf-8") as f:
        categories = json.load(f)

    query = """
        INSERT INTO categories (category_name, description)
        VALUES (%s, %s)
        ON DUPLICATE KEY UPDATE description = VALUES(description)
    """
    for c in categories:
        cursor.execute(query, (c["category_name"], c["description"]))
    print(f"-> Đã nạp {len(categories)} danh mục từ {cat_file.name}")


def seed_suppliers(cursor):
    """Nạp danh sách nhà cung cấp từ data/suppliers_sample.csv."""
    sup_file = DATA_DIR / "suppliers_sample.csv"

    with open(sup_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cursor.execute("SELECT supplier_id FROM suppliers WHERE company_name = %s", (row["company_name"],))
            if not cursor.fetchone():
                insert_query = """
                    INSERT INTO suppliers (company_name, phone, email, address)
                    VALUES (%s, %s, %s, %s)
                """
                cursor.execute(insert_query, (row["company_name"], row["phone"], row["email"], row["address"]))
    print(f"-> Đã nạp/kiểm tra nhà cung cấp từ {sup_file.name}")


def seed_products(cursor):
    """Nạp sản phẩm từ data/products_sample.csv."""
    prod_file = DATA_DIR / "products_sample.csv"

    # Lấy danh sách danh mục để map id
    cursor.execute("SELECT category_id, category_name FROM categories")
    cat_map = {row[1]: row[0] for row in cursor.fetchall()}

    # Lấy danh sách nhà cung cấp để map id
    cursor.execute("SELECT supplier_id, company_name FROM suppliers")
    sup_map = {row[1]: row[0] for row in cursor.fetchall()}

    count = 0
    with open(prod_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cat_id = cat_map[row["category_name"]]
            sup_id = sup_map[row["supplier_name"]]

            cursor.execute("SELECT product_id FROM products WHERE sku = %s", (row["sku"],))
            if not cursor.fetchone():
                insert_query = """
                    INSERT INTO products (sku, product_name, category_id, supplier_id,
                                          brand, specs, import_price, selling_price,
                                          stock_quantity, min_stock, warranty_months, image_path,
                                          is_favorite, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, b'1')
                """
                cursor.execute(insert_query, (
                    row["sku"],
                    row["product_name"],
                    cat_id,
                    sup_id,
                    row["brand"],
                    row["specs"],
                    Decimal(row["import_price"]),
                    Decimal(row["selling_price"]),
                    int(row["stock_quantity"]),
                    MIN_STOCK_BY_CATEGORY.get(row["category_name"], 5),
                    int(row["warranty_months"]),
                    row["image_path"],
                    1 if row["sku"] in FAVORITE_SKUS else 0,
                ))
                count += 1
    print(f"-> Đã nạp {count} sản phẩm công nghệ từ {prod_file.name}")


def seed_customers(cursor):
    """Nạp khách hàng từ data/customers_sample.csv."""
    cust_file = DATA_DIR / "customers_sample.csv"

    count = 0
    with open(cust_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cursor.execute("SELECT customer_id FROM customers WHERE phone = %s", (row["phone"],))
            if not cursor.fetchone():
                insert_query = """
                    INSERT INTO customers (phone, full_name, birth_date, loyalty_points, is_vip)
                    VALUES (%s, %s, %s, %s, %s)
                """
                points = int(row["loyalty_points"])
                cursor.execute(insert_query, (
                    row["phone"],
                    row["full_name"],
                    row["birth_date"] or None,
                    points,
                    1 if points >= VIP_MIN_POINTS else 0,
                ))
                count += 1
    print(f"-> Đã nạp {count} khách hàng thân thiết từ {cust_file.name}")


def seed_orders(cursor):
    """
    Tạo đơn hàng mẫu trải đều SAMPLE_DAYS ngày gần nhất (cuối tuần bán nhiều hơn) để báo cáo
    theo ngày / tháng có dữ liệu. Có vài đơn đã hủy và vài đơn hoàn trả một phần để minh họa.
    """
    cursor.execute("SELECT COUNT(*) FROM orders")
    if cursor.fetchone()[0] > 0:
        print("-> Đã tồn tại đơn hàng trong CSDL, bỏ qua bước sinh đơn hàng mẫu.")
        return

    cursor.execute("SELECT product_id, selling_price, import_price FROM products WHERE is_active = b'1' ORDER BY product_id")
    products = cursor.fetchall()
    if not products:
        return
    cursor.execute("SELECT customer_id FROM customers ORDER BY customer_id")
    customers = [row[0] for row in cursor.fetchall()]
    cursor.execute("SELECT user_id FROM users WHERE username IN ('sales', 'admin') ORDER BY username DESC")
    cashiers = [row[0] for row in cursor.fetchall()]

    payment_methods = ["Tiền mặt", "Chuyển khoản QR", "Quẹt thẻ POS"]
    rng = random.Random(RANDOM_SEED)
    now = datetime.now()
    order_counter = cancelled = returned = 0

    for day_offset in range(SAMPLE_DAYS, 0, -1):
        day = now - timedelta(days=day_offset)
        busy = day.weekday() >= 5
        for _ in range(rng.randint(1, 4) if busy else rng.randint(0, 2)):
            order_date = day.replace(hour=rng.randint(8, 20), minute=rng.randint(0, 59), second=rng.randint(0, 59))
            order_counter += 1
            order_code = f"HD{order_date.strftime('%Y%m%d')}-{order_counter:04d}"
            cust_id = rng.choice(customers) if customers and rng.random() > 0.3 else None

            items, total_amount = [], Decimal(0)
            for p_id, price, cost in rng.sample(products, k=min(rng.randint(1, 3), len(products))):
                qty = 1 if rng.random() < 0.75 else 2
                total_amount += Decimal(str(price)) * qty
                items.append([p_id, qty, Decimal(str(price)), Decimal(str(cost)), 0])

            discount = Decimal(0)
            if total_amount > 20000000 and rng.random() > 0.5:
                discount = Decimal(500000)
            final_amount = total_amount - discount

            status, refunded = "COMPLETED", Decimal(0)
            roll = rng.random()
            if roll < 0.03:
                status = "CANCELLED"
                cancelled += 1
            elif roll < 0.06:
                line = items[0]
                line[4] = 1
                refunded = (line[2] * (final_amount / total_amount)).quantize(Decimal("1"))
                returned += 1

            cursor.execute("""
                INSERT INTO orders (order_code, customer_id, user_id, order_date, total_amount, discount_amount,
                                    final_amount, refunded_amount, payment_method, status, cancelled_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (order_code, cust_id, rng.choice(cashiers), order_date, total_amount, discount, final_amount,
                  refunded, rng.choice(payment_methods), status,
                  order_date + timedelta(hours=2) if status == "CANCELLED" else None))
            ord_id = cursor.lastrowid
            for p_id, qty, u_price, cost, ret in items:
                cursor.execute("""
                    INSERT INTO order_details (order_id, product_id, quantity, unit_price, cost_price, returned_qty)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (ord_id, p_id, qty, u_price, cost, ret))

    print(f"-> Đã tạo {order_counter} đơn hàng mẫu trong {SAMPLE_DAYS} ngày "
          f"({cancelled} đơn đã hủy, {returned} đơn có hoàn trả).")


def seed_purchases(cursor):
    """Tạo phiếu nhập mẫu (mỗi khoảng 2 tuần một phiếu) để màn Lịch sử nhập có dữ liệu."""
    cursor.execute("SELECT COUNT(*) FROM purchase_receipts")
    if cursor.fetchone()[0] > 0:
        print("-> Đã tồn tại phiếu nhập, bỏ qua bước sinh phiếu nhập mẫu.")
        return
    cursor.execute("SELECT supplier_id, company_name FROM suppliers ORDER BY supplier_id")
    suppliers = cursor.fetchall()
    cursor.execute("SELECT product_id, import_price, supplier_id FROM products ORDER BY product_id")
    products = cursor.fetchall()
    cursor.execute("SELECT user_id FROM users WHERE username = 'kho'")
    row = cursor.fetchone()
    if not suppliers or not products or not row:
        return
    user_id = row[0]
    rng = random.Random(RANDOM_SEED + 1)
    now = datetime.now()
    count = 0
    for day_offset in range(SAMPLE_DAYS, 0, -14):
        sup_id, sup_name = rng.choice(suppliers)
        own = [p for p in products if p[2] == sup_id] or products
        lines = []
        for p_id, cost, _ in rng.sample(own, k=min(rng.randint(2, 4), len(own))):
            unit_cost = (Decimal(str(cost)) * Decimal(str(rng.uniform(0.96, 1.0)))).quantize(Decimal("1000"))
            lines.append((p_id, rng.randint(3, 12), unit_cost))
        created = (now - timedelta(days=day_offset)).replace(hour=9, minute=rng.randint(0, 59), second=0)
        count += 1
        code = f"PN{created.strftime('%Y%m%d')}-{count:04d}"
        total = sum((q * c for _, q, c in lines), Decimal(0))
        cursor.execute("""
            INSERT INTO purchase_receipts (receipt_code, supplier_id, supplier_name, user_id, created_at, total_amount, note)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (code, sup_id, sup_name, user_id, created, total, "Nhập hàng định kỳ"))
        rid = cursor.lastrowid
        for p_id, qty, unit_cost in lines:
            cursor.execute("INSERT INTO purchase_details (receipt_id, product_id, quantity, unit_cost) VALUES (%s, %s, %s, %s)",
                           (rid, p_id, qty, unit_cost))
    print(f"-> Đã tạo {count} phiếu nhập mẫu.")


def run_seed() -> bool:
    """Khởi tạo schema và nạp dữ liệu mẫu trong một giao dịch."""
    ok, msg = init_database()
    print(f"[*] {msg}")
    if not ok:
        return False

    try:
        with get_connection() as conn, conn.cursor() as cursor:
            seed_users(cursor)
            seed_categories(cursor)
            seed_suppliers(cursor)
            seed_products(cursor)
            seed_customers(cursor)
            seed_orders(cursor)
            seed_purchases(cursor)
            conn.commit()
    except (Error, OSError, KeyError, ValueError) as exc:
        # Khi đóng kết nối, MySQL hủy giao dịch chưa commit.
        print(f"[!] Lỗi khi nạp dữ liệu: {exc}", file=sys.stderr)
        return False

    print("Đã nạp dữ liệu mẫu vào MySQL.")
    return True


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if run_seed() else 1)
