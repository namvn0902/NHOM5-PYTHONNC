"""
Bộ kiểm thử mở rộng cho các trường hợp biên & quy tắc kiểm định QA (test_edge_cases.py).
Kiểm tra toàn diện:
- Chặn danh mục rỗng / trùng lặp
- Chặn tên sản phẩm rỗng / trùng lặp
- Chặn mã SKU rỗng / trùng lặp (khi thêm và cập nhật)
- Kiểm tra dữ liệu không phải số (chữ cái) trong giá bán, giá nhập, tồn kho
- Tìm kiếm sản phẩm ngừng kinh doanh (include_inactive)
- Tuân thủ PrintableProtocol (to_export_row)
- Kiểm tra tính hợp lệ của ngày sinh và điểm thưởng khách hàng
- Tra cứu bảo hành với chuỗi rỗng / sản phẩm không áp dụng BH
- Chức năng nhập thêm hàng vào kho (restock)
- Xử lý hình ảnh bằng Pillow (Thumbnail generation)
"""
import pytest
from models.category_model import CategoryModel
from models.product_model import ProductModel, ProductItem
from models.customer_model import CustomerModel, CustomerItem
from models.order_model import OrderModel, OrderItem
from models.base_model import PrintableProtocol
from utils.image_helper import get_product_thumbnail


def test_empty_category_name_blocked():
    """QA Checklist: Chặn tên danh mục rỗng."""
    cat_model = CategoryModel()
    with pytest.raises(ValueError, match="Tên danh mục không được để trống"):
        cat_model.insert({"category_name": "   ", "description": "Test"})


def test_duplicate_category_name_blocked():
    """QA Checklist: Chặn tên danh mục trùng lặp."""
    cat_model = CategoryModel()
    categories = cat_model.get_all()
    assert len(categories) > 0
    existing_name = categories[0]["category_name"]

    with pytest.raises(ValueError, match="đã tồn tại trong hệ thống"):
        cat_model.insert({"category_name": existing_name, "description": "Trùng lặp"})


def test_empty_product_name_blocked():
    """QA Checklist: Chặn tên sản phẩm rỗng."""
    prod_model = ProductModel()
    with pytest.raises(ValueError, match="Tên sản phẩm không được để trống"):
        prod_model.insert({
            "sku": "SKU_EMPTY_NAME_01",
            "product_name": "   ",
            "category_id": 1,
            "supplier_id": 1,
            "import_price": 1000000,
            "selling_price": 1500000,
            "stock_quantity": 5
        })


def test_duplicate_product_name_blocked():
    """QA Checklist: Chặn tên sản phẩm trùng lặp."""
    prod_model = ProductModel()
    prods = prod_model.get_all(include_inactive=True)
    assert len(prods) > 0
    existing_name = prods[0]["product_name"]

    with pytest.raises(ValueError, match="đã tồn tại trong hệ thống"):
        prod_model.insert({
            "sku": "SKU_NEW_DUP_NAME_01",
            "product_name": existing_name,
            "category_id": 1,
            "supplier_id": 1,
            "import_price": 1000000,
            "selling_price": 1500000,
            "stock_quantity": 5
        })


def test_empty_and_duplicate_sku_blocked():
    """QA Checklist: SKU phải duy nhất và không được để trống."""
    prod_model = ProductModel()

    # Rỗng
    with pytest.raises(ValueError, match="Mã SKU sản phẩm không được để trống"):
        prod_model.insert({
            "sku": "   ",
            "product_name": "Sản phẩm test SKU rỗng",
            "category_id": 1,
            "supplier_id": 1,
            "import_price": 1000000,
            "selling_price": 1500000,
            "stock_quantity": 5
        })

    # Trùng SKU
    prods = prod_model.get_all(include_inactive=True)
    existing_sku = prods[0]["sku"]
    with pytest.raises(ValueError, match="đã tồn tại trong hệ thống"):
        prod_model.insert({
            "sku": existing_sku,
            "product_name": "Sản phẩm test trùng SKU 99",
            "category_id": 1,
            "supplier_id": 1,
            "import_price": 1000000,
            "selling_price": 1500000,
            "stock_quantity": 5
        })


def test_product_update_sku_and_prevent_conflict():
    """Kiểm tra cho phép cập nhật SKU và chặn nếu SKU bị trùng với SP khác."""
    prod_model = ProductModel()
    prods = prod_model.get_all(include_inactive=True)
    assert len(prods) >= 2
    p1 = prods[0]
    p2 = prods[1]

    # Thử đổi SKU của p1 thành SKU của p2 -> Phải bị chặn
    with pytest.raises(ValueError, match="đã tồn tại ở sản phẩm khác"):
        prod_model.update(p1["product_id"], {
            "sku": p2["sku"],
            "product_name": p1["product_name"],
            "category_id": p1["category_id"],
            "supplier_id": p1["supplier_id"],
            "brand": p1.get("brand") or "",
            "specs": p1.get("specs") or "",
            "import_price": p1["import_price"],
            "selling_price": p1["selling_price"],
            "stock_quantity": p1["stock_quantity"],
            "warranty_months": p1["warranty_months"],
            "image_path": p1.get("image_path") or "",
            "is_active": p1["is_active"]
        })


