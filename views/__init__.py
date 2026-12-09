"""
Package views: Chứa toàn bộ các khung giao diện người dùng Tkinter/ttk.
Tuân thủ nguyên tắc: Không import database hay viết SQL trong View.
"""
from views.style_config import setup_ttk_style
from views.login_view import LoginView
from views.main_view import MainView
from views.pos_sales_view import PosSalesView
from views.product_view import ProductView
from views.customer_view import CustomerView
from views.order_history_view import OrderHistoryView
from views.inventory_view import InventoryView
from views.supplier_view import SupplierView
from views.report_view import ReportView
from views.assistant_view import AssistantView
from views.system_view import SystemView
