"""
Màn hình Bán hàng tại quầy - POS (pos_sales_view.py).
- Bên trái: ô tìm kiếm (gõ là lọc, Enter đúng mã SKU là thêm thẳng vào giỏ), chip danh mục
  và LƯỚI THẺ sản phẩm có ảnh, giá, tồn kho (★ = sản phẩm yêu thích).
- Bên phải: khách hàng, giỏ hàng, giảm giá (%), hình thức thanh toán, tiền khách đưa và nút thanh toán.
"""
import tkinter as tk
from tkinter import ttk

from PIL import ImageTk

from utils.image_helper import get_product_thumbnail
from utils.validator import format_currency
from views.style_config import (
    COLOR_ACCENT, COLOR_BG, COLOR_BORDER, COLOR_CARD, COLOR_DANGER, COLOR_PRIMARY, COLOR_PRIMARY_LIGHT,
    COLOR_SUCCESS, COLOR_TEXT_DARK, COLOR_TEXT_MUTED, FONT_BODY, FONT_BOLD, FONT_MONEY_BIG, FONT_SMALL,
    FONT_SMALL_BOLD, FONT_SUBTITLE, GAP,
)
from views.widgets import Card, DataTable, ScrollableFrame, SegmentedChoice, dialog_shell, stock_badge_colors

CARD_MIN_WIDTH = 236
PAYMENT_METHODS = ["Tiền mặt", "Chuyển khoản QR", "Quẹt thẻ POS"]


