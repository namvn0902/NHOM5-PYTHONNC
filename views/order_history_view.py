"""
Màn hình Hóa đơn & Bảo hành (order_history_view.py).
- Tab "Danh sách hóa đơn": lọc theo từ khóa, trạng thái, khoảng ngày; xem chi tiết; in; hủy đơn; hoàn trả.
- Tab "Tra cứu bảo hành": tra theo SĐT khách hoặc mã hóa đơn, kết quả hiện thành bảng.
- show_receipt_dialog(): cửa sổ xem trước hóa đơn, xuất TXT và HTML (in / lưu PDF từ trình duyệt).
"""
import html
import tkinter as tk
import webbrowser
from tkinter import ttk, messagebox

from config import APP_ADDRESS, APP_HOTLINE, INVOICE_DIR, STORE_NAME
from models.order_model import STATUS_CANCELLED, STATUS_LABELS
from utils.validator import format_currency, format_datetime
from views.style_config import (
    COLOR_BG, COLOR_CARD, COLOR_DANGER, COLOR_PRIMARY, COLOR_TEXT_DARK, COLOR_TEXT_MUTED,
    FONT_BOLD, FONT_SMALL_BOLD, FONT_SUBTITLE, GAP,
)
from views.widgets import DataTable, DateRangeBar, PageHeader, SegmentedChoice, dialog_shell

STATUS_FILTERS = ["Tất cả", "Hoàn tất", "Đã hủy"]


