"""
Controller Trợ lý AI (assistant_controller.py).

Hai chế độ:
1. Có GEMINI_API_KEY trong file .env -> hỏi Gemini (AI thật của Google). Trước khi hỏi, app gửi kèm
   bản tóm tắt số liệu THẬT của cửa hàng (doanh thu, tồn kho, bán chạy...) để AI trả lời đúng số.
2. Không có key (hoặc mất mạng) -> AssistantEngine trả lời theo từ khóa, chạy offline.

Gọi API mất vài giây nên chạy trong một luồng (thread) riêng để giao diện không bị đơ.
Luồng phụ đặt câu trả lời vào hàng đợi (queue), luồng giao diện cứ 200ms kiểm tra hàng đợi một lần.
"""
import queue
import re
import threading
from datetime import date, timedelta

from config import GEMINI_API_KEY, GEMINI_MODEL, STORE_NAME

from models.customer_model import CustomerModel
from models.order_model import STATUS_LABELS, OrderModel
from models.product_model import ProductModel
from models.report_model import ReportModel
from utils.validator import format_currency, format_datetime, remove_accents

HOW_TO = [
    (("hoan tra", "tra hang", "tra lai"),
     "Hoàn trả: vào màn Hóa đơn → chọn hóa đơn → chọn dòng sản phẩm ở bảng chi tiết → bấm '↩ Hoàn trả dòng đã chọn' "
     "và nhập số lượng. Tồn kho được cộng lại, tiền hoàn chia theo tỷ lệ giảm giá của đơn, điểm của khách bị trừ tương ứng."),
    (("huy don", "huy hoa don", "huy"),
     "Hủy đơn: màn Hóa đơn → chọn hóa đơn → '✖ Hủy đơn'. Tồn kho phần chưa hoàn trả được cộng lại, điểm khách bị trừ, "
     "hóa đơn vẫn lưu với trạng thái 'Đã hủy' và không tính vào doanh thu."),
    (("nhap hang", "phieu nhap", "nhap kho"),
     "Nhập hàng: màn Kho hàng → tab 'Lập phiếu nhập' → chọn nhà cung cấp, thêm từng dòng (sản phẩm, số lượng, giá nhập) "
     "→ 'TẠO PHIẾU NHẬP'. Tồn kho được cộng và giá vốn tính lại theo bình quân gia quyền. "
     "Cần chỉnh gấp số lượng thì dùng 'Nhập nhanh'."),
    (("ban hang", "thanh toan", "lap hoa don", "ban"),
     "Bán hàng: màn Bán hàng → gõ tên/SKU (hoặc quét mã vạch rồi Enter) → bấm ＋ trên thẻ sản phẩm → nhập SĐT khách để "
     "tích điểm → nhập giảm giá, khách đưa → 'THANH TOÁN' (phím F9)."),
    (("them san pham", "san pham moi", "sua san pham", "ngung ban"),
     "Sản phẩm: màn Sản phẩm → điền form bên phải → '＋ Thêm mới'. Chọn dòng trong bảng để sửa rồi 'Lưu thay đổi'. "
     "Sản phẩm đã có hóa đơn khi xóa sẽ chuyển sang 'Ngừng kinh doanh' để giữ lịch sử."),
    (("sao luu", "khoi phuc", "backup"),
     "Sao lưu: màn Hệ thống → tab 'Sao lưu & khôi phục' → 'Sao lưu ngay' (file JSON trong exports/backups). "
     "Khôi phục ghi đè toàn bộ dữ liệu, app tự sao lưu dữ liệu hiện tại trước và yêu cầu gõ XAC NHAN."),
    (("bao hanh",),
     "Bảo hành: màn Hóa đơn → tab 'Tra cứu bảo hành' → nhập SĐT khách hoặc mã hóa đơn → 'Tra cứu'. "
     "Hạn bảo hành tính từ ngày mua theo số tháng bảo hành của sản phẩm."),
    (("tich diem", "diem"),
     "Tích điểm: cứ 100.000 đ khách thực trả = 1 điểm, cộng tự động khi thanh toán có SĐT khách. "
     "Hủy đơn / hoàn trả sẽ trừ lại số điểm tương ứng."),
    (("tai khoan", "mat khau", "nhan vien"),
     "Tài khoản: quản trị viên vào màn Hệ thống → tab 'Tài khoản' để tạo tài khoản mới, khóa/mở khóa hoặc đặt lại mật khẩu."),
    (("bao cao", "thong ke", "xuat excel"),
     "Báo cáo: màn Báo cáo (chỉ quản trị viên) → chọn khoảng ngày, nhóm theo ngày/tháng/năm → '⭳ Xuất báo cáo' ra Excel/CSV."),
]

