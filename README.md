# Ứng dụng bán hàng công nghệ (Tkinter + MySQL)

Bài tập lớn môn Python nâng cao.

## Cài đặt

Cần **Python 3.10+** và **MySQL 8**.

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Sao chép `.env.example` thành `.env`, sửa `DB_PASSWORD` thành mật khẩu MySQL của máy mình.
File `.env` không đưa lên GitHub.

## Chạy

```bash
python database/seed_data.py     # tạo CSDL và dữ liệu mẫu (chạy một lần)
python main.py                   # mở ứng dụng
```

Đăng nhập: `admin / admin123` (Quản trị), `sales / sales123` (Thu ngân), `kho / kho123` (Thủ kho).

Chạy kiểm thử trên một CSDL riêng để không ảnh hưởng dữ liệu thật:

```powershell
$env:DB_NAME="techstore_test"
python database/seed_data.py
python -m pytest tests/
```

## Đổi tài khoản ngân hàng nhận tiền

Khi chọn **Chuyển khoản QR**, ứng dụng hiện mã VietQR. Khách quét bằng app ngân hàng sẽ tự điền
số tài khoản, số tiền và nội dung (mã hóa đơn). Đổi tài khoản nhận tiền bằng cách sửa trong `.env`:

```env
BANK_BIN=970422             # mã ngân hàng: MB 970422, Vietcombank 970436, BIDV 970418,
                            # VietinBank 970415, Techcombank 970407, ACB 970416
BANK_NAME=MB Bank
BANK_ACCOUNT_NO=0353795116
BANK_ACCOUNT_NAME=          # tên hiện trên hộp thoại, để trống cũng được
```

## Trợ lý AI (Gemini)

Lấy key tại [aistudio.google.com/apikey](https://aistudio.google.com/apikey) rồi thêm vào `.env`:

```env
GEMINI_API_KEY=key_cua_ban
```

Không có key hoặc mất mạng thì trợ lý tự trả lời offline theo từ khóa.

## Cấu trúc

```
main.py                điểm khởi chạy
config.py              đọc .env, tên cửa hàng, thư mục
database/              schema.sql, kết nối MySQL, dữ liệu mẫu
models/                truy vấn SQL (sản phẩm, hóa đơn, khách hàng, nhập kho, báo cáo...)
views/                 các màn hình Tkinter
controllers/           xử lý sự kiện, nối view với model
utils/                 kiểm tra dữ liệu, xuất Excel/CSV, ảnh, mã QR, băm mật khẩu
tests/                 kiểm thử pytest
assets/products/       ảnh sản phẩm (nguồn ảnh trong NGUON_ANH.md)
exports/               hóa đơn (exports/hoa_don), file Excel/CSV, bản sao lưu
```

View không viết câu SQL. View gọi controller, controller gọi model, model nói chuyện với MySQL.

## Một số điểm cần nhớ khi bảo vệ

**Thanh toán chạy trong một transaction.** `create_order_transaction` (models/order_model.py) khóa
dòng sản phẩm bằng `SELECT ... FOR UPDATE`, kiểm tra tồn kho, trừ kho, lưu chi tiết rồi mới `COMMIT`.
Lỗi ở bất kỳ bước nào thì `ROLLBACK`, nên không có chuyện trừ kho mà không có hóa đơn.
Hai thu ngân bán cùng chiếc cuối cùng thì chỉ một người thành công.

**Chi tiết hóa đơn lưu giá bán và giá vốn tại lúc bán.** Sau này sửa giá sản phẩm thì doanh thu,
lợi nhuận của hóa đơn cũ vẫn đúng.

**Giá vốn tính bình quân gia quyền khi nhập kho.** Ví dụ còn 10 máy giá 1.000.000 đ, nhập thêm
10 máy giá 1.200.000 đ thì giá vốn mới là 1.100.000 đ (`weighted_average_cost` trong models/purchase_model.py).

**Mã hóa đơn không bị trùng.** Mã gồm ngày giờ và 4 ký tự ngẫu nhiên, cột `order_code` trong
CSDL đặt `UNIQUE`.

**Mật khẩu không lưu dạng chữ thường.** Lưu chuỗi băm SHA-256 kèm salt (utils/security.py).
Mọi câu SQL dùng tham số `%s` để chống SQL Injection.

**Gọi Gemini chạy trong luồng phụ** (`threading`), kết quả đưa về qua `queue` nên giao diện không bị
đơ trong lúc chờ.
