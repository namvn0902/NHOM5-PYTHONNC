"""
Controller Chính điều phối toàn bộ ứng dụng (main_controller.py).
Quản lý vòng đời ứng dụng, phiên đăng nhập, phân quyền chức năng và chuyển màn hình.

Phân quyền:
- ADMIN     : tất cả các màn hình.
- SALES     : Bán hàng, Hóa đơn, Khách hàng, Trợ lý.
- WAREHOUSE : Sản phẩm, Kho hàng, Nhà cung cấp, Hóa đơn, Trợ lý.
"""
import tkinter as tk
from tkinter import messagebox

from config import APP_NAME
from controllers.app_context import AppContext
from controllers.assistant_controller import AssistantController
from controllers.auth_controller import AuthController
from controllers.customer_controller import CustomerController
from controllers.inventory_controller import InventoryController
from controllers.order_controller import OrderController
from controllers.pos_controller import PosController
from controllers.product_controller import ProductController
from controllers.report_controller import ReportController
from controllers.supplier_controller import SupplierController
from controllers.system_controller import SystemController
from models.product_model import ProductModel
from views.assistant_view import AssistantView
from views.customer_view import CustomerView
from views.inventory_view import InventoryView
from views.login_view import LoginView
from views.main_view import MainView
from views.order_history_view import OrderHistoryView
from views.pos_sales_view import PosSalesView
from views.product_view import ProductView
from views.report_view import ReportView
from views.style_config import COLOR_BG, COLOR_BORDER, setup_ttk_style
from views.supplier_view import SupplierView
from views.system_view import SystemView

# Danh sách màn hình: (mã, tên trên menu, các vai trò được vào, lớp View, lớp Controller)
PAGES = [
    ("pos", "Bán hàng", ("ADMIN", "SALES"), PosSalesView, PosController),
    ("order", "Hóa đơn", ("ADMIN", "SALES", "WAREHOUSE"), OrderHistoryView, OrderController),
    ("customer", "Khách hàng", ("ADMIN", "SALES"), CustomerView, CustomerController),
    ("product", "Sản phẩm", ("ADMIN", "WAREHOUSE"), ProductView, ProductController),
    ("inventory", "Kho hàng", ("ADMIN", "WAREHOUSE"), InventoryView, InventoryController),
    ("supplier", "Nhà cung cấp", ("ADMIN", "WAREHOUSE"), SupplierView, SupplierController),
    ("report", "Báo cáo", ("ADMIN",), ReportView, ReportController),
    ("assistant", "Trợ lý AI", ("ADMIN", "SALES", "WAREHOUSE"), AssistantView, AssistantController),
    ("system", "Hệ thống", ("ADMIN",), SystemView, SystemController),
]


class MainController:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.current_user: dict | None = None
        self.tabs = {}          # mã màn hình -> View
        self.controllers = {}   # mã màn hình -> Controller
        self.active_tab = None

        self._configure_window()
        setup_ttk_style()
        self.show_login_screen()

    def _configure_window(self):
        self.root.title(APP_NAME)
        self.root.geometry("1320x820")
        self.root.minsize(1120, 700)
        self.root.configure(bg=COLOR_BG)
        # Viền các thẻ (Frame có highlightthickness) giữ màu nhạt cả khi được focus
        self.root.option_add("*highlightColor", COLOR_BORDER)

    def _clear_root(self):
        self.root.unbind("<F2>")
        self.root.unbind("<F9>")
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_login_screen(self):
        self._clear_root()
        self.tabs, self.controllers = {}, {}
        self.login_view = LoginView(self.root)
        self.login_view.pack(fill=tk.BOTH, expand=True)
        self.auth_controller = AuthController(self.login_view, self.on_login_success)

    def on_login_success(self, user_info: dict):
        self.current_user = user_info
        self.show_main_screen()

    def get_current_user(self):
        return self.current_user

    def show_main_screen(self):
        """Khởi tạo giao diện chính và các màn hình theo phân quyền."""
        self._clear_root()
        self.main_view = MainView(self.root)
        self.main_view.pack(fill=tk.BOTH, expand=True)
        self.main_view.set_user_info(self.current_user["full_name"], self.current_user["role"])
        self.main_view.bind_logout(self.handle_logout)

        self.ctx = AppContext(self.root, self.get_current_user, navigate=self.switch_tab,
                              refresh_alerts=self.refresh_stock_alert)
        self.tabs, self.controllers = {}, {}
        role = self.current_user["role"]
        menu_items = []
        for tab_id, label, roles, view_cls, ctrl_cls in PAGES:
            if role not in roles:
                continue
            view = view_cls(self.main_view.content_container)
            self.tabs[tab_id] = view
            self.controllers[tab_id] = ctrl_cls(view, self.ctx)
            menu_items.append((tab_id, label))

        self.ctx.available_tabs = tuple(self.tabs)
        self.main_view.create_nav_buttons(menu_items, self.switch_tab)
        self.root.bind("<F2>", lambda e: self._shortcut("focus_search"))
        self.root.bind("<F9>", lambda e: self._shortcut("handle_checkout"))
        self.refresh_stock_alert()
        if menu_items:
            self.switch_tab(menu_items[0][0])

    def _shortcut(self, method: str):
        ctrl = self.controllers.get(self.active_tab)
        if ctrl is not None and hasattr(ctrl, method):
            getattr(ctrl, method)()

    def switch_tab(self, tab_id: str, **kwargs):
        """Chuyển màn hình và nạp lại dữ liệu mới nhất của màn đó."""
        if tab_id not in self.tabs:
            return
        for view in self.tabs.values():
            view.pack_forget()
        self.tabs[tab_id].pack(fill=tk.BOTH, expand=True)
        self.active_tab = tab_id
        ctrl = self.controllers.get(tab_id)
        if ctrl is not None and hasattr(ctrl, "load_data"):
            try:
                ctrl.load_data()
            except Exception as e:
                messagebox.showerror("Lỗi tải dữ liệu", f"Không tải được dữ liệu màn hình:\n{e}")
        if kwargs and ctrl is not None and hasattr(ctrl, "on_navigate"):
            ctrl.on_navigate(**kwargs)
        self.main_view.set_active_tab(tab_id)
        self.refresh_stock_alert()

    def refresh_stock_alert(self):
        """Cập nhật nút cảnh báo hàng sắp hết (chỉ ADMIN / WAREHOUSE). Gọi lại mỗi lần chuyển màn hình."""
        if not self.current_user or self.current_user["role"] not in ("ADMIN", "WAREHOUSE"):
            return
        try:
            count = ProductModel().count_low_stock()
            self.main_view.set_stock_alert(count, on_click=lambda: self.switch_tab("inventory"))
        except Exception:
            pass

    def handle_logout(self):
        if messagebox.askyesno("Đăng xuất", "Kết thúc ca làm việc và đăng xuất khỏi hệ thống?"):
            self.ctx.log("Đăng xuất", f"{self.current_user['full_name']} kết thúc ca")
            self.current_user = None
            self.show_login_screen()