class OrderHistoryView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._build_ui()

    def _build_ui(self):
        header = PageHeader(self, "Hóa đơn & bảo hành")
        header.pack(fill=tk.X, pady=(0, 10))
        self.btn_export = ttk.Button(header.actions, text="⭳ Xuất danh sách", style="TButton")
        self.btn_export.pack(side=tk.RIGHT)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        tab_orders = tk.Frame(self.notebook, bg=COLOR_CARD, padx=12, pady=12)
        tab_warranty = tk.Frame(self.notebook, bg=COLOR_CARD, padx=12, pady=12)
        self.notebook.add(tab_orders, text="Danh sách hóa đơn")
        self.notebook.add(tab_warranty, text="Tra cứu bảo hành")
        self._build_orders_tab(tab_orders)
        self._build_warranty_tab(tab_warranty)

    def _build_orders_tab(self, tab):
        filters = tk.Frame(tab, bg=COLOR_CARD)
        filters.pack(fill=tk.X)
        tk.Label(filters, text="Mã đơn / SĐT / tên", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(side=tk.LEFT)
        self.entry_keyword = ttk.Entry(filters, width=22)
        self.entry_keyword.pack(side=tk.LEFT, padx=(6, 12))
        self.status_choice = SegmentedChoice(filters, STATUS_FILTERS)
        self.status_choice.pack(side=tk.LEFT, padx=(0, 12))
        self.btn_search = ttk.Button(filters, text="Lọc", style="SmallPrimary.TButton")
        self.btn_search.pack(side=tk.RIGHT)
        self.btn_refresh = ttk.Button(filters, text="⟳", style="Small.TButton", width=3)
        self.btn_refresh.pack(side=tk.RIGHT, padx=(0, 6))
        self.date_bar = DateRangeBar(tab)
        self.date_bar.pack(fill=tk.X, pady=(8, 10))

        body = tk.PanedWindow(tab, orient=tk.VERTICAL, bg=COLOR_CARD, sashwidth=6, bd=0)
        body.pack(fill=tk.BOTH, expand=True)

        top = tk.Frame(body, bg=COLOR_CARD)
        self.orders_table = DataTable(top, columns=[
            ("code", "Mã hóa đơn", 170, "w"),
            ("date", "Thời gian", 125, "center"),
            ("customer", "Khách hàng", 150, "w"),
            ("phone", "SĐT", 100, "center"),
            ("staff", "Thu ngân", 130, "w"),
            ("final", "Thanh toán", 110, "e"),
            ("refunded", "Đã hoàn", 95, "e"),
            ("payment", "Hình thức", 115, "center"),
            ("status", "Trạng thái", 85, "center"),
        ], height=9, stretch="customer", empty_text="Không có hóa đơn")
        self.orders_table.pack(fill=tk.BOTH, expand=True)
        self.tree_orders = self.orders_table.tree
        self.lbl_summary = tk.Label(top, text="", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD)
        self.lbl_summary.pack(side=tk.BOTTOM, anchor="e", pady=(4, 0), before=self.orders_table)
        body.add(top, minsize=180, stretch="always")

        bottom = tk.Frame(body, bg=COLOR_CARD)
        head = tk.Frame(bottom, bg=COLOR_CARD)
        head.pack(fill=tk.X, pady=(6, 4))
        self.lbl_detail_title = tk.Label(head, text="Chọn một hóa đơn để xem chi tiết", font=FONT_SUBTITLE,
                                         fg=COLOR_TEXT_DARK, bg=COLOR_CARD)
        self.lbl_detail_title.pack(side=tk.LEFT)
        self.btn_cancel_order = ttk.Button(head, text="✖ Hủy đơn", style="Danger.TButton")
        self.btn_cancel_order.pack(side=tk.RIGHT)
        self.btn_return_item = ttk.Button(head, text="↩ Hoàn trả dòng đã chọn", style="TButton")
        self.btn_return_item.pack(side=tk.RIGHT, padx=(0, 6))
        self.btn_view_receipt = ttk.Button(head, text="🖨 Xem & in", style="Primary.TButton")
        self.btn_view_receipt.pack(side=tk.RIGHT, padx=(0, 6))

        self.details_table = DataTable(bottom, columns=[
            ("sku", "SKU", 80, "center"),
            ("name", "Sản phẩm", 230, "w"),
            ("qty", "SL mua", 65, "center"),
            ("returned", "Đã trả", 65, "center"),
            ("unit_price", "Đơn giá", 110, "e"),
            ("line_total", "Thành tiền", 120, "e"),
            ("warranty", "Bảo hành", 150, "center"),
        ], height=5, stretch="name", empty_text="—")
        self.details_table.pack(fill=tk.BOTH, expand=True)
        self.tree_details = self.details_table.tree
        body.add(bottom, minsize=150)

    def _build_warranty_tab(self, tab):
        row = tk.Frame(tab, bg=COLOR_CARD)
        row.pack(fill=tk.X)
        tk.Label(row, text="SĐT khách hoặc mã hóa đơn", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED,
                 bg=COLOR_CARD).pack(side=tk.LEFT)
        self.entry_warranty = ttk.Entry(row, width=28)
        self.entry_warranty.pack(side=tk.LEFT, padx=8, ipady=2)
        self.btn_check_warranty = ttk.Button(row, text="Tra cứu", style="Primary.TButton")
        self.btn_check_warranty.pack(side=tk.LEFT)
        self.lbl_warranty_result = tk.Label(tab, text="", font=FONT_BOLD, fg=COLOR_PRIMARY, bg=COLOR_CARD)
        self.lbl_warranty_result.pack(anchor="w", pady=(0, 6))
        self.warranty_table = DataTable(tab, columns=[
            ("product", "Thiết bị", 260, "w"),
            ("order", "Hóa đơn", 170, "w"),
            ("date", "Ngày mua", 120, "center"),
            ("customer", "Khách hàng", 170, "w"),
            ("months", "BH", 60, "center"),
            ("expire", "Hết hạn", 100, "center"),
            ("status", "Trạng thái", 150, "center"),
        ], height=12, stretch="product", empty_text="Chưa có kết quả")
        self.warranty_table.pack(fill=tk.BOTH, expand=True)

    # --- Các hàm thao tác dữ liệu dành cho Controller ---
    def populate_orders(self, orders: list[dict]):
        rows = []
        for o in orders:
            cancelled = o.get("status") == STATUS_CANCELLED
            refunded = o.get("refunded_amount") or 0
            rows.append((o["order_id"], (
                o["order_code"], format_datetime(o.get("order_date")),
                o.get("customer_name") or "Khách lẻ", o.get("customer_phone") or "—", o.get("staff_name") or "",
                format_currency(o["final_amount"]), format_currency(refunded) if refunded else "—",
                o.get("payment_method", "Tiền mặt"), STATUS_LABELS.get(o.get("status"), o.get("status")),
            ), ("muted",) if cancelled else ()))
        self.orders_table.set_rows(rows)

    def set_summary(self, text: str):
        self.lbl_summary.config(text=text)

    def populate_details(self, details: list[dict], order: dict | None = None):
        rows = []
        for d in details:
            tags = ("muted",) if d.get("returned_qty") and d["returned_qty"] >= d["quantity"] else ()
            rows.append((d["detail_id"], (
                d["sku"], d["product_name"], d["quantity"], d.get("returned_qty") or "—",
                format_currency(d["unit_price"]), format_currency(d["line_total"]),
                f"{d.get('warranty_months', 12)} th · {d.get('warranty_status', '')}",
            ), tags))
        self.details_table.set_rows(rows)
        if order:
            status = STATUS_LABELS.get(order.get("status"), "")
            self.lbl_detail_title.config(
                text=f"{order['order_code']}  ·  {order.get('customer_name') or 'Khách lẻ'}  ·  {status}",
                fg=COLOR_DANGER if order.get("status") == STATUS_CANCELLED else COLOR_TEXT_DARK)
        else:
            self.lbl_detail_title.config(text="Chọn một hóa đơn để xem chi tiết", fg=COLOR_TEXT_DARK)

    def populate_warranty(self, results: list[dict], identifier: str):
        rows = []
        for i, r in enumerate(results):
            rows.append((i, (
                f"{r['product_name']} ({r['sku']})", r["order_code"],
                format_datetime(r["order_date"], with_time=False),
                f"{r.get('customer_name') or 'Khách lẻ'} · {r.get('customer_phone') or '—'}",
                f"{r.get('warranty_months') or 0} th",
                format_datetime(r.get("warranty_expire_date"), with_time=False), r["status_str"],
            ), ("good",) if r.get("is_valid") else ("bad",)))
        self.warranty_table.set_rows(rows)
        self.lbl_warranty_result.config(
            text=f"Tìm thấy {len(results)} thiết bị cho '{identifier}'" if results else f"Không tìm thấy thiết bị nào cho '{identifier}'",
            fg=COLOR_PRIMARY if results else COLOR_DANGER)

    def get_selected_order_id(self) -> int | None:
        return self.orders_table.selected_id()

    def get_selected_detail_id(self) -> int | None:
        return self.details_table.selected_id()

    def get_search_keyword(self) -> str:
        return self.entry_keyword.get().strip()

    def get_status_filter(self) -> str:
        return self.status_choice.get()

    def get_warranty_search(self) -> str:
        return self.entry_warranty.get().strip()

    def show_receipt_dialog(self, order_info: dict, details: list[dict]):
        show_receipt_dialog(self, order_info, details)


# ====================================================================== hóa đơn
def _receipt_lines(order_info: dict, details: list[dict]) -> list[str]:
    status = STATUS_LABELS.get(order_info.get("status"), "")
    lines = [
        "=" * 50,
        f"{STORE_NAME.upper():^50}",
        f"{APP_ADDRESS:^50}",
        f"{'Hotline CSKH: ' + APP_HOTLINE:^50}",
        "=" * 50,
        f"Mã hóa đơn: {order_info['order_code']}",
        f"Thời gian : {format_datetime(order_info.get('order_date'))}",
        f"Thu ngân  : {order_info.get('staff_name')}",
        f"Khách hàng: {order_info.get('customer_name') or 'Khách lẻ'}",
        f"Điện thoại: {order_info.get('customer_phone') or '-'}",
        f"Hình thức : {order_info.get('payment_method', 'Tiền mặt')}",
    ]
    if order_info.get("status") == STATUS_CANCELLED:
        lines.append(f"TRẠNG THÁI: *** {status.upper()} ***")
    lines += ["-" * 50, f"{'TÊN THIẾT BỊ':<22} {'SL':>3} {'ĐƠN GIÁ':>10} {'THÀNH TIỀN':>11}", "-" * 50]
    for d in details:
        price_str = format_currency(d["unit_price"]).replace(" đ", "")
        total_str = format_currency(d["line_total"]).replace(" đ", "")
        lines.append(f"{d['product_name'][:20]:<22} {d['quantity']:>3} {price_str:>10} {total_str:>11}")
        if d.get("returned_qty"):
            lines.append(f"  * Đã hoàn trả: {d['returned_qty']} chiếc")
    lines += [
        "-" * 50,
        f"Tổng tiền hàng : {format_currency(order_info['total_amount']):>32}",
        f"Chiết khấu / KM: {format_currency(order_info.get('discount_amount', 0)):>32}",
    ]
    if order_info.get("refunded_amount"):
        lines.append(f"Đã hoàn trả    : {format_currency(order_info['refunded_amount']):>32}")
    lines += [
        "=" * 50,
        f"THANH TOÁN     : {format_currency(order_info['final_amount']):>32}",
    ]
    if order_info.get("cash_given") is not None:
        change = order_info["cash_given"] - order_info["final_amount"]
        lines.append(f"Khách đưa      : {format_currency(order_info['cash_given']):>32}")
        lines.append(f"Tiền thừa      : {format_currency(change):>32}")
    lines += [
        "=" * 50,
        "",
        "   Quý khách vui lòng giữ hóa đơn để bảo hành.",
        "   Tra cứu bảo hành bằng SĐT hoặc mã hóa đơn.",
        "        CẢM ƠN QUÝ KHÁCH VÀ HẸN GẶP LẠI!",
    ]
    return lines


def build_receipt_html(order_info: dict, details: list[dict]) -> str:
    """Hóa đơn dạng HTML để in hoặc 'Lưu thành PDF' từ trình duyệt."""
    esc = html.escape
    rows_html = ""
    for d in details:
        extra = ""
        if d.get("returned_qty"):
            extra += f"<div class='sub ret'>Đã hoàn trả {d['returned_qty']} chiếc</div>"
        rows_html += (f"<tr><td>{esc(d['product_name'])}{extra}</td><td class='c'>{d['quantity']}</td>"
                      f"<td class='r'>{format_currency(d['unit_price'])}</td>"
                      f"<td class='r b'>{format_currency(d['line_total'])}</td></tr>")
    refund_row = ""
    if order_info.get("refunded_amount"):
        refund_row = f"<tr><td>Đã hoàn trả</td><td class='r'>-{format_currency(order_info['refunded_amount'])}</td></tr>"
    cancelled = ""
    if order_info.get("status") == STATUS_CANCELLED:
        cancelled = "<div class='stamp'>ĐÃ HỦY</div>"
    return f"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<title>Hóa đơn {esc(order_info['order_code'])} - {esc(STORE_NAME)}</title>
<style>
body {{ font-family: 'Segoe UI', Arial, sans-serif; background:#F5F1E8; margin:0; padding:24px; color:#1F2A27; }}
.box {{ max-width:620px; margin:auto; background:#fff; border:1px solid #E2D9C8; position:relative; }}
.head {{ background:#0E3B36; color:#fff; padding:22px 28px; }}
.brand {{ font-size:22px; font-weight:700; }}
.head small {{ color:#A8C9C2; display:block; margin-top:6px; }}
.content {{ padding:22px 28px; }}
.meta {{ width:100%; font-size:14px; margin-bottom:16px; }} .meta td {{ padding:3px 0; }}
.items {{ width:100%; border-collapse:collapse; font-size:14px; }}
.items th {{ background:#EFE8DA; text-align:left; padding:9px; font-size:12px; text-transform:uppercase; }}
.items td {{ padding:9px; border-bottom:1px solid #EFE8DA; vertical-align:top; }}
.c {{ text-align:center; }} .r {{ text-align:right; }} .b {{ font-weight:700; }}
.sub {{ color:#6F7B77; font-size:12px; }} .ret {{ color:#C0392B; }}
.totals {{ width:100%; margin-top:14px; font-size:15px; }} .totals td {{ padding:4px 0; }}
.final td {{ font-size:20px; font-weight:700; color:#0F766E; border-top:2px solid #0F766E; padding-top:10px; }}
.foot {{ text-align:center; color:#6F7B77; font-size:13px; border-top:1px dashed #E2D9C8; margin-top:22px; padding-top:14px; }}
.stamp {{ position:absolute; top:120px; right:40px; border:3px solid #C0392B; color:#C0392B; font-weight:800; font-size:26px; padding:6px 16px; transform:rotate(-12deg); }}
button {{ background:#0F766E; color:#fff; border:none; padding:10px 22px; font-size:14px; font-weight:700; cursor:pointer; }}
@media print {{ body {{ background:#fff; padding:0; }} .box {{ border:none; }} .noprint {{ display:none; }} }}
</style></head><body>
<div class="box">{cancelled}
<div class="head"><div class="brand">{esc(STORE_NAME.upper())}</div>
<small>{esc(APP_ADDRESS)} · CSKH {esc(APP_HOTLINE)}</small></div>
<div class="content">
<table class="meta">
<tr><td><b>Hóa đơn:</b> {esc(order_info['order_code'])}</td><td class="r"><b>Ngày:</b> {format_datetime(order_info.get('order_date'))}</td></tr>
<tr><td><b>Khách hàng:</b> {esc(order_info.get('customer_name') or 'Khách lẻ')}</td><td class="r"><b>Thu ngân:</b> {esc(order_info.get('staff_name') or '')}</td></tr>
<tr><td><b>Điện thoại:</b> {esc(order_info.get('customer_phone') or '-')}</td><td class="r"><b>Hình thức:</b> {esc(order_info.get('payment_method', 'Tiền mặt'))}</td></tr>
</table>
<table class="items"><thead><tr><th>Thiết bị</th><th class="c">SL</th><th class="r">Đơn giá</th><th class="r">Thành tiền</th></tr></thead>
<tbody>{rows_html}</tbody></table>
<table class="totals">
<tr><td>Tổng tiền hàng</td><td class="r">{format_currency(order_info['total_amount'])}</td></tr>
<tr><td>Giảm giá</td><td class="r">-{format_currency(order_info.get('discount_amount', 0))}</td></tr>
{refund_row}
<tr class="final"><td>KHÁCH THANH TOÁN</td><td class="r">{format_currency(order_info['final_amount'])}</td></tr>
</table>
<div class="foot">Quý khách vui lòng giữ hóa đơn để đối chiếu khi bảo hành thiết bị.<br><b>CẢM ƠN QUÝ KHÁCH VÀ HẸN GẶP LẠI!</b></div>
<p class="noprint" style="text-align:center"><button onclick="window.print()">In hóa đơn / Lưu PDF</button></p>
</div></div></body></html>"""


def show_receipt_dialog(parent, order_info: dict, details: list[dict]):
    """Cửa sổ xem trước hóa đơn bán lẻ, kèm nút xuất HTML (in/PDF) và TXT."""
    dlg, body = dialog_shell(parent, f"Hóa đơn {order_info['order_code']}", 560, 660)

    paper = tk.Frame(body, bg=COLOR_CARD, highlightthickness=1, highlightbackground="#E2D9C8")
    paper.pack(fill=tk.BOTH, expand=True)
    txt_receipt = tk.Text(paper, font=("Consolas", 10), wrap="none", padx=18, pady=14, relief="flat",
                          bg=COLOR_CARD, fg=COLOR_TEXT_DARK)
    txt_receipt.pack(fill=tk.BOTH, expand=True)
    txt_receipt.insert("1.0", "\n".join(_receipt_lines(order_info, details)))
    txt_receipt.config(state="disabled")

    btn_bar = tk.Frame(body, bg=COLOR_BG)
    btn_bar.pack(fill=tk.X, pady=(GAP, 0))

    # Mọi hóa đơn đều lưu chung vào thư mục exports/hoa_don, tên file là mã hóa đơn
    def invoice_path(extension):
        INVOICE_DIR.mkdir(parents=True, exist_ok=True)
        return INVOICE_DIR / f"HoaDon_{order_info['order_code']}{extension}"

    def save_invoice(extension, content):
        """Ghi tệp hóa đơn; lỗi ghi tệp (hết quyền, tệp đang bị khóa...) thì báo và trả về None."""
        try:
            fpath = invoice_path(extension)
            fpath.write_text(content, encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Không lưu được hóa đơn", str(e), parent=dlg)
            return None
        return fpath

    def export_html():
        fpath = save_invoice(".html", build_receipt_html(order_info, details))
        if fpath:
            webbrowser.open(fpath.as_uri())   # mở trình duyệt để in / lưu PDF

    def export_txt():
        fpath = save_invoice(".txt", txt_receipt.get("1.0", tk.END))
        if fpath:
            messagebox.showinfo("Đã lưu", f"Đã lưu hóa đơn tại:\n{fpath}", parent=dlg)

    ttk.Button(btn_bar, text="🖨 In / Lưu PDF (HTML)", style="Primary.TButton", command=export_html).pack(side=tk.LEFT)
    ttk.Button(btn_bar, text="Lưu TXT", command=export_txt).pack(side=tk.LEFT, padx=GAP)
    ttk.Button(btn_bar, text="Đóng", command=dlg.destroy).pack(side=tk.RIGHT)
    return dlg
