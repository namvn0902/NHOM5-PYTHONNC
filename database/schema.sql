-- ========================================================
-- BÀI TẬP LỚN PYTHON NÂNG CAO: ỨNG DỤNG BÁN HÀNG CÔNG NGHỆ
-- KỊCH BẢN TẠO CƠ SỞ DỮ LIỆU MYSQL (schema.sql)
-- Mọi lệnh đều là CREATE TABLE IF NOT EXISTS nên chạy lại nhiều lần không mất dữ liệu.
-- Cột mới cho CSDL tạo từ phiên bản cũ được bổ sung trong database/db_connection.py.
-- ========================================================

-- 1. BẢNG USERS (Tài khoản người dùng và phân quyền)
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL, -- 'ADMIN', 'SALES', 'WAREHOUSE'
    is_active BIT(1) DEFAULT b'1',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. BẢNG CATEGORIES (Danh mục sản phẩm)
CREATE TABLE IF NOT EXISTS categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. BẢNG SUPPLIERS (Nhà cung cấp)
CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id INT AUTO_INCREMENT PRIMARY KEY,
    company_name VARCHAR(150) NOT NULL,
    phone VARCHAR(15) NOT NULL,
    email VARCHAR(100),
    address VARCHAR(255),
    note VARCHAR(255) DEFAULT ''
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. BẢNG PRODUCTS (Sản phẩm công nghệ)
--    import_price là giá vốn, được tính lại theo bình quân gia quyền mỗi lần lập phiếu nhập.
CREATE TABLE IF NOT EXISTS products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    category_id INT NOT NULL,
    supplier_id INT NOT NULL,
    brand VARCHAR(50),
    specs TEXT,
    import_price DECIMAL(15, 2) NOT NULL,
    selling_price DECIMAL(15, 2) NOT NULL,
    stock_quantity INT NOT NULL DEFAULT 0,
    min_stock INT NOT NULL DEFAULT 5,
    warranty_months INT DEFAULT 12,
    image_path VARCHAR(255) DEFAULT '',
    is_favorite BIT(1) DEFAULT b'0',
    is_active BIT(1) DEFAULT b'1',
    KEY idx_products_name (product_name),
    CONSTRAINT fk_prod_category FOREIGN KEY (category_id) REFERENCES categories(category_id),
    CONSTRAINT fk_prod_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. BẢNG CUSTOMERS (Khách hàng & tích điểm)
CREATE TABLE IF NOT EXISTS customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    phone VARCHAR(15) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    birth_date DATE NULL,
    email VARCHAR(100) DEFAULT '',
    address VARCHAR(255) DEFAULT '',
    note VARCHAR(255) DEFAULT '',
    is_vip BIT(1) DEFAULT b'0',
    loyalty_points INT DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. BẢNG ORDERS (Hóa đơn bán hàng)
--    status: 'COMPLETED' (hoàn tất) hoặc 'CANCELLED' (đã hủy). refunded_amount: tiền đã hoàn khi trả hàng.
CREATE TABLE IF NOT EXISTS orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    order_code VARCHAR(30) NOT NULL UNIQUE,
    customer_id INT NULL,
    user_id INT NOT NULL,
    order_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(15, 2) NOT NULL,
    discount_amount DECIMAL(15, 2) DEFAULT 0.00,
    final_amount DECIMAL(15, 2) NOT NULL,
    refunded_amount DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    payment_method VARCHAR(30) DEFAULT 'Tiền mặt',
    status VARCHAR(20) NOT NULL DEFAULT 'COMPLETED',
    cancelled_at DATETIME NULL,
    KEY idx_orders_date (order_date),
    CONSTRAINT fk_ord_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT fk_ord_user FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. BẢNG ORDER_DETAILS (Chi tiết hóa đơn, giá vốn lúc bán, số lượng đã hoàn trả)
CREATE TABLE IF NOT EXISTS order_details (
    detail_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL,
    cost_price DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    returned_qty INT NOT NULL DEFAULT 0,
    CONSTRAINT fk_det_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    CONSTRAINT fk_det_product FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. BẢNG PURCHASE_RECEIPTS (Phiếu nhập hàng)
--    supplier_name lưu tên tại thời điểm nhập để lịch sử không đổi khi sửa/xóa nhà cung cấp.
CREATE TABLE IF NOT EXISTS purchase_receipts (
    receipt_id INT AUTO_INCREMENT PRIMARY KEY,
    receipt_code VARCHAR(30) NOT NULL UNIQUE,
    supplier_id INT NULL,
    supplier_name VARCHAR(150) NOT NULL,
    user_id INT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(15, 2) NOT NULL,
    note VARCHAR(255) DEFAULT '',
    KEY idx_receipts_date (created_at),
    CONSTRAINT fk_rec_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE SET NULL,
    CONSTRAINT fk_rec_user FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. BẢNG PURCHASE_DETAILS (Chi tiết phiếu nhập)
CREATE TABLE IF NOT EXISTS purchase_details (
    detail_id INT AUTO_INCREMENT PRIMARY KEY,
    receipt_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    unit_cost DECIMAL(15, 2) NOT NULL,
    CONSTRAINT fk_pdet_receipt FOREIGN KEY (receipt_id) REFERENCES purchase_receipts(receipt_id) ON DELETE CASCADE,
    CONSTRAINT fk_pdet_product FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. BẢNG AUDIT_LOGS (Nhật ký hoạt động - chỉ ghi thêm)
CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    username VARCHAR(50) NOT NULL DEFAULT '',
    role VARCHAR(20) NOT NULL DEFAULT '',
    action VARCHAR(50) NOT NULL,
    detail VARCHAR(500) DEFAULT '',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY idx_audit_date (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
