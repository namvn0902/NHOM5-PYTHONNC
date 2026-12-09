"""
Module cấu hình ứng dụng Quản lý bán hàng công nghệ.
Đọc thông số kết nối MySQL từ file .env.
"""
import os
import sys
from pathlib import Path
from site import addsitedir
from sysconfig import get_platform

BASE_DIR = Path(__file__).resolve().parent

# Bản bàn giao kèm các thư viện CPython 3.11 cho Windows x64.
vendor_dir = BASE_DIR / ".vendor"
if vendor_dir.is_dir() and sys.version_info[:2] == (3, 11) and get_platform() == "win-amd64":
    addsitedir(str(vendor_dir))

from dotenv import load_dotenv

# Tải cấu hình từ .env
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Cấu hình CSDL MySQL
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "techstore_db")

# Tài khoản nhận tiền khi khách chọn "Chuyển khoản QR" (sửa trong file .env)
BANK_BIN = os.getenv("BANK_BIN", "970422")              # mã ngân hàng, 970422 = MB Bank
BANK_NAME = os.getenv("BANK_NAME", "MB Bank")
BANK_ACCOUNT_NO = os.getenv("BANK_ACCOUNT_NO", "0353795116")
BANK_ACCOUNT_NAME = os.getenv("BANK_ACCOUNT_NAME", "")  # để trống: app ngân hàng tự hiện tên khi quét

# Trợ lý AI: có GEMINI_API_KEY trong .env thì dùng Gemini, không có thì trả lời offline
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

# Cấu hình Thư mục tài nguyên và dữ liệu
ASSETS_DIR = BASE_DIR / "assets"
PRODUCTS_IMG_DIR = ASSETS_DIR / "products"
DATA_DIR = BASE_DIR / "data"
EXPORTS_DIR = BASE_DIR / "exports"           # file Excel/CSV xuất ra
INVOICE_DIR = EXPORTS_DIR / "hoa_don"        # hóa đơn in ra (.txt / .html)
BACKUP_DIR = EXPORTS_DIR / "backups"         # bản sao lưu CSDL (.json)

# Seed cố định cho số liệu ngẫu nhiên (theo yêu cầu đề cương)
RANDOM_SEED = 20260713

# Tên và thông tin cửa hàng (in lên hóa đơn) - đổi tên cửa hàng ở đây
STORE_NAME = "Cửa hàng Công nghệ"
APP_NAME = "Quản lý bán hàng - " + STORE_NAME
APP_HOTLINE = "0353 795 116"
APP_ADDRESS = "Bắc Từ Liêm, Hà Nội"