# Nhóm dữ liệu theo vai trò, khớp với quyền xem trên các màn hình:
# doanh thu / giá vốn / lợi nhuận chỉ Quản trị (màn Báo cáo); thông tin khách hàng chỉ Quản trị và Thu ngân.
REVENUE_ROLES = ("ADMIN",)
CUSTOMER_ROLES = ("ADMIN", "SALES")

NO_REVENUE_TEXT = ("Tài khoản của bạn không có quyền xem doanh thu, giá vốn và lợi nhuận. "
                   "Các số liệu này chỉ Quản trị được xem ở màn Báo cáo.")
NO_CUSTOMER_TEXT = "Tài khoản của bạn không có quyền xem thông tin khách hàng."
DEFAULT_ERROR_REPLY = "Xin lỗi, hiện chưa trả lời được câu hỏi này. Vui lòng thử lại."


def help_text(role: str) -> str:
    """Danh sách nội dung hỏi được, tùy theo quyền của vai trò."""
    lines = ["Mình có thể trả lời:"]
    if role in REVENUE_ROLES:
        lines.append("• Doanh thu / lợi nhuận: hôm nay, hôm qua, tuần này, 7 ngày, tháng này, tháng trước, năm nay")
    lines.append("• Hàng sắp hết, còn bao nhiêu <tên sản phẩm>")
    customers = "khách mua nhiều nhất, " if role in CUSTOMER_ROLES else ""
    lines.append(f"• Top bán chạy, {customers}hóa đơn gần đây, tra mã hóa đơn HD…")
    lines.append("• Cách bán hàng / nhập hàng / hủy đơn / hoàn trả / bảo hành / sao lưu / tích điểm")
    return "\n".join(lines)


