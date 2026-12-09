"""
Kiểm thử tầng Model và tính tuân thủ OOP (test_models.py).
Kiểm tra Abstract Base Class (BaseModel) và Protocol (ExportableProtocol).
"""
import pytest
from models.base_model import BaseModel, ExportableProtocol
from models.user_model import UserModel
from models.category_model import CategoryModel
from models.product_model import ProductModel, ProductItem
from models.customer_model import CustomerModel, CustomerItem
from models.supplier_model import SupplierModel
from models.order_model import OrderModel, OrderItem
from models.report_model import ReportModel


def test_base_model_inheritance():
    """Kiểm tra các Model kế thừa đúng lớp cơ sở BaseModel."""
    assert issubclass(UserModel, BaseModel)
    assert issubclass(CategoryModel, BaseModel)
    assert issubclass(ProductModel, BaseModel)
    assert issubclass(CustomerModel, BaseModel)
    assert issubclass(SupplierModel, BaseModel)
    assert issubclass(OrderModel, BaseModel)
    assert issubclass(ReportModel, BaseModel)


def test_exportable_protocol_compliance():
    """Kiểm tra tính tuân thủ Static Duck Typing (ExportableProtocol)."""
    prod_item = ProductItem({"sku": "TEST01", "product_name": "Test", "selling_price": 1000})
    cust_item = CustomerItem({"phone": "0912345678", "full_name": "Nguyen Van A"})
    ord_item = OrderItem({"order_code": "HD001", "final_amount": 500000})

    assert isinstance(prod_item, ExportableProtocol)
    assert isinstance(cust_item, ExportableProtocol)
    assert isinstance(ord_item, ExportableProtocol)

    assert isinstance(prod_item.to_row(), list)
    assert isinstance(cust_item.to_row(), list)
    assert isinstance(ord_item.to_row(), list)


def test_user_authentication():
    """Kiểm tra xác thực tài khoản đăng nhập."""
    model = UserModel()
    # Tài khoản đúng
    ok, msg, user = model.authenticate("admin", "admin123")
    assert ok is True
    assert user["username"] == "admin"
    assert user["role"] == "ADMIN"

    # Mật khẩu sai
    ok_fail, msg_fail, _ = model.authenticate("admin", "wrong_pass")
    assert ok_fail is False

    # Tài khoản không tồn tại
    ok_no, _, _ = model.authenticate("non_existent_user_999", "pass")
    assert ok_no is False


def test_category_prevent_delete_when_has_products():
    """QA Checklist: Chặn xóa danh mục nếu đang có sản phẩm thuộc danh mục."""
    cat_model = CategoryModel()
    categories = cat_model.get_all()
    assert len(categories) > 0

    # Lấy danh mục đang có sản phẩm (ví dụ Điện thoại hoặc Laptop)
    cat_with_prods = None
    for c in categories:
        if c.get("product_count", 0) > 0:
            cat_with_prods = c
            break

    assert cat_with_prods is not None
    # Gọi hàm delete phải ném ra ValueError
    with pytest.raises(ValueError, match="Không thể xóa danh mục đang có sản phẩm"):
        cat_model.delete(cat_with_prods["category_id"])


def test_product_search_accent_insensitive():
    """QA Checklist: Tìm kiếm sản phẩm không dấu vẫn ra kết quả đúng."""
    prod_model = ProductModel()
    # Tìm 'dien thoai' (không dấu)
    results = prod_model.search_products(keyword="iphone")
    assert len(results) > 0
    assert any("iPhone" in p["product_name"] for p in results)

    # Tìm bằng mã SKU chữ thường
    results_sku = prod_model.search_products(keyword="dt001")
    assert len(results_sku) >= 1
    assert results_sku[0]["sku"] == "DT001"