class PosSalesView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._cards: dict[int, tk.Frame] = {}
        self._card_order: list[int] = []
        self._selected_product_id: int | None = None
        self._on_select = None
        self._on_add = None
        self._category_chips: dict[str, tk.Label] = {}
        self.var_category = tk.StringVar(value="Tất cả")
        self._on_category_change = None
        self._columns = 0
        self.on_payment_change = None   # controller gán hàm tính lại tiền
        self._build_ui()

    # ================================================================== bố cục
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=0, minsize=440)
        self.rowconfigure(0, weight=1)

        left = tk.Frame(self, bg=COLOR_BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, GAP * 2))
        right = Card(self, title="Đơn hàng hiện tại", padx=14, pady=10)
        right.grid(row=0, column=1, sticky="nsew")
        right.configure(width=440)

        self._build_catalog(left)
        self._build_order_panel(right)

    def _build_catalog(self, left):
        bar = tk.Frame(left, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER, padx=12, pady=10)
        bar.pack(fill=tk.X)

        row1 = tk.Frame(bar, bg=COLOR_CARD)
        row1.pack(fill=tk.X)
        tk.Label(row1, text="🔍", font=FONT_BODY, bg=COLOR_CARD, fg=COLOR_TEXT_MUTED).pack(side=tk.LEFT)
        self.entry_search = ttk.Entry(row1, font=FONT_BODY)
        self.entry_search.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 10), ipady=3)
        self.var_in_stock = tk.BooleanVar(value=False)
        self.chk_in_stock = ttk.Checkbutton(row1, text="Chỉ hàng còn", variable=self.var_in_stock)
        self.chk_in_stock.pack(side=tk.LEFT, padx=(0, 8))
        self.btn_refresh_prods = ttk.Button(row1, text="⟳ Làm mới", style="Small.TButton")
        self.btn_refresh_prods.pack(side=tk.LEFT)

        self.chip_row = tk.Frame(bar, bg=COLOR_CARD)
        self.chip_row.pack(fill=tk.X)

        info = tk.Frame(left, bg=COLOR_BG)
        info.pack(fill=tk.X, pady=(8, 4))
        self.lbl_result_count = tk.Label(info, text="", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_BG)
        self.lbl_result_count.pack(side=tk.LEFT)

        self.grid_area = ScrollableFrame(left, bg=COLOR_BG)
        self.grid_area.pack(fill=tk.BOTH, expand=True)
        self.grid_area.canvas.bind("<Configure>", self._on_grid_resize, add="+")
        self.lbl_empty = tk.Label(self.grid_area.inner, text="Không tìm thấy sản phẩm phù hợp.\nThử xóa từ khóa hoặc chọn 'Tất cả'.",
                                  font=FONT_BODY, fg=COLOR_TEXT_MUTED, bg=COLOR_BG, justify="center")

    def _build_order_panel(self, card: Card):
        body = card.body
        # ---- Khách hàng
        cust = tk.Frame(body, bg=COLOR_PRIMARY_LIGHT, padx=10, pady=8)
        cust.pack(fill=tk.X)
        row = tk.Frame(cust, bg=COLOR_PRIMARY_LIGHT)
        row.pack(fill=tk.X)
        tk.Label(row, text="SĐT khách", font=FONT_SMALL_BOLD, fg=COLOR_PRIMARY, bg=COLOR_PRIMARY_LIGHT).pack(side=tk.LEFT)
        self.entry_cust_phone = ttk.Entry(row, font=FONT_BODY, width=14)
        self.entry_cust_phone.pack(side=tk.LEFT, padx=8)
        self.btn_find_cust = ttk.Button(row, text="Tra / Thêm", style="SmallPrimary.TButton")
        self.btn_find_cust.pack(side=tk.LEFT)
        self.lbl_cust_name = tk.Label(cust, text="Khách lẻ", font=FONT_BOLD, fg=COLOR_TEXT_DARK, bg=COLOR_PRIMARY_LIGHT)
        self.lbl_cust_name.pack(anchor="w", pady=(6, 0))
        self.lbl_cust_points = tk.Label(cust, text="", font=FONT_SMALL,
                                        fg=COLOR_TEXT_MUTED, bg=COLOR_PRIMARY_LIGHT, justify="left", wraplength=380)
        self.lbl_cust_points.pack(anchor="w")

        # ---- Giỏ hàng
        self.cart_table = DataTable(body, columns=[
            ("name", "Sản phẩm", 170, "w"),
            ("qty", "SL", 40, "center"),
            ("price", "Đơn giá", 100, "e"),
            ("total", "Thành tiền", 110, "e"),
        ], height=7, stretch="name", empty_text="Giỏ hàng đang trống")
        self.tree_cart = self.cart_table.tree

        btns = tk.Frame(body, bg=COLOR_CARD)
        self.btn_qty_plus = ttk.Button(btns, text="＋", style="Small.TButton", width=3)
        self.btn_qty_plus.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_qty_minus = ttk.Button(btns, text="－", style="Small.TButton", width=3)
        self.btn_qty_minus.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_set_qty = ttk.Button(btns, text="Số lượng…", style="Small.TButton")
        self.btn_set_qty.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_remove_cart_item = ttk.Button(btns, text="Bỏ dòng", style="Small.TButton")
        self.btn_remove_cart_item.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_clear_cart = ttk.Button(btns, text="Xóa giỏ", style="Small.TButton")
        self.btn_clear_cart.pack(side=tk.RIGHT)

        # ---- Thanh toán
        pay = tk.Frame(body, bg=COLOR_CARD)
        pay.columnconfigure(1, weight=1)

        tk.Label(pay, text="Tạm tính", font=FONT_BODY, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).grid(row=0, column=0, sticky="w")
        self.lbl_subtotal = tk.Label(pay, text="0 đ", font=FONT_BOLD, fg=COLOR_TEXT_DARK, bg=COLOR_CARD)
        self.lbl_subtotal.grid(row=0, column=1, sticky="e")

        tk.Label(pay, text="Giảm giá (%)", font=FONT_BODY, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).grid(row=1, column=0, sticky="w", pady=3)
        discount_row = tk.Frame(pay, bg=COLOR_CARD)
        discount_row.grid(row=1, column=1, sticky="e", pady=3)
        self.lbl_discount_money = tk.Label(discount_row, text="", font=FONT_SMALL_BOLD, fg=COLOR_DANGER, bg=COLOR_CARD)
        self.lbl_discount_money.pack(side=tk.LEFT, padx=(0, 8))
        self.entry_discount = ttk.Entry(discount_row, width=6, justify="right")
        self.entry_discount.insert(0, "0")
        self.entry_discount.pack(side=tk.LEFT)

        tk.Label(pay, text="Hình thức", font=FONT_BODY, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).grid(row=2, column=0, sticky="w", pady=3)
        self.payment_choice = SegmentedChoice(pay, PAYMENT_METHODS, command=self._on_payment_change)
        self.payment_choice.grid(row=2, column=1, sticky="e", pady=3)

        # Ô "Khách đưa" chỉ dùng khi trả tiền mặt (để tính tiền thừa trả lại khách)
        self.lbl_cash = tk.Label(pay, text="Khách đưa (đ)", font=FONT_BODY, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD)
        self.lbl_cash.grid(row=3, column=0, sticky="w", pady=3)
        self.cash_row = tk.Frame(pay, bg=COLOR_CARD)
        self.cash_row.grid(row=3, column=1, sticky="e", pady=3)
        self.lbl_change = tk.Label(self.cash_row, text="", font=FONT_SMALL_BOLD, fg=COLOR_SUCCESS, bg=COLOR_CARD)
        self.lbl_change.pack(side=tk.LEFT, padx=(0, 8))
        self.entry_cash = ttk.Entry(self.cash_row, width=14, justify="right")
        self.entry_cash.pack(side=tk.LEFT)

        total_box = tk.Frame(body, bg=COLOR_TEXT_DARK, padx=14, pady=10)
        tk.Label(total_box, text="KHÁCH CẦN TRẢ", font=FONT_SMALL_BOLD, fg="#C9D6D2", bg=COLOR_TEXT_DARK).pack(side=tk.LEFT)
        self.lbl_final_total = tk.Label(total_box, text="0 đ", font=FONT_MONEY_BIG, fg=COLOR_ACCENT, bg=COLOR_TEXT_DARK)
        self.lbl_final_total.pack(side=tk.RIGHT)

        self.btn_checkout = ttk.Button(body, text="THANH TOÁN  ·  F9", style="Big.TButton")
        # Khu thanh toán neo đáy để nút luôn hiển thị; giỏ hàng co giãn phần còn lại
        self.btn_checkout.pack(side=tk.BOTTOM, fill=tk.X)
        total_box.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 8))
        pay.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))
        btns.pack(side=tk.BOTTOM, fill=tk.X)
        self.cart_table.pack(fill=tk.BOTH, expand=True, pady=(10, 6))

    # ================================================================== danh mục & lưới sản phẩm
    def bind_product_actions(self, on_select, on_add):
        self._on_select = on_select
        self._on_add = on_add

    def bind_category_change(self, callback):
        self._on_category_change = callback

    def populate_categories(self, categories: list[str]):
        for w in self.chip_row.winfo_children():
            w.destroy()
        self._category_chips.clear()
        for name in ["Tất cả"] + categories:
            chip = tk.Label(self.chip_row, text=name, font=FONT_SMALL_BOLD, padx=10, pady=4, cursor="hand2",
                            highlightthickness=1)
            chip.pack(side=tk.LEFT, padx=(0, 6))
            chip.bind("<Button-1>", lambda e, n=name: self._choose_category(n))
            self._category_chips[name] = chip
        if self.var_category.get() not in self._category_chips:
            self.var_category.set("Tất cả")
        self._paint_chips()

    def _choose_category(self, name: str):
        self.var_category.set(name)
        self._paint_chips()
        if self._on_category_change:
            self._on_category_change()

    def _paint_chips(self):
        for name, chip in self._category_chips.items():
            active = name == self.var_category.get()
            chip.config(bg=COLOR_PRIMARY if active else COLOR_CARD, fg="#FFFFFF" if active else COLOR_TEXT_DARK,
                        highlightbackground=COLOR_PRIMARY if active else COLOR_BORDER)

    def populate_products(self, products: list[dict]):
        """Dựng lại lưới thẻ sản phẩm."""
        for card in self._cards.values():
            card.destroy()
        self._cards.clear()
        self._card_order = []
        for p in products:
            self._cards[p["product_id"]] = self._make_card(p)
            self._card_order.append(p["product_id"])
        if self._selected_product_id not in self._cards:
            self._selected_product_id = None
        self.lbl_result_count.config(text=f"{len(products)} sản phẩm")
        self._layout_cards(force=True)
        self.grid_area.scroll_top()

    def _make_card(self, p: dict) -> tk.Frame:
        inner = self.grid_area.inner
        card = tk.Frame(inner, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER,
                        padx=10, pady=10, cursor="hand2")
        photo = get_product_thumbnail(p.get("image_path") or "no_image.png", size=(66, 66), master=self)
        img = tk.Label(card, image=photo, bg=COLOR_CARD)
        img.image = photo
        img.grid(row=0, column=0, rowspan=4, sticky="n", padx=(0, 10))

        name = ("★ " if p.get("is_favorite") else "") + p["product_name"]
        lbl_name = tk.Label(card, text=name, font=FONT_BOLD, fg=COLOR_TEXT_DARK, bg=COLOR_CARD,
                            wraplength=140, justify="left", anchor="w")
        lbl_name.grid(row=0, column=1, columnspan=2, sticky="w")
        meta = f"{p['sku']} · {p.get('brand') or p.get('category_name', '')}"
        lbl_meta = tk.Label(card, text=meta, font=FONT_SMALL, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD)
        lbl_meta.grid(row=1, column=1, columnspan=2, sticky="w")
        lbl_price = tk.Label(card, text=format_currency(p["selling_price"]), font=FONT_SUBTITLE,
                             fg=COLOR_PRIMARY, bg=COLOR_CARD)
        lbl_price.grid(row=2, column=1, columnspan=2, sticky="w", pady=(4, 2))

        text, fg, bg = stock_badge_colors(p["stock_quantity"], p.get("min_stock") or 0)
        tk.Label(card, text=text, font=FONT_SMALL_BOLD, fg=fg, bg=bg, padx=6, pady=1).grid(row=3, column=1, sticky="w")
        btn_add = tk.Label(card, text="＋", font=("Segoe UI", 12, "bold"), fg="#FFFFFF",
                           bg=COLOR_PRIMARY if p["stock_quantity"] > 0 else "#C9C2B5", width=2, cursor="hand2")
        btn_add.grid(row=3, column=2, sticky="e")
        card.columnconfigure(1, weight=1)

        pid = p["product_id"]
        for w in (card, img, lbl_name, lbl_meta, lbl_price):
            w.bind("<Button-1>", lambda e, i=pid: self._select_card(i))
            w.bind("<Double-Button-1>", lambda e, i=pid: self._add_card(i))
        btn_add.bind("<Button-1>", lambda e, i=pid: self._add_card(i))
        return card

    def _select_card(self, product_id: int):
        if self._selected_product_id in self._cards:
            self._cards[self._selected_product_id].config(highlightbackground=COLOR_BORDER, highlightthickness=1)
        self._selected_product_id = product_id
        if product_id in self._cards:
            self._cards[product_id].config(highlightbackground=COLOR_PRIMARY, highlightthickness=2)
        if self._on_select:
            self._on_select(product_id)

    def _add_card(self, product_id: int):
        self._select_card(product_id)
        if self._on_add:
            self._on_add(product_id)

    def _on_grid_resize(self, event):
        self._layout_cards()

    def _layout_cards(self, force: bool = False):
        width = max(self.grid_area.canvas.winfo_width(), CARD_MIN_WIDTH)
        cols = max(1, width // CARD_MIN_WIDTH)
        if cols == self._columns and not force:
            return
        self._columns = cols
        inner = self.grid_area.inner
        for c in range(8):
            inner.columnconfigure(c, weight=1 if c < cols else 0, uniform="cards" if c < cols else "")
        if not self._card_order:
            self.lbl_empty.grid(row=0, column=0, columnspan=cols, pady=60)
            return
        self.lbl_empty.grid_forget()
        for index, pid in enumerate(self._card_order):
            self._cards[pid].grid(row=index // cols, column=index % cols, sticky="nsew", padx=(0, 8), pady=(0, 8))

    # ================================================================== giỏ hàng & thanh toán
    def populate_cart(self, cart_items: list[dict]):
        rows = []
        for item in cart_items:
            line_total = item["quantity"] * item["unit_price"]
            rows.append((item["product_id"], (
                item["product_name"], item["quantity"], format_currency(item["unit_price"]),
                format_currency(line_total),
            )))
        selected = self.cart_table.selected_iid()
        self.cart_table.set_rows(rows)
        if selected and self.tree_cart.exists(selected):
            self.tree_cart.selection_set(selected)

    def get_selected_cart_product_id(self) -> int | None:
        return self.cart_table.selected_id()

    def update_totals(self, subtotal: float, discount: float, final_total: float):
        self.lbl_subtotal.config(text=format_currency(subtotal))
        self.lbl_discount_money.config(text=f"-{format_currency(discount)}" if discount else "")
        self.lbl_final_total.config(text=format_currency(final_total))

    def set_discount_error(self, text: str):
        self.lbl_discount_money.config(text=text)

    def set_change_text(self, text: str, ok: bool = True):
        self.lbl_change.config(text=text, fg=COLOR_SUCCESS if ok else COLOR_DANGER)

    def set_customer_info(self, name: str, points: int, order_count: int = 0, total_spent=0, is_vip: bool = False):
        star = "★ VIP · " if is_vip else ""
        self.lbl_cust_name.config(text=f"{star}{name}", fg=COLOR_TEXT_DARK)
        if order_count:
            detail = f"Khách quen: đã mua {order_count} lần, tổng {format_currency(total_spent)} · {points} điểm"
        else:
            detail = f"Khách mới · {points} điểm tích lũy"
        self.lbl_cust_points.config(text=detail, fg=COLOR_PRIMARY)

    def reset_customer_info(self):
        self.entry_cust_phone.delete(0, tk.END)
        self.clear_customer_link()

    def clear_customer_link(self):
        self.lbl_cust_name.config(text="Khách lẻ", fg=COLOR_TEXT_DARK)
        self.lbl_cust_points.config(text="", fg=COLOR_TEXT_MUTED)

    def get_discount_input(self) -> str:
        return self.entry_discount.get().strip()

    def get_cash_input(self) -> str:
        return self.entry_cash.get().strip()

    def reset_discount(self):
        self.entry_discount.delete(0, tk.END)
        self.entry_discount.insert(0, "0")
        self.entry_cash.delete(0, tk.END)
        self.lbl_change.config(text="")

    def get_search_criteria(self) -> tuple[str, str]:
        return self.entry_search.get().strip(), self.var_category.get()

    def clear_search(self):
        self.entry_search.delete(0, tk.END)

    def get_customer_phone_input(self) -> str:
        return self.entry_cust_phone.get().strip()

    def get_payment_method(self) -> str:
        return self.payment_choice.get()

    def reset_payment_method(self):
        self.payment_choice.set(PAYMENT_METHODS[0], notify=True)

    def _on_payment_change(self, method: str):
        """Chỉ hiện ô 'Khách đưa' khi khách trả tiền mặt."""
        if method == "Tiền mặt":
            self.lbl_cash.grid()
            self.cash_row.grid()
        else:
            self.lbl_cash.grid_remove()
            self.cash_row.grid_remove()
            self.entry_cash.delete(0, tk.END)
            self.lbl_change.config(text="")
        if self.on_payment_change:
            self.on_payment_change()

    def focus_search(self):
        self.entry_search.focus_set()
        self.entry_search.select_range(0, tk.END)


def show_qr_dialog(parent, qr_image, amount_text, bank_name, account_no, account_name, note):
    """
    Hộp thoại hiện mã QR chuyển khoản cho khách quét.
    Trả về True nếu thu ngân bấm "Đã nhận tiền", False nếu bấm "Hủy".
    """
    dlg, body = dialog_shell(parent, "Quét mã để chuyển khoản", 400, 560)
    result = {"ok": False}

    photo = ImageTk.PhotoImage(qr_image)
    lbl_qr = tk.Label(body, image=photo, bg="#FFFFFF", bd=0)
    lbl_qr.image = photo          # giữ tham chiếu để ảnh không bị xóa
    lbl_qr.pack(pady=(0, 10))

    tk.Label(body, text=amount_text, font=FONT_MONEY_BIG, fg=COLOR_PRIMARY, bg=COLOR_BG).pack()
    info = f"{bank_name} · {account_no}\n"
    if account_name:
        info += account_name + "\n"
    info += f"Nội dung: {note}"
    tk.Label(body, text=info, font=FONT_BODY, fg=COLOR_TEXT_DARK, bg=COLOR_BG, justify="center").pack(pady=(6, 12))

    def confirm():
        result["ok"] = True
        dlg.destroy()

    btns = tk.Frame(body, bg=COLOR_BG)
    btns.pack(fill=tk.X)
    ttk.Button(btns, text="Hủy", command=dlg.destroy).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
    ttk.Button(btns, text="Đã nhận tiền", style="Primary.TButton", command=confirm).pack(
        side=tk.LEFT, expand=True, fill=tk.X)

    dlg.wait_window()   # chờ đến khi hộp thoại đóng
    return result["ok"]
