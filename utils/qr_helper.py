"""
Tạo mã QR chuyển khoản theo chuẩn VietQR (qr_helper.py).

Chuỗi VietQR gồm nhiều trường nối liền nhau, mỗi trường có dạng:
    [mã trường 2 số][độ dài 2 số][giá trị]
Ví dụ trường "58" (quốc gia) = "VN" được viết thành "5802VN".
Cuối chuỗi là trường "63" chứa mã kiểm tra CRC16 để app ngân hàng biết chuỗi không bị sai.
Quét mã bằng app ngân hàng sẽ tự điền số tài khoản, số tiền và nội dung chuyển khoản.
"""
import qrcode


def field(tag, value):
    """Ghép một trường: mã trường + độ dài (2 chữ số) + giá trị."""
    return tag + str(len(value)).zfill(2) + value


def crc16(text):
    """Tính mã kiểm tra CRC16-CCITT (bắt buộc ở cuối chuỗi VietQR)."""
    crc = 0xFFFF
    for byte in text.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc = crc << 1
            crc &= 0xFFFF
    return format(crc, "04X")


def build_vietqr_text(bank_bin, account_no, amount, note):
    """
    Tạo chuỗi VietQR.
    - bank_bin: mã ngân hàng 6 số (VD Vietcombank = 970436)
    - account_no: số tài khoản nhận tiền
    - amount: số tiền (đồng)
    - note: nội dung chuyển khoản (không dấu, VD mã hóa đơn)
    """
    bank_info = field("00", bank_bin) + field("01", account_no)
    merchant = field("00", "A000000727") + field("01", bank_info) + field("02", "QRIBFTTA")

    text = field("00", "01")              # phiên bản
    text += field("01", "12")             # QR dùng một lần (có số tiền)
    text += field("38", merchant)         # thông tin tài khoản nhận
    text += field("53", "704")            # đơn vị tiền: VND
    text += field("54", str(int(amount))) # số tiền
    text += field("58", "VN")             # quốc gia
    text += field("62", field("08", note))  # nội dung chuyển khoản
    text += "6304"                        # trường CRC (giá trị tính ở dòng dưới)
    return text + crc16(text)


def make_qr_image(text, size=260):
    """Tạo ảnh QR (PIL Image) từ chuỗi."""
    img = qrcode.make(text, border=2).get_image()
    return img.resize((size, size))