def test_text_and_negative_price_and_stock_validation():
    """QA Checklist: Giá bán và số lượng tồn kho không được âm hoặc nhập chữ cái."""
    prod_model = ProductModel()

    # Nhập chữ cái vào giá bán
    with pytest.raises(ValueError, match="Giá bán sản phẩm phải lớn hơn 0"):
        prod_model.insert({
            "sku": "SKU_TEXT_PRICE",
            "product_name": "SP chữ cái giá bán",
            "category_id": 1,
            "supplier_id": 1,
            "import_price": 1000000,
            "selling_price": "mot_trieu",
            "stock_quantity": 5
        })

    # Nhập chữ cái vào số lượng tồn kho
    with pytest.raises(ValueError, match="Số lượng tồn kho phải là số nguyên không âm"):
        prod_model.insert({
            "sku": "SKU_TEXT_STOCK",
            "product_name": "SP chữ cái tồn kho",
            "category_id": 1,
            "supplier_id": 1,
            "import_price": 1000000,
            "selling_price": 1500000,
            "stock_quantity": "nam_chiec"
        })

    # Số lượng tồn kho âm
    with pytest.raises(ValueError, match="Số lượng tồn kho không được âm"):
        prod_model.insert({
            "sku": "SKU_NEG_STOCK",
            "product_name": "SP tồn kho âm",
            "category_id": 1,
            "supplier_id": 1,
            "import_price": 1000000,
            "selling_price": 1500000,
            "stock_quantity": -10
        })


def test_search_inactive_products_support():
    """Tìm kiếm sản phẩm hỗ trợ tham số include_inactive để quản lý kho."""
    prod_model = ProductModel()
    all_prods = prod_model.get_all(include_inactive=True)
    assert len(all_prods) > 0

    # Tìm kiếm bình thường (chỉ active)
    active_search = prod_model.search_products(keyword="", include_inactive=False)
    assert all(p["is_active"] == 1 for p in active_search)

    # Tìm kiếm bao gồm cả inactive
    full_search = prod_model.search_products(keyword="", include_inactive=True)
    assert len(full_search) >= len(active_search)


def test_printable_protocol_syllabus_compliance():
    """Kiểm tra tuân thủ PrintableProtocol với phương thức to_export_row()."""
    prod_item = ProductItem({"sku": "P01", "product_name": "Test", "selling_price": 5000})
    cust_item = CustomerItem({"phone": "0988111222", "full_name": "Test Customer"})
    ord_item = OrderItem({"order_code": "HD999", "final_amount": 100000})

    assert isinstance(prod_item, PrintableProtocol)
    assert isinstance(cust_item, PrintableProtocol)
    assert isinstance(ord_item, PrintableProtocol)

    assert isinstance(prod_item.to_export_row(), list)
    assert isinstance(cust_item.to_export_row(), list)
    assert isinstance(ord_item.to_export_row(), list)


def test_customer_invalid_birth_date_and_points():
    """Kiểm tra tính hợp lệ ngày sinh (YYYY-MM-DD hoặc DD/MM/YYYY) và điểm thưởng."""
    cust_model = CustomerModel()

    # Ngày sinh không hợp lệ
    with pytest.raises(ValueError, match="Ngày sinh không đúng định dạng"):
        cust_model.insert({
            "phone": "0977112233",
            "full_name": "Khách Ngày Sai",
            "birth_date": "sai_ngay_32_13",
            "loyalty_points": 0
        })

    # Điểm thưởng âm
    with pytest.raises(ValueError, match="Điểm tích lũy không được âm"):
        cust_model.insert({
            "phone": "0977112234",
            "full_name": "Khách Điểm Âm",
            "birth_date": "1998-05-12",
            "loyalty_points": -50
        })


def test_warranty_empty_identifier_guard():
    """Tra cứu bảo hành với chuỗi rỗng phải trả về danh sách rỗng, không crash và không nhầm lẫn."""
    order_model = OrderModel()
    res1 = order_model.check_warranty_by_identifier("")
    res2 = order_model.check_warranty_by_identifier("    ")
    assert res1 == []
    assert res2 == []