class AssistantEngine:
    def __init__(self, role: str = "", external: bool = False):
        """role: vai trò người hỏi. external=True khi câu trả lời sẽ được gửi ra dịch vụ ngoài (Gemini),
        lúc đó bỏ thông tin định danh khách hàng."""
        self.role = role
        self.external = external
        self.report = ReportModel()
        self.products = ProductModel()
        self.orders = OrderModel()
        self.customers = CustomerModel()

    @staticmethod
    def _period(q: str) -> tuple[date | None, date | None, str]:
        today = date.today()
        if "hom qua" in q:
            d = today - timedelta(days=1)
            return d, d, "hôm qua"
        if "7 ngay" in q:
            return today - timedelta(days=6), today, "7 ngày qua"
        if "tuan truoc" in q:
            start = today - timedelta(days=today.weekday() + 7)
            return start, start + timedelta(days=6), "tuần trước"
        if "tuan" in q:
            return today - timedelta(days=today.weekday()), today, "tuần này"
        if "thang truoc" in q:
            end = today.replace(day=1) - timedelta(days=1)
            return end.replace(day=1), end, f"tháng {end:%m/%Y}"
        if "thang" in q:
            return today.replace(day=1), today, f"tháng {today:%m/%Y}"
        if "nam" in q:
            return today.replace(month=1, day=1), today, f"năm {today.year}"
        if "tat ca" in q or "tong cong" in q or "tu truoc" in q:
            return None, None, "toàn bộ thời gian"
        return today, today, "hôm nay"

    def answer(self, question: str) -> str:
        q = remove_accents(question)
        q = re.sub(r"\s+", " ", q)
        if not q:
            return help_text(self.role)

        if any(k in q for k in ("cach", "huong dan", "lam sao", "lam the nao", "the nao de")):
            for keys, text in HOW_TO:
                if any(k in q for k in keys):
                    return text
            return help_text(self.role)

        code = re.search(r"\b(hd[\w-]{6,})", q)
        if code:
            found = self.orders.get_all(keyword=code.group(1).upper())
            if not found:
                return f"Không tìm thấy hóa đơn nào có mã chứa '{code.group(1).upper()}'."
            o = found[0]
            details = self.orders.get_order_details(o["order_id"])
            items = "\n".join(f"  - {d['quantity']} x {d['product_name']}" for d in details)
            customer = "" if self.external else f" · Khách: {o.get('customer_name') or 'Khách lẻ'}"
            return (f"Hóa đơn {o['order_code']} ({STATUS_LABELS.get(o['status'], o['status'])})\n"
                    f"Thời gian: {format_datetime(o['order_date'])}{customer}\n"
                    f"Thanh toán: {format_currency(o['final_amount'])} ({o['payment_method']})\n{items}")

        if any(k in q for k in ("doanh thu", "doanh so", "loi nhuan", "ban duoc", "thu duoc", "kiem duoc")):
            if self.role not in REVENUE_ROLES:
                return NO_REVENUE_TEXT
            start, end, label = self._period(q)
            k = self.report.get_kpis(start, end)
            return (f"Kết quả {label}:\n"
                    f"• Doanh thu: {format_currency(k['total_revenue'])} từ {k['total_orders']} hóa đơn\n"
                    f"• Lợi nhuận: {format_currency(k['total_profit'])} (giá vốn {format_currency(k['total_cost'])})\n"
                    f"• Sản phẩm bán ra: {k['items_sold']} · trung bình {format_currency(k['avg_order_value'])}/đơn")

        if any(k in q for k in ("sap het", "het hang", "can nhap", "ton thap", "thieu hang")):
            low = self.products.get_low_stock()
            if not low:
                return "Tất cả sản phẩm đang bán đều trên mức tồn tối thiểu. 👍"
            lines = [f"  - {p['product_name']} ({p['sku']}): còn {p['stock_quantity']} / tối thiểu {p['min_stock']}"
                     for p in low[:12]]
            more = f"\n  … và {len(low) - 12} sản phẩm khác" if len(low) > 12 else ""
            return f"Có {len(low)} sản phẩm cần nhập thêm:\n" + "\n".join(lines) + more

        if "con bao nhieu" in q or q.startswith("ton ") or " ton kho" in q or "con hang" in q:
            kw = q
            for word in ("con bao nhieu", "ton kho", "con hang", "khong", "san pham", "may", "chiec", "cai", "?", "ton "):
                kw = kw.replace(word, " ")
            kw = re.sub(r"\s+", " ", kw).strip()
            found = self.products.search_products(keyword=kw) if kw else []
            if not found:
                return f"Không tìm thấy sản phẩm nào khớp '{kw}'. Thử gõ tên ngắn hơn, ví dụ 'còn bao nhiêu iphone'."
            return "Tồn kho hiện tại:\n" + "\n".join(
                f"  - {p['product_name']} ({p['sku']}): {p['stock_quantity']} chiếc · giá {format_currency(p['selling_price'])}"
                for p in found[:10])

        if any(k in q for k in ("ban chay", "top san pham", "san pham nao ban", "chay nhat")):
            start, end, label = self._period(q) if any(w in q for w in ("hom", "tuan", "thang", "nam", "ngay")) else (None, None, "toàn bộ thời gian")
            top = self.report.get_top_selling_products(5, start, end)
            if not top:
                return f"Chưa có sản phẩm nào được bán trong {label}."
            show_sales = self.role in REVENUE_ROLES
            return f"Top bán chạy ({label}):\n" + "\n".join(
                f"  {i}. {p['product_name']} - {int(p['total_sold'])} chiếc"
                + (f" · {format_currency(p['total_sales'])}" if show_sales else "")
                for i, p in enumerate(top, 1))

        if "khach" in q and any(k in q for k in ("nhieu nhat", "top", "vip", "than thiet", "chi tieu")):
            if self.role not in CUSTOMER_ROLES:
                return NO_CUSTOMER_TEXT
            top = self.customers.get_top_customers(5)
            if not top:
                return "Chưa có khách hàng thành viên nào mua hàng."
            return "Khách hàng chi tiêu nhiều nhất:\n" + "\n".join(
                f"  {i}. {'★ ' if c.get('is_vip') else ''}{c['full_name']}"
                + ("" if self.external else f" ({c['phone']})") + " - "
                f"{c['order_count']} đơn · {format_currency(c['total_spent'])} · {c['loyalty_points']} điểm"
                for i, c in enumerate(top, 1))

        if any(k in q for k in ("hoa don gan", "don gan", "don moi", "giao dich gan", "hoa don moi")):
            recent = self.orders.get_recent(5)
            if not recent:
                return "Chưa có hóa đơn nào."
            return "5 hóa đơn gần nhất:\n" + "\n".join(
                f"  - {o['order_code']} · {format_datetime(o['order_date'])} · "
                + ("" if self.external else f"{o.get('customer_name') or 'Khách lẻ'} · ") +
                f"{format_currency(o['final_amount'])} · {STATUS_LABELS.get(o['status'], o['status'])}" for o in recent)

        if any(q.startswith(k) for k in ("xin chao", "chao", "hello", "hi")):
            return "Chào bạn! " + help_text(self.role)

        return "Mình chưa hiểu câu hỏi này. " + help_text(self.role)


