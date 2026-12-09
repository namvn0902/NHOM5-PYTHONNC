"""
Khung giao diện chính (main_view.py):
- Thanh tiêu đề tối: tên cửa hàng, cảnh báo tồn kho, thông tin người dùng, nút đăng xuất.
- Thanh điều hướng NGANG: các mục theo quyền, mục đang chọn có gạch chân màu hổ phách.
- Vùng nội dung ở giữa.
"""
import tkinter as tk

from config import STORE_NAME
from views.style_config import (
    COLOR_ACCENT, COLOR_BG, COLOR_NAV, COLOR_NAV_HOVER, COLOR_NAV_TEXT,
    COLOR_TOPBAR, FONT_BOLD, FONT_NAV, FONT_SMALL, FONT_SMALL_BOLD, PAD,
)

ROLE_LABELS = {"ADMIN": "Quản trị viên", "SALES": "Thu ngân", "WAREHOUSE": "Thủ kho"}


class MainView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self.nav_buttons: dict[str, tuple[tk.Frame, tk.Label, tk.Frame]] = {}
        self.active_tab = None
        self._build_layout()

    def _build_layout(self):
        # 1. THANH TIÊU ĐỀ
        top = tk.Frame(self, bg=COLOR_TOPBAR, height=54, padx=PAD)
        top.pack(side=tk.TOP, fill=tk.X)
        top.pack_propagate(False)

        tk.Label(top, text=STORE_NAME.upper(), font=("Bahnschrift", 15, "bold"), fg="#FFFFFF",
                 bg=COLOR_TOPBAR).pack(side=tk.LEFT)

        right = tk.Frame(top, bg=COLOR_TOPBAR)
        right.pack(side=tk.RIGHT)

        self.lbl_stock_alert = tk.Label(right, text="", font=FONT_SMALL_BOLD, fg=COLOR_TOPBAR, bg=COLOR_ACCENT,
                                        padx=10, pady=3, cursor="hand2")
        self.lbl_avatar = tk.Label(right, text="?", font=FONT_BOLD, fg=COLOR_TOPBAR, bg="#DCEBE7", width=3, pady=3)
        self.lbl_avatar.pack(side=tk.LEFT, padx=(0, 8))
        user_box = tk.Frame(right, bg=COLOR_TOPBAR)
        user_box.pack(side=tk.LEFT, padx=(0, 14))
        self.lbl_user_name = tk.Label(user_box, text="", font=FONT_SMALL_BOLD, fg="#FFFFFF", bg=COLOR_TOPBAR)
        self.lbl_user_name.pack(anchor="w")
        self.lbl_user_role = tk.Label(user_box, text="", font=FONT_SMALL, fg=COLOR_NAV_TEXT, bg=COLOR_TOPBAR)
        self.lbl_user_role.pack(anchor="w")

        self.btn_logout = tk.Label(right, text="Đăng xuất ⏻", font=FONT_SMALL_BOLD, fg="#FFFFFF", bg=COLOR_NAV,
                                   padx=12, pady=5, cursor="hand2")
        self.btn_logout.pack(side=tk.LEFT)
        self.btn_logout.bind("<Enter>", lambda e: self.btn_logout.config(bg=COLOR_NAV_HOVER))
        self.btn_logout.bind("<Leave>", lambda e: self.btn_logout.config(bg=COLOR_NAV))

        # 2. THANH ĐIỀU HƯỚNG NGANG
        self.nav_bar = tk.Frame(self, bg=COLOR_NAV, height=42, padx=PAD - 6)
        self.nav_bar.pack(side=tk.TOP, fill=tk.X)
        self.nav_bar.pack_propagate(False)

        # 3. VÙNG NỘI DUNG
        self.content_container = tk.Frame(self, bg=COLOR_BG, padx=PAD, pady=12)
        self.content_container.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    def set_user_info(self, full_name: str, role: str):
        initials = "".join(w[0] for w in full_name.split()[-2:]).upper() or "?"
        self.lbl_avatar.config(text=initials)
        self.lbl_user_name.config(text=full_name)
        self.lbl_user_role.config(text=ROLE_LABELS.get(role, role))

    def create_nav_buttons(self, menu_definitions: list[tuple[str, str]], on_click_callback):
        """Tạo các mục điều hướng ngang. menu_definitions: [(tab_id, nhãn)]."""
        for widget in self.nav_bar.winfo_children():
            widget.destroy()
        self.nav_buttons.clear()

        for tab_id, label in menu_definitions:
            item = tk.Frame(self.nav_bar, bg=COLOR_NAV, cursor="hand2")
            item.pack(side=tk.LEFT, fill=tk.Y, padx=1)
            lbl = tk.Label(item, text=label, font=FONT_NAV, fg=COLOR_NAV_TEXT, bg=COLOR_NAV, padx=12, cursor="hand2")
            lbl.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
            underline = tk.Frame(item, bg=COLOR_NAV, height=3)
            underline.pack(side=tk.BOTTOM, fill=tk.X)
            for w in (item, lbl):
                w.bind("<Button-1>", lambda e, t=tab_id: on_click_callback(t))
                w.bind("<Enter>", lambda e, t=tab_id: self._hover(t, True))
                w.bind("<Leave>", lambda e, t=tab_id: self._hover(t, False))
            self.nav_buttons[tab_id] = (item, lbl, underline)

    def _hover(self, tab_id: str, entering: bool):
        if tab_id == self.active_tab or tab_id not in self.nav_buttons:
            return
        item, lbl, _ = self.nav_buttons[tab_id]
        bg = COLOR_NAV_HOVER if entering else COLOR_NAV
        item.config(bg=bg)
        lbl.config(bg=bg, fg="#FFFFFF" if entering else COLOR_NAV_TEXT)

    def set_active_tab(self, active_tab_id: str):
        self.active_tab = active_tab_id
        for tab_id, (item, lbl, underline) in self.nav_buttons.items():
            active = tab_id == active_tab_id
            item.config(bg=COLOR_NAV)
            lbl.config(bg=COLOR_NAV, fg="#FFFFFF" if active else COLOR_NAV_TEXT)
            underline.config(bg=COLOR_ACCENT if active else COLOR_NAV)

    def set_stock_alert(self, count: int, on_click=None):
        """Hiện chấm cảnh báo khi có sản phẩm dưới mức tồn tối thiểu (bấm để mở màn Kho hàng)."""
        if count > 0:
            self.lbl_stock_alert.config(text=f"⚠ {count} mặt hàng sắp hết")
            if not self.lbl_stock_alert.winfo_ismapped():
                self.lbl_stock_alert.pack(side=tk.LEFT, padx=(0, 16), before=self.lbl_avatar)
            if on_click:
                self.lbl_stock_alert.bind("<Button-1>", lambda e: on_click())
        else:
            self.lbl_stock_alert.pack_forget()

    def bind_logout(self, callback):
        self.btn_logout.bind("<Button-1>", lambda e: callback())
