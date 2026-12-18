"""
Kiểm thử các chức năng bổ sung: phiếu nhập & giá vốn bình quân, hủy đơn, hoàn trả một phần,
báo cáo lợi nhuận, trợ lý offline, sao lưu/khôi phục, nhật ký, ràng buộc xóa và nhập giá kiểu Việt.

LƯU Ý: bộ test ghi dữ liệu thật, hãy chạy trên CSDL thử (ví dụ đặt DB_NAME=techstore_test).
Mỗi test tự tạo sản phẩm / khách hàng tạm và dọn sạch sau khi chạy.
"""
import json
import queue
import uuid
from decimal import Decimal

import pytest

from controllers import assistant_controller
from controllers.assistant_controller import (DEFAULT_ERROR_REPLY, NO_CUSTOMER_TEXT, NO_REVENUE_TEXT,
                                              AssistantController, AssistantEngine, build_data_summary)
from database.db_connection import get_connection
from models.audit_model import AuditModel
from models.backup_model import BackupModel
from models.category_model import CategoryModel
from models.customer_model import CustomerModel
from models.order_model import STATUS_CANCELLED, OrderModel
from models.product_model import ProductModel
from models.purchase_model import PurchaseModel, weighted_average_cost
from models.report_model import ReportModel
from models.supplier_model import SupplierModel
from models.user_model import UserModel
from utils.validator import parse_money, validate_positive_number