def build_data_summary(role: str):
    """Tóm tắt số liệu hiện tại của cửa hàng thành văn bản để gửi kèm câu hỏi cho Gemini.
    Chỉ gồm những nhóm dữ liệu vai trò đó được xem; không gửi số điện thoại hay tên khách trên hóa đơn."""
    report = ReportModel()
    today = date.today()
    lines = [f"Hôm nay là {today:%d/%m/%Y}."]

    last_month_end = today.replace(day=1) - timedelta(days=1)
    periods = (("Hôm nay", today, today),
                              ("Hôm qua", today - timedelta(days=1), today - timedelta(days=1)),
                              ("Tuần này", today - timedelta(days=today.weekday()), today),
                              ("Tháng này", today.replace(day=1), today),
                              (f"Tháng trước ({last_month_end:%m/%Y})", last_month_end.replace(day=1), last_month_end),
                              ("Năm nay", today.replace(month=1, day=1), today))
    for label, start, end in periods if role in REVENUE_ROLES else ():
        k = report.get_kpis(start, end)
        lines.append(f"{label}: doanh thu {format_currency(k['total_revenue'])}, {k['total_orders']} hóa đơn, "
                     f"lợi nhuận {format_currency(k['total_profit'])}, bán {k['items_sold']} sản phẩm.")

    lines.append("\nTồn kho từng sản phẩm đang bán (tên | SKU | danh mục | hãng | tồn | tồn tối thiểu | giá bán | bảo hành):")
    for p in ProductModel().search_products():
        lines.append(f"- {p['product_name']} | {p['sku']} | {p.get('category_name') or ''} | {p.get('brand') or ''} | "
                     f"{p['stock_quantity']} | {p['min_stock']} | {format_currency(p['selling_price'])} | "
                     f"{p.get('warranty_months') or 0} tháng")

    # Tính sẵn danh sách sắp hết hàng theo đúng quy tắc của phần mềm (tồn <= tồn tối thiểu),
    # không để AI tự so sánh vì AI hay hiểu sai.
    low = ProductModel().get_low_stock()
    lines.append("\nSản phẩm sắp hết hàng, cần nhập thêm (quy tắc: tồn kho <= tồn tối thiểu):")
    lines += [f"- {p['product_name']} ({p['sku']}): còn {p['stock_quantity']}, tối thiểu {p['min_stock']}"
              for p in low] or ["- Không có sản phẩm nào."]

    lines.append("\n10 hóa đơn gần nhất (mã | thời gian | tiền thanh toán | hình thức | trạng thái):")
    orders = OrderModel()
    for o in orders.get_recent(10):
        items = ", ".join(f"{d['quantity']} x {d['product_name']}" for d in orders.get_order_details(o["order_id"]))
        lines.append(f"- {o['order_code']} | {format_datetime(o['order_date'])} | "
                     f"{format_currency(o['final_amount'])} | {o['payment_method']} | "
                     f"{STATUS_LABELS.get(o['status'], o['status'])} | {items}")

    lines.append("\nTop 5 bán chạy từ trước đến nay:")
    for p in report.get_top_selling_products(5):
        sales = f", {format_currency(p['total_sales'])}" if role in REVENUE_ROLES else ""
        lines.append(f"- {p['product_name']}: {int(p['total_sold'])} chiếc{sales}")

    if role in CUSTOMER_ROLES:
        lines.append("\nTop 5 khách hàng chi tiêu nhiều nhất:")
        for c in CustomerModel().get_top_customers(5):
            lines.append(f"- {c['full_name']}: {c['order_count']} đơn, "
                         f"{format_currency(c['total_spent'])}, {c['loyalty_points']} điểm")

    if role not in REVENUE_ROLES:
        lines.append("\nQUYỀN CỦA NGƯỜI HỎI: không được xem doanh thu, giá vốn, lợi nhuận. Nếu được hỏi thì từ chối, "
                     "không tự cộng các hóa đơn ở trên để suy ra doanh thu.")
    if role not in CUSTOMER_ROLES:
        lines.append("Người hỏi không được xem thông tin khách hàng.")
    return "\n".join(lines)


