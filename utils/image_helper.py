"""
Tiện ích xử lý hình ảnh sản phẩm bằng Pillow (PIL).
- Tìm file ảnh của sản phẩm trong assets/products (không có thì dùng no_image.png)
- Thu nhỏ ảnh (thumbnail) để hiện trên Tkinter
- Sao chép ảnh người dùng chọn vào assets/products/
"""
import shutil
from pathlib import Path

from config import PRODUCTS_IMG_DIR

from PIL import Image, ImageTk

# Bộ nhớ đệm (cache) ảnh PhotoImage để tránh bị bộ thu gom rác (garbage collector) xóa
_PHOTO_CACHE = {}


def find_image_file(image_name):
    """
    Tìm file ảnh trong assets/products.
    Nếu không có đúng tên (VD iphone_15.png) thì thử cùng tên với đuôi khác (.jpg, .jpeg, .webp)
    -> tải ảnh từ mạng về, đổi tên giống tên cũ là dùng được, không cần sửa CSDL.
    """
    path = PRODUCTS_IMG_DIR / (image_name or "no_image.png")
    if path.exists():
        return path
    for ext in (".jpg", ".jpeg", ".webp", ".png"):
        other = path.with_suffix(ext)
        if other.exists():
            return other
    return PRODUCTS_IMG_DIR / "no_image.png"


def get_product_thumbnail(image_name, size=(110, 110), master=None):
    """Mở ảnh sản phẩm, thu nhỏ vừa khung `size` và trả về PhotoImage để hiện trên Tkinter."""
    import tkinter as tk
    root = master or tk._default_root
    img_path = find_image_file(image_name)

    # Lưu lại ảnh đã tạo để lần sau không phải mở file lại.
    # Khóa gồm cả thời gian sửa file -> thay ảnh mới cùng tên vẫn hiện đúng.
    mtime = img_path.stat().st_mtime if img_path.exists() else 0
    cache_key = (id(root), str(img_path), mtime, size)
    if cache_key in _PHOTO_CACHE:
        return _PHOTO_CACHE[cache_key]

    try:
        pil_img = Image.open(img_path).convert("RGBA")
        pil_img.thumbnail(size, Image.Resampling.LANCZOS)   # thu nhỏ, giữ tỉ lệ
        # Dán vào nền trong suốt hình vuông cho các thẻ sản phẩm thẳng hàng
        card_img = Image.new("RGBA", size, (255, 255, 255, 0))
        card_img.paste(pil_img, ((size[0] - pil_img.width) // 2, (size[1] - pil_img.height) // 2))
    except Exception:
        card_img = Image.new("RGB", size, color="#E5E7EB")   # file hỏng -> ô xám

    photo = ImageTk.PhotoImage(card_img, master=root)
    _PHOTO_CACHE[cache_key] = photo
    return photo


def save_uploaded_image(source_file_path: str, sku: str) -> str:
    """
    Sao chép hình ảnh do người dùng chọn vào thư mục assets/products/.
    :return: Tên file đã lưu.
    """
    PRODUCTS_IMG_DIR.mkdir(parents=True, exist_ok=True)
    src = Path(source_file_path)
    if not src.exists():
        return ""

    ext = src.suffix.lower() or ".png"
    clean_sku = "".join(c for c in sku if c.isalnum() or c in ("-", "_")).lower()
    dest_name = f"{clean_sku}{ext}"
    dest_path = PRODUCTS_IMG_DIR / dest_name

    shutil.copy2(src, dest_path)
    return dest_name