def _sql(query: str, params: tuple = ()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    conn.commit()
    cur.close()
    conn.close()


@pytest.fixture
def temp_product():
    """Sản phẩm tạm: tồn 10, giá vốn 1.000.000, giá bán 1.500.000."""
    model = ProductModel()
    cat = CategoryModel().get_all()[0]
    sup = SupplierModel().get_all()[0]
    sku = "T" + uuid.uuid4().hex[:8].upper()
    pid = model.insert({
        "sku": sku, "product_name": f"Sản phẩm test {sku}", "category_id": cat["category_id"],
        "supplier_id": sup["supplier_id"], "import_price": "1.000.000", "selling_price": "1.500.000",
        "stock_quantity": 10, "min_stock": 3, "warranty_months": 12,
    })
    yield model.get_by_id(pid)
    _sql("DELETE FROM orders WHERE order_id IN (SELECT order_id FROM order_details WHERE product_id = %s)", (pid,))
    _sql("DELETE FROM purchase_receipts WHERE receipt_id IN (SELECT receipt_id FROM purchase_details WHERE product_id = %s)", (pid,))
    _sql("DELETE FROM products WHERE product_id = %s", (pid,))


@pytest.fixture
def temp_customer():
    model = CustomerModel()
    phone = "09" + str(uuid.uuid4().int)[:8]
    cid = model.insert({"phone": phone, "full_name": "Khách Test Mới", "loyalty_points": 0})
    yield model.get_by_id(cid)
    _sql("DELETE FROM orders WHERE customer_id = %s", (cid,))
    _sql("DELETE FROM customers WHERE customer_id = %s", (cid,))


def _make_order(product, qty=2, customer=None, discount=Decimal(0)):
    total = Decimal(str(product["selling_price"])) * qty
    ok, msg, order_id = OrderModel().create_order_transaction({
        "order_code": "TEST" + uuid.uuid4().hex[:10].upper(), "customer_id": customer["customer_id"] if customer else None,
        "user_id": 1, "total_amount": total, "discount_amount": discount, "final_amount": total - discount,
        "payment_method": "Tiền mặt",
    }, [{"product_id": product["product_id"], "quantity": qty, "unit_price": product["selling_price"]}])
    assert ok, msg
    return order_id


# ---------------------------------------------------------------- nhập liệu tiền kiểu Việt
def test_parse_money_vietnamese_formats():
    assert parse_money("29.990.000") == Decimal("29990000")
    assert parse_money("29,990,000") == Decimal("29990000")
    assert parse_money("1.500.000 đ") == Decimal("1500000")
    assert parse_money("26500000.00") == Decimal("26500000.00")
    assert validate_positive_number("29.990.000") == (True, 29990000.0)
    with pytest.raises(ValueError):
        parse_money("abc")


# ---------------------------------------------------------------- phiếu nhập & giá vốn
def test_weighted_average_cost_formula():
    # (10 x 1.000.000 + 10 x 1.200.000) / 20 = 1.100.000
    assert weighted_average_cost(10, Decimal("1000000"), 10, Decimal("1200000")) == Decimal("1100000")
    # Kho đang âm / bằng 0 -> lấy giá nhập mới
    assert weighted_average_cost(0, Decimal("999"), 5, Decimal("2000")) == Decimal("2000")


def test_purchase_receipt_updates_stock_and_cost(temp_product):
    purchase = PurchaseModel()
    sup = SupplierModel().get_all()[0]
    ok, msg, rid = purchase.create_receipt(sup["supplier_id"], 1, [
        {"product_id": temp_product["product_id"], "quantity": 10, "unit_cost": Decimal("1200000")}], "test")
    assert ok, msg
    after = ProductModel().get_by_id(temp_product["product_id"])
    assert after["stock_quantity"] == 20
    assert Decimal(str(after["import_price"])) == Decimal("1100000")
    receipt = purchase.get_by_id(rid)
    assert receipt["supplier_name"] == sup["company_name"]
    assert Decimal(str(receipt["total_amount"])) == Decimal("12000000")
    assert len(purchase.get_details(rid)) == 1


def test_purchase_receipt_rolls_back_on_bad_line(temp_product):
    sup = SupplierModel().get_all()[0]
    ok, msg, _ = PurchaseModel().create_receipt(sup["supplier_id"], 1, [
        {"product_id": temp_product["product_id"], "quantity": 5, "unit_cost": Decimal("1000000")},
        {"product_id": 99999999, "quantity": 1, "unit_cost": Decimal("1000")}])
    assert not ok and "ROLLBACK" in msg
    assert ProductModel().get_by_id(temp_product["product_id"])["stock_quantity"] == 10


# ---------------------------------------------------------------- bán hàng, hủy đơn, hoàn trả
def test_order_saves_cost_price_and_warranty_by_order_code(temp_product):
    order_id = _make_order(temp_product, qty=2)
    details = OrderModel().get_order_details(order_id)
    assert Decimal(str(details[0]["cost_price"])) == Decimal("1000000")
    # Tra cứu bảo hành bằng mã hóa đơn
    order_code = OrderModel().get_by_id(order_id)["order_code"]
    found = OrderModel().check_warranty_by_identifier(order_code)
    assert len(found) == 1 and found[0]["order_code"] == order_code


def test_cannot_sell_inactive_product(temp_product):
    _sql("UPDATE products SET is_active = b'0' WHERE product_id = %s", (temp_product["product_id"],))
    total = Decimal(str(temp_product["selling_price"]))
    ok, msg, _ = OrderModel().create_order_transaction({
        "order_code": "TEST" + uuid.uuid4().hex[:10].upper(), "customer_id": None, "user_id": 1,
        "total_amount": total, "discount_amount": 0, "final_amount": total}, [
        {"product_id": temp_product["product_id"], "quantity": 1, "unit_price": total}])
    assert not ok


def test_cancel_order_restores_stock_and_points(temp_product, temp_customer):
    orders = OrderModel()
    order_id = _make_order(temp_product, qty=2, customer=temp_customer)   # 3.000.000 đ -> 30 điểm
    assert CustomerModel().get_by_id(temp_customer["customer_id"])["loyalty_points"] == 30
    assert ProductModel().get_by_id(temp_product["product_id"])["stock_quantity"] == 8

    ok, msg = orders.cancel_order(order_id)
    assert ok, msg
    assert orders.get_by_id(order_id)["status"] == STATUS_CANCELLED
    assert ProductModel().get_by_id(temp_product["product_id"])["stock_quantity"] == 10
    assert CustomerModel().get_by_id(temp_customer["customer_id"])["loyalty_points"] == 0

    ok, msg = orders.cancel_order(order_id)  # hủy lần hai phải bị chặn, tồn không bị cộng hai lần
    assert not ok
    assert ProductModel().get_by_id(temp_product["product_id"])["stock_quantity"] == 10


def test_partial_return_refunds_with_discount_ratio(temp_product, temp_customer):
    orders = OrderModel()
    # 2 x 1.500.000 = 3.000.000, giảm 300.000 (10%) -> khách trả 2.700.000
    order_id = _make_order(temp_product, qty=2, customer=temp_customer, discount=Decimal("300000"))
    detail_id = orders.get_order_details(order_id)[0]["detail_id"]
    kpi_before = ReportModel().get_kpis()

    ok, msg, refund = orders.return_item(order_id, detail_id, 1)
    assert ok, msg
    assert refund == Decimal("1350000")             # 1.500.000 x 90%
    assert ProductModel().get_by_id(temp_product["product_id"])["stock_quantity"] == 9
    order = orders.get_by_id(order_id)
    assert Decimal(str(order["refunded_amount"])) == Decimal("1350000")
    # 27 điểm ban đầu -> còn 13 điểm (1.350.000 đ)
    assert CustomerModel().get_by_id(temp_customer["customer_id"])["loyalty_points"] == 13

    kpi_after = ReportModel().get_kpis()
    assert kpi_before["total_revenue"] - kpi_after["total_revenue"] == Decimal("1350000")

    ok, _msg, _ = orders.return_item(order_id, detail_id, 5)   # vượt số còn lại
    assert not ok

    ok, _ = orders.cancel_order(order_id)  # hủy sau khi đã hoàn trả: chỉ cộng phần chưa hoàn
    assert ok
    assert ProductModel().get_by_id(temp_product["product_id"])["stock_quantity"] == 10


# ---------------------------------------------------------------- báo cáo
def test_report_series_and_profit():
    report = ReportModel()
    kpi = report.get_kpis()
    assert kpi["total_profit"] == kpi["total_revenue"] - kpi["total_cost"]
    for group in ("day", "month", "year"):
        series = report.get_revenue_series(group_by=group)
        assert sum(Decimal(str(s["revenue"])) for s in series) == kpi["total_revenue"]
    assert isinstance(report.get_top_customers(5), list)
    assert isinstance(report.get_revenue_by_category(), list)


def test_report_excludes_cancelled_orders(temp_product):
    report = ReportModel()
    before = report.get_kpis()["total_revenue"]
    order_id = _make_order(temp_product, qty=1)
    assert report.get_kpis()["total_revenue"] - before == Decimal("1500000")
    OrderModel().cancel_order(order_id)
    assert report.get_kpis()["total_revenue"] == before


# ---------------------------------------------------------------- ràng buộc xóa
def test_customer_with_orders_cannot_be_deleted(temp_product, temp_customer):
    _make_order(temp_product, qty=1, customer=temp_customer)
    with pytest.raises(ValueError, match="đã có hóa đơn"):
        CustomerModel().delete(temp_customer["customer_id"])


def test_supplier_with_products_cannot_be_deleted():
    sup = next(s for s in SupplierModel().get_all() if s["product_count"] > 0)
    with pytest.raises(ValueError, match="đang gắn với"):
        SupplierModel().delete(sup["supplier_id"])


# ---------------------------------------------------------------- tài khoản & nhật ký
def test_user_creation_rules():
    users = UserModel()
    with pytest.raises(ValueError, match="đã tồn tại"):
        users.insert({"username": "admin", "password": "123456", "full_name": "X", "role": "ADMIN"})
    with pytest.raises(ValueError, match="ít nhất 6"):
        users.insert({"username": "test_ngan", "password": "123", "full_name": "X", "role": "SALES"})
    username = "nv_" + uuid.uuid4().hex[:6]
    uid = users.insert({"username": username, "password": "matkhau1", "full_name": "Nhân viên test", "role": "SALES"})
    ok, _msg, info = users.authenticate(username, "matkhau1")
    assert ok and info["role"] == "SALES"
    users.set_active(uid, False)
    ok, msg, _ = users.authenticate(username, "matkhau1")
    assert not ok and "khóa" in msg
    _sql("DELETE FROM users WHERE user_id = %s", (uid,))


def test_audit_log_write_and_search():
    audit = AuditModel()
    marker = "MARK" + uuid.uuid4().hex[:8]
    audit.log({"user_id": 1, "username": "admin", "role": "ADMIN"}, "Kiểm thử", marker)
    rows = audit.search(marker)
    assert len(rows) == 1 and rows[0]["action"] == "Kiểm thử"
    _sql("DELETE FROM audit_logs WHERE detail = %s", (marker,))


# ---------------------------------------------------------------- trợ lý & sao lưu
def test_assistant_engine_answers_from_database():
    bot = AssistantEngine("ADMIN")
    assert "Doanh thu" in bot.answer("doanh thu thang nay")
    assert "Lợi nhuận" in bot.answer("Lợi nhuận năm nay?")
    assert "Top bán chạy" in bot.answer("top ban chay")
    assert "Tồn kho hiện tại" in bot.answer("con bao nhieu iphone")
    assert "Hoàn trả" in bot.answer("cách hoàn trả hàng")
    assert "Mình có thể trả lời" in bot.answer("thời tiết hôm nay thế nào")


def test_backup_roundtrip(tmp_path):
    backup = BackupModel()
    path = backup.export_to_file(tmp_path / "backup.json")
    data = backup.read_backup(path)
    products_before = len(ProductModel().get_all(include_inactive=True))
    assert len(data["tables"]["products"]) == products_before
    counts = backup.restore_from_file(path)
    assert counts["products"] == products_before
    assert len(ProductModel().get_all(include_inactive=True)) == products_before
    with pytest.raises(ValueError):
        bad = tmp_path / "bad.json"
        bad.write_text('{"format": "khac"}', encoding="utf-8")
        backup.read_backup(bad)


# ---------------------------------------------------------------- mã QR chuyển khoản
def test_vietqr_crc_and_fields():
    from utils.qr_helper import build_vietqr_text, crc16

    assert crc16("123456789") == "29B1"          # giá trị kiểm tra chuẩn của CRC16-CCITT
    text = build_vietqr_text("970436", "0123456789", 1250000, "HD001")
    assert "0006970436" in text                   # mã ngân hàng
    assert "01100123456789" in text               # số tài khoản
    assert "54071250000" in text                  # số tiền
    assert text[-4:] == crc16(text[:-4])          # CRC cuối chuỗi khớp phần trước nó


@pytest.mark.parametrize("role", ["SALES", "WAREHOUSE"])
def test_assistant_hides_revenue_from_non_admin(role):
    assert AssistantEngine(role).answer("Lợi nhuận tháng này") == NO_REVENUE_TEXT
    summary = build_data_summary(role)
    assert "doanh thu " not in summary and "lợi nhuận " not in summary
    assert "Lợi nhuận" in AssistantEngine("ADMIN").answer("Lợi nhuận tháng này")


def test_assistant_data_sent_out_has_no_customer_phone(temp_product, temp_customer):
    ok, msg, _ = OrderModel().create_order_transaction(
        {"order_code": "T" + uuid.uuid4().hex[:12], "customer_id": temp_customer["customer_id"], "user_id": 1,
         "total_amount": 1500000000, "discount_amount": 0, "final_amount": 1500000000},
        [{"product_id": temp_product["product_id"], "quantity": 1, "unit_price": 1500000000}])
    assert ok, msg
    phone = temp_customer["phone"]
    assert phone in AssistantEngine("SALES").answer("khách mua nhiều nhất")
    assert phone not in AssistantEngine("SALES", external=True).answer("khách mua nhiều nhất")
    for role in ("ADMIN", "SALES", "WAREHOUSE"):
        assert phone not in build_data_summary(role)
    assert temp_customer["full_name"] not in build_data_summary("WAREHOUSE")
    assert AssistantEngine("WAREHOUSE").answer("khách mua nhiều nhất") == NO_CUSTOMER_TEXT


def test_assistant_worker_always_returns_a_reply(monkeypatch):
    def boom(*_args):
        raise RuntimeError("mất kết nối")

    monkeypatch.setattr(assistant_controller, "ask_gemini", boom)
    controller = AssistantController.__new__(AssistantController)   # không cần giao diện
    controller.role, controller.history, controller.answers = "ADMIN", [], queue.Queue()
    controller.answer_offline = boom                                 # cả bộ offline cũng lỗi
    with pytest.raises(RuntimeError):
        controller._worker("doanh thu")
    assert controller.answers.get_nowait() == DEFAULT_ERROR_REPLY


def test_restore_rejects_backup_with_missing_table(tmp_path):
    backup = BackupModel()
    path = backup.export_to_file(tmp_path / "full.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["tables"]["orders"]
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(data), encoding="utf-8")
    before = len(OrderModel().get_all())
    with pytest.raises(ValueError, match="orders"):
        backup.restore_from_file(broken)
    assert len(OrderModel().get_all()) == before