GUIDE_TEXT = "\n".join("- " + text for _, text in HOW_TO)

SYSTEM_PROMPT = f"""Bạn là trợ lý trong phần mềm quản lý bán hàng của {STORE_NAME} (cửa hàng bán điện thoại, laptop, phụ kiện).
Người hỏi là nhân viên hoặc quản lý cửa hàng. Trả lời ngắn gọn bằng tiếng Việt.
Viết văn bản thường, không dùng định dạng markdown (không có dấu ** hay #); liệt kê thì mỗi ý một dòng bắt đầu bằng "-".

Cách trả lời:
- Câu hỏi về số liệu cửa hàng (doanh thu, tồn kho, hóa đơn, khách hàng...): chỉ dùng số liệu bên dưới, không tự bịa số.
  Nếu có mục "KẾT QUẢ TRA CỨU CHO CÂU HỎI NÀY" thì đó là số liệu chính xác do phần mềm tính sẵn, ưu tiên dùng.
- Câu hỏi cách sử dụng phần mềm: dựa vào phần HƯỚNG DẪN SỬ DỤNG.
- Câu hỏi kiến thức chung (so sánh, tư vấn sản phẩm, cách chăm sóc khách...): được trả lời bằng hiểu biết của bạn,
  nhưng giá bán, tồn kho, bảo hành thì lấy theo số liệu của cửa hàng.
- Chỉ khi thật sự không có dữ liệu thì mới nói là không có, và gợi ý màn hình nào trong phần mềm có thể xem được.

Quy định của cửa hàng: 100.000 đ khách trả = 1 điểm tích lũy; hóa đơn đã hủy không tính vào doanh thu;
phiếu nhập kho tính lại giá vốn theo bình quân gia quyền.

HƯỚNG DẪN SỬ DỤNG PHẦN MỀM:
{GUIDE_TEXT}

SỐ LIỆU HIỆN TẠI:
"""


def lookup_for_question(question, role):
    """Cho bộ trả lời offline tra trước câu hỏi; nếu nó hiểu được thì gửi kèm kết quả để Gemini dùng số chính xác
    (ví dụ: tra mã hóa đơn, tồn kho một sản phẩm, doanh thu theo khoảng thời gian)."""
    try:
        result = AssistantEngine(role, external=True).answer(question)
    except Exception:
        return ""
    if result.startswith(("Mình chưa hiểu", "Mình có thể trả lời", "Chào bạn")):
        return ""
    return "\n\nKẾT QUẢ TRA CỨU CHO CÂU HỎI NÀY:\n" + result


# Model dự phòng: model chính quá tải (503), hết lượt (429) hoặc không tồn tại (404) thì thử lần lượt các model này
FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-flash-latest")
RETRY_STATUS = (404, 429, 500, 503, 504)
TIMEOUT_MS = 60_000                     # mỗi model tối đa 60 giây (model 3.5 flash thường mất 30-40 giây)