def test_product_restock_stock_quantity():
    """Kiểm tra nghiệp vụ nhập thêm hàng vào kho (Restock)."""
    prod_model = ProductModel()
    prods = prod_model.get_all(include_inactive=False)
    p = prods[0]
    p_id = p["product_id"]
    stock_before = p["stock_quantity"]

    # Nhập thêm 15 chiếc
    prod_model.update_stock(p_id, 15)
    p_after = prod_model.get_by_id(p_id)
    assert p_after["stock_quantity"] == stock_before + 15

    # Khôi phục lại
    prod_model.update_stock(p_id, -15)
    p_restored = prod_model.get_by_id(p_id)
    assert p_restored["stock_quantity"] == stock_before


def test_pillow_product_thumbnail_generation():
    """Kiểm tra thư viện Pillow tạo ảnh Thumbnail thành công mà không báo lỗi."""
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    try:
        # Thử lấy ảnh của 1 sản phẩm có trong mẫu
        photo = get_product_thumbnail("iphone_15_prm.png", size=(80, 80), master=root)
        assert photo is not None

        # Thử lấy ảnh không tồn tại -> fallback no_image
        photo_fallback = get_product_thumbnail("non_existent_image_xyz.png", size=(80, 80), master=root)
        assert photo_fallback is not None
    finally:
        root.destroy()


def test_receipt_dialog_rendering():
    """Kiểm tra cửa sổ xem trước hóa đơn và hàm show_receipt_dialog render không lỗi."""
    import tkinter as tk
    from views.order_history_view import show_receipt_dialog
    from models.order_model import OrderModel

    root = tk.Tk()
    root.withdraw()
    try:
        order_model = OrderModel()
        orders = order_model.get_all()
        assert len(orders) > 0
        order_info = order_model.get_by_id(orders[0]["order_id"])
        details = order_model.get_order_details(orders[0]["order_id"])
        show_receipt_dialog(root, order_info, details)

        dialogs = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
        assert len(dialogs) >= 1
        for d in dialogs:
            d.destroy()
    finally:
        root.destroy()


def test_gui_lifecycle_and_rbac_tabs():
    """Kiểm tra vòng đời GUI và phân quyền các tab cho ADMIN, SALES, WAREHOUSE."""
    import tkinter as tk
    from controllers.main_controller import MainController

    root = tk.Tk()
    root.withdraw()
    try:
        app = MainController(root)

        # 1. Admin login -> tất cả 9 màn hình
        app.login_view.entry_username.insert(0, "admin")
        app.login_view.entry_password.insert(0, "admin123")
        app.auth_controller.handle_login()
        assert app.current_user["role"] == "ADMIN"
        all_tabs = {"pos", "order", "customer", "product", "inventory", "supplier", "report", "assistant", "system"}
        assert set(app.tabs.keys()) == all_tabs

        # Chuyển qua từng màn hình: mỗi màn phải nạp dữ liệu không lỗi
        for tab_id in all_tabs:
            app.switch_tab(tab_id)
            root.update_idletasks()
            assert app.active_tab == tab_id

        # 2. Sales login -> Bán hàng, Hóa đơn, Khách hàng, Trợ lý
        app.show_login_screen()
        app.login_view.entry_username.insert(0, "sales")
        app.login_view.entry_password.insert(0, "sales123")
        app.auth_controller.handle_login()
        assert app.current_user["role"] == "SALES"
        assert set(app.tabs.keys()) == {"pos", "order", "customer", "assistant"}
        assert app.tabs["order"].btn_cancel_order.winfo_manager() == "pack"   # thu ngân vẫn hủy được

        # 3. Warehouse login -> Sản phẩm, Kho hàng, Nhà cung cấp, Hóa đơn, Trợ lý
        app.show_login_screen()
        app.login_view.entry_username.insert(0, "kho")
        app.login_view.entry_password.insert(0, "kho123")
        app.auth_controller.handle_login()
        assert app.current_user["role"] == "WAREHOUSE"
        assert set(app.tabs.keys()) == {"product", "inventory", "supplier", "order", "assistant"}
        # Thủ kho chỉ xem hóa đơn: không có nút Hủy đơn / Hoàn trả, gọi thẳng cũng bị chặn
        order_view = app.tabs["order"]
        assert not order_view.btn_cancel_order.winfo_manager()
        assert not order_view.btn_return_item.winfo_manager()
        import controllers.order_controller as oc
        warned = []
        old_warning = oc.messagebox.showwarning
        oc.messagebox.showwarning = lambda *a, **k: warned.append(a)
        try:
            app.controllers["order"].cancel_order()
            app.controllers["order"].return_item()
        finally:
            oc.messagebox.showwarning = old_warning
        assert len(warned) == 2 and "Không có quyền" in warned[0][0]

        # 4. Sai mật khẩu -> báo lỗi ngay trên form, không vào hệ thống
        app.show_login_screen()
        app.login_view.entry_username.insert(0, "admin")
        app.login_view.entry_password.insert(0, "sai_mat_khau")
        app.auth_controller.handle_login()
        assert "Mật khẩu không chính xác" in app.login_view.lbl_error.cget("text")
    finally:
        root.destroy()

