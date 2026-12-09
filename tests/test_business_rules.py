"""
Kiểm thử các Quy tắc Nghiệp vụ cốt lõi (test_business_rules.py).
Bao gồm:
- Quy tắc 1 & 2: Kiểm tra tồn kho và toàn vẹn giá bán.
- Quy tắc 3: Xóa mềm (Soft Delete).
- Quy tắc 4: Tích điểm tự động cho khách hàng.
- Kiểm thử Transaction ROLLBACK khi đơn hàng gặp lỗi.
"""
import pytest
from decimal import Decimal
from models.product_model import ProductModel
from models.customer_model import CustomerModel
from models.order_model import OrderModel
from database.db_connection import get_connection


def _hard_delete_customer(customer_id: int):
    """Chỉ dùng trong test: xóa hẳn khách hàng test cùng các hóa đơn test của khách đó."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM orders WHERE customer_id = %s", (customer_id,))
    cur.execute("DELETE FROM customers WHERE customer_id = %s", (customer_id,))
    conn.commit()
    cur.close()
    conn.close()


def test_rule_price_validation():
    """Quy tắc 2: Giá bán phải lớn hơn hoặc bằng giá nhập và giá nhập phải > 0."""
    prod_model = ProductModel()

    # Thử thêm sản phẩm với giá bán < giá nhập
    invalid_data = {
        "sku": "FAIL_PRICE_01",
        "product_name": "Sản phẩm lỗi giá",
        "category_id": 1,
        "supplier_id": 1,
        "import_price": Decimal("10000000"),
        "selling_price": Decimal("8000000"),  # Giá bán nhỏ hơn giá nhập!
        "stock_quantity": 10
    }
    with pytest.raises(ValueError, match="Giá bán không được nhỏ hơn giá nhập"):
        prod_model.insert(invalid_data)

    # Thử thêm sản phẩm với giá nhập <= 0
    invalid_import = {
        "sku": "FAIL_IMPORT_01",
        "product_name": "Sản phẩm giá nhập 0",
        "category_id": 1,
        "supplier_id": 1,
        "import_price": Decimal("0"),
        "selling_price": Decimal("500000"),
        "stock_quantity": 10
    }
    with pytest.raises(ValueError, match="Giá nhập sản phẩm phải lớn hơn 0"):
        prod_model.insert(invalid_import)


def test_rule_soft_delete():
    """Quy tắc 3: Sản phẩm đã có trong hóa đơn sẽ bị xóa mềm (is_active = 0)."""
    prod_model = ProductModel()
    order_model = OrderModel()

    # Tìm sản phẩm đã từng được bán trong order_details
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT product_id FROM order_details LIMIT 1")
    row = cur.fetchone()
    cur.close()
    conn.close()

    assert row is not None
    sold_prod_id = row["product_id"]

    # Gọi hàm delete
    prod_model.delete(sold_prod_id)

    # Kiểm tra sản phẩm vẫn còn trong CSDL nhưng is_active = 0
    prod = prod_model.get_by_id(sold_prod_id)
    assert prod is not None
    assert prod["is_active"] == 0

    # Phục hồi lại trạng thái bán để không ảnh hưởng test khác
    prod_model.update(sold_prod_id, {
        "sku": prod["sku"],
        "product_name": prod["product_name"],
        "category_id": prod["category_id"],
        "supplier_id": prod["supplier_id"],
        "brand": prod.get("brand") or "",
        "specs": prod.get("specs") or "",
        "import_price": prod["import_price"],
        "selling_price": prod["selling_price"],
        "stock_quantity": prod["stock_quantity"],
        "warranty_months": prod["warranty_months"],
        "image_path": prod.get("image_path") or "",
        "is_active": 1
    })


def test_rule_prevent_overstock_and_transaction_rollback():
    """
    Quy tắc 1 & Kiểm thử MySQL Transaction ROLLBACK:
    Nếu khách mua vượt số lượng tồn kho, hệ thống phải báo lỗi và ROLLBACK toàn bộ,
    không lưu đơn hàng rác và không trừ kho sai.
    """
    prod_model = ProductModel()
    order_model = OrderModel()

    # Lấy 1 sản phẩm có tồn kho cụ thể
    prods = prod_model.get_all(include_inactive=False)
    target_prod = prods[0]
    target_id = target_prod["product_id"]
    initial_stock = target_prod["stock_quantity"]

    # Đếm số lượng hóa đơn trước khi chạy test
    orders_before = len(order_model.get_all())

    # Cố tình mua vượt tồn kho (tồn kho + 999)
    bad_order_data = {
        "order_code": "TEST_ROLLBACK_FAIL",
        "customer_id": None,
        "user_id": 1,
        "total_amount": Decimal("999999999"),
        "discount_amount": Decimal(0),
        "final_amount": Decimal("999999999"),
        "payment_method": "Tiền mặt"
    }
    bad_cart = [{
        "product_id": target_id,
        "quantity": initial_stock + 999,  # Vượt tồn kho!
        "unit_price": target_prod["selling_price"],
    }]

    # Gọi giao dịch thanh toán
    ok, msg, order_id = order_model.create_order_transaction(bad_order_data, bad_cart)

    # Giao dịch PHẢI THẤT BẠI
    assert ok is False
    assert "không đủ số lượng mua" in msg

    # Kiểm tra tính toàn vẹn: Tồn kho KHÔNG ĐƯỢC GIẢM
    prod_after = prod_model.get_by_id(target_id)
    assert prod_after["stock_quantity"] == initial_stock

    # Số lượng đơn hàng KHÔNG ĐƯỢC TĂNG
    orders_after = len(order_model.get_all())
    assert orders_after == orders_before


def test_rule_loyalty_points_and_successful_transaction():
    """
    Quy tắc 4: Tích điểm tự động (100,000 VNĐ = 1 điểm).
    Giao dịch thành công phải trừ tồn kho chính xác và COMMIT.
    """
    cust_model = CustomerModel()
    prod_model = ProductModel()
    order_model = OrderModel()

    # Tạo khách hàng test (dọn dữ liệu còn sót của lần chạy trước nếu có)
    test_phone = "0988776655"
    existing = cust_model.get_by_phone(test_phone)
    if existing:
        _hard_delete_customer(existing["customer_id"])

    cust_id = cust_model.insert({
        "phone": test_phone,
        "full_name": "Khách Test Điểm",
        "loyalty_points": 0
    })

    # Lấy sản phẩm có tồn kho >= 2
    prods = prod_model.get_all(include_inactive=False)
    avail_prod = next(p for p in prods if p["stock_quantity"] >= 2)
    stock_before = avail_prod["stock_quantity"]

    unit_price = Decimal("500000.00")
    qty = 2
    total_amount = unit_price * qty  # 1,000,000 VNĐ -> Được 10 điểm tích lũy

    order_code = f"TEST_COMMIT_{order_model.table_name}_01"
    order_data = {
        "order_code": order_code,
        "customer_id": cust_id,
        "user_id": 1,
        "total_amount": total_amount,
        "discount_amount": Decimal(0),
        "final_amount": total_amount,
        "payment_method": "Tiền mặt"
    }
    cart = [{
        "product_id": avail_prod["product_id"],
        "quantity": qty,
        "unit_price": unit_price,
    }]

    # Chạy giao dịch
    ok, msg, new_order_id = order_model.create_order_transaction(order_data, cart)
    assert ok is True
    assert new_order_id is not None

    # Kiểm tra tồn kho đã bị trừ đúng 2 chiếc
    prod_after = prod_model.get_by_id(avail_prod["product_id"])
    assert prod_after["stock_quantity"] == stock_before - qty

    # Kiểm tra khách hàng được cộng đúng 10 điểm (1,000,000 / 100,000 = 10)
    cust_after = cust_model.get_by_id(cust_id)
    assert cust_after["loyalty_points"] == 10

    # Dọn dẹp dữ liệu test: hủy đơn (cộng trả tồn kho, trừ điểm) rồi xóa hẳn bản ghi test
    ok, _ = order_model.cancel_order(new_order_id)
    assert ok
    assert prod_model.get_by_id(avail_prod["product_id"])["stock_quantity"] == stock_before
    assert cust_model.get_by_id(cust_id)["loyalty_points"] == 0
    _hard_delete_customer(cust_id)