def ask_gemini(question, history, role):
    """Gửi câu hỏi (kèm lịch sử hội thoại) cho Gemini và trả về câu trả lời dạng chuỗi."""
    import httpx                      # đi kèm google-genai
    from google import genai          # chỉ cần cài thư viện google-genai khi dùng Gemini
    from google.genai import errors, types

    # Mặc định thư viện tự thử lại nhiều lần khi máy chủ báo 503 (quá tải), có thể treo vài phút.
    # Ở đây không tự thử lại mà chuyển ngay sang model dự phòng.
    client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(
        timeout=TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1)))
    contents = history + [{"role": "user", "parts": [{"text": question}]}]
    config = types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT + build_data_summary(role)
                                         + lookup_for_question(question, role))

    last_error = None
    for model in [GEMINI_MODEL] + [m for m in FALLBACK_MODELS if m != GEMINI_MODEL]:
        try:
            response = client.models.generate_content(model=model, contents=contents, config=config)
            return response.text or "Xin lỗi, mình không trả lời được câu hỏi này."
        except errors.APIError as e:
            if e.code not in RETRY_STATUS:    # lỗi key sai (400/403)... thì báo luôn, thử model khác cũng vô ích
                raise
            last_error = e
        except httpx.TimeoutException as e:
            last_error = e
    raise last_error


class AssistantController:
    def __init__(self, view, ctx):
        self.view = view
        self.ctx = ctx
        self.role = ctx.role
        self.engine = AssistantEngine(self.role)  # bộ trả lời offline
        self.use_gemini = bool(GEMINI_API_KEY)
        self.history = []                        # lịch sử hội thoại gửi cho Gemini
        self.answers = queue.Queue()             # luồng phụ đặt câu trả lời vào đây
        self.waiting = False                     # đang chờ Gemini trả lời thì không nhận câu hỏi mới
        self._greeted = False
        self.view.bind_send(self.handle_question)
        self.view.btn_clear.config(command=self.reset)
        self.view.set_mode("Gemini AI" if self.use_gemini else "Offline (chưa có API key)")
        blocked = []
        if self.role not in REVENUE_ROLES:
            blocked += ["Doanh thu hôm nay", "Doanh thu tháng này", "Lợi nhuận tháng này"]
        if self.role not in CUSTOMER_ROLES:
            blocked.append("Khách mua nhiều nhất")
        self.view.hide_suggestions(blocked)

    def load_data(self):
        if not self._greeted:
            name = self.ctx.user.get("full_name", "bạn")
            self.view.append("bot", f"Xin chào {name}! " + help_text(self.role))
            self._greeted = True

    def focus_search(self):
        self.view.focus_search()

    def reset(self):
        if self.waiting:      # đang chờ Gemini: xóa lúc này thì câu trả lời cũ sẽ lọt vào hội thoại mới
            return
        self.view.clear()
        self.history = []
        self._greeted = False
        self.load_data()

    def handle_question(self, question):
        if self.waiting:
            return
        self.view.append("user", question)
        if not self.use_gemini:
            self.view.append("bot", self.answer_offline(question))
            return
        # Hỏi Gemini trong luồng phụ, giao diện vẫn bấm được trong lúc chờ
        self.waiting = True
        self.view.set_busy(True)
        threading.Thread(target=self._worker, args=(question,), daemon=True).start()
        self.view.after(200, self._check_answer)

    def answer_offline(self, question):
        try:
            return self.engine.answer(question)
        except Exception as e:
            return f"Không đọc được dữ liệu lúc này: {e}"

    def _worker(self, question):
        """Chạy trong luồng phụ: gọi Gemini, lỗi thì dùng câu trả lời offline."""
        reply = DEFAULT_ERROR_REPLY
        try:
            reply = ask_gemini(question, self.history, self.role)
            self.history += [{"role": "user", "parts": [{"text": question}]},
                             {"role": "model", "parts": [{"text": reply}]}]
        except Exception as e:
            reason = f"{type(e).__name__}: {e}"[:150]
            reply = self.answer_offline(question) + f"\n\n(Không gọi được Gemini - {reason}. Đã trả lời offline.)"
        finally:
            # Luôn trả một câu về luồng giao diện, kể cả khi bộ trả lời offline cũng lỗi,
            # nếu không nút Gửi sẽ bị khóa vĩnh viễn.
            self.answers.put(reply)

    def _check_answer(self):
        """Chạy trong luồng giao diện: có câu trả lời thì hiện ra, chưa có thì 200ms sau kiểm tra lại."""
        try:
            reply = self.answers.get_nowait()
        except queue.Empty:
            self.view.after(200, self._check_answer)
            return
        self.waiting = False
        self.view.set_busy(False)
        self.view.append("bot", reply)
