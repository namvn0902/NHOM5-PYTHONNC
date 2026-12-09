"""
Cấu hình giao diện (style_config.py) - chủ đề "Xanh rêu & Cát".
Toàn bộ màu, font và style ttk của ứng dụng được khai báo tập trung tại đây.

Bố cục tổng thể: thanh tiêu đề tối + thanh điều hướng ngang phía trên, nội dung đặt trong các
"thẻ" trắng trên nền cát ấm, thanh trạng thái ở đáy cửa sổ.
"""
import tkinter as tk
from tkinter import ttk

# ------------------------------------------------------------------ BẢNG MÀU
COLOR_TOPBAR = "#0E3B36"        # Thanh tiêu đề (xanh rêu đậm)
COLOR_NAV = "#134E48"           # Thanh điều hướng ngang
COLOR_NAV_TEXT = "#A8C9C2"      # Chữ mục điều hướng chưa chọn
COLOR_NAV_HOVER = "#1B5F57"
COLOR_ACCENT = "#F2A33A"        # Hổ phách: gạch chân mục đang chọn, nút thanh toán
COLOR_ACCENT_HOVER = "#E08F1F"
COLOR_ACCENT_LIGHT = "#FDF0DA"

COLOR_PRIMARY = "#0F766E"       # Xanh rêu: thao tác chính
COLOR_PRIMARY_HOVER = "#0B5C55"
COLOR_PRIMARY_LIGHT = "#DDF1EC"

COLOR_BG = "#F5F1E8"            # Nền cát ấm
COLOR_CARD = "#FFFFFF"          # Nền thẻ
COLOR_SAND = "#EFE8DA"          # Tiêu đề bảng, vùng phụ
COLOR_BORDER = "#E2D9C8"        # Viền thẻ
COLOR_TEXT_DARK = "#1F2A27"
COLOR_TEXT_MUTED = "#6F7B77"

COLOR_SUCCESS = "#2E7D4F"
COLOR_WARNING = "#B7700B"
COLOR_DANGER = "#C0392B"
COLOR_DANGER_HOVER = "#A23023"
COLOR_INFO = "#2B6CB0"

ROW_ALT = "#FAF7F1"             # Sọc xen kẽ của bảng
ROW_LOW = "#FFF1D6"             # Hàng sắp hết
ROW_OUT = "#FBE1DC"             # Hàng hết
ROW_MUTED_FG = "#A39E94"        # Đơn đã hủy / ngừng KD

CHART_COLORS = ["#0F766E", "#F2A33A", "#2B6CB0", "#C0392B", "#7C5CBF", "#5E8C31", "#B85C8A"]

# ------------------------------------------------------------------ FONT
FONT_HEAD_FAMILY = "Bahnschrift"     # Font tiêu đề có sẵn trên Windows 10/11 (Tk tự thay font nếu máy thiếu)
FONT_BODY_FAMILY = "Segoe UI"

FONT_BRAND = (FONT_HEAD_FAMILY, 17, "bold")
FONT_PAGE_TITLE = (FONT_HEAD_FAMILY, 17, "bold")
FONT_TITLE = (FONT_HEAD_FAMILY, 13, "bold")
FONT_SUBTITLE = (FONT_HEAD_FAMILY, 11, "bold")
FONT_NAV = (FONT_BODY_FAMILY, 10, "bold")
FONT_BODY = (FONT_BODY_FAMILY, 10)
FONT_BOLD = (FONT_BODY_FAMILY, 10, "bold")
FONT_SMALL = (FONT_BODY_FAMILY, 9)
FONT_SMALL_BOLD = (FONT_BODY_FAMILY, 9, "bold")
FONT_KPI_VAL = (FONT_HEAD_FAMILY, 18, "bold")
FONT_MONEY_BIG = (FONT_HEAD_FAMILY, 22, "bold")

PAD = 16      # khoảng cách lề màn hình
GAP = 8       # khoảng cách giữa các ô / nút


def setup_ttk_style():
    """Cấu hình toàn bộ style ttk (theme 'clam' cho phép đổi màu nền nút, bảng, tab)."""
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", font=FONT_BODY, background=COLOR_BG, foreground=COLOR_TEXT_DARK)
    style.configure("TFrame", background=COLOR_BG)
    style.configure("Card.TFrame", background=COLOR_CARD)
    style.configure("TLabel", background=COLOR_BG, foreground=COLOR_TEXT_DARK)
    style.configure("Card.TLabel", background=COLOR_CARD)
    style.configure("Muted.TLabel", background=COLOR_CARD, foreground=COLOR_TEXT_MUTED, font=FONT_SMALL)
    style.configure("TCheckbutton", background=COLOR_CARD, foreground=COLOR_TEXT_DARK)
    style.map("TCheckbutton", background=[("active", COLOR_CARD)])
    style.configure("TRadiobutton", background=COLOR_CARD, foreground=COLOR_TEXT_DARK)
    style.map("TRadiobutton", background=[("active", COLOR_CARD)])

    # Ô nhập liệu
    for widget in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(widget, fieldbackground="#FFFFFF", bordercolor=COLOR_BORDER,
                        lightcolor=COLOR_BORDER, darkcolor=COLOR_BORDER, padding=(6, 4),
                        arrowcolor=COLOR_PRIMARY)
        style.map(widget, bordercolor=[("focus", COLOR_PRIMARY)], lightcolor=[("focus", COLOR_PRIMARY)],
                  fieldbackground=[("readonly", "#FFFFFF"), ("disabled", COLOR_SAND)])
    style.map("TCombobox", selectbackground=[("readonly", "#FFFFFF")], selectforeground=[("readonly", COLOR_TEXT_DARK)])

    # Bảng dữ liệu
    style.configure("Treeview", background="#FFFFFF", fieldbackground="#FFFFFF", foreground=COLOR_TEXT_DARK,
                    rowheight=30, font=FONT_BODY, borderwidth=0, relief="flat")
    style.configure("Treeview.Heading", background=COLOR_SAND, foreground=COLOR_TEXT_DARK, font=FONT_SMALL_BOLD,
                    relief="flat", padding=(8, 7), bordercolor=COLOR_BORDER)
    style.map("Treeview.Heading", background=[("active", "#E6DCC9")])
    style.map("Treeview", background=[("selected", COLOR_PRIMARY_LIGHT)],
              foreground=[("selected", COLOR_TEXT_DARK)])
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    # Nút bấm
    def button(name, bg, fg, hover, border=None, pad=(14, 7), font=FONT_BOLD):
        style.configure(name, background=bg, foreground=fg, font=font, padding=pad,
                        relief="solid" if border else "flat", borderwidth=1, bordercolor=border or bg,
                        lightcolor=bg, darkcolor=bg, focuscolor=bg, anchor="center")
        style.map(name, background=[("disabled", "#E7E2D8"), ("pressed", hover), ("active", hover)],
                  foreground=[("disabled", "#A39E94")],
                  bordercolor=[("active", border or hover)], lightcolor=[("active", hover)],
                  darkcolor=[("active", hover)])

    button("TButton", "#FFFFFF", COLOR_TEXT_DARK, COLOR_SAND, border=COLOR_BORDER, font=FONT_BODY)
    button("Primary.TButton", COLOR_PRIMARY, "#FFFFFF", COLOR_PRIMARY_HOVER)
    button("Accent.TButton", COLOR_ACCENT, COLOR_TEXT_DARK, COLOR_ACCENT_HOVER)
    button("Danger.TButton", "#FFFFFF", COLOR_DANGER, "#FBE9E6", border="#EBC2BB")
    button("Secondary.TButton", "#FFFFFF", COLOR_TEXT_DARK, COLOR_SAND, border=COLOR_BORDER)
    button("Success.TButton", COLOR_PRIMARY, "#FFFFFF", COLOR_PRIMARY_HOVER)
    button("Small.TButton", "#FFFFFF", COLOR_TEXT_DARK, COLOR_SAND, border=COLOR_BORDER, pad=(8, 3), font=FONT_SMALL)
    button("SmallPrimary.TButton", COLOR_PRIMARY, "#FFFFFF", COLOR_PRIMARY_HOVER, pad=(8, 3), font=FONT_SMALL_BOLD)
    button("Chip.TButton", COLOR_PRIMARY_LIGHT, COLOR_PRIMARY, "#C7E7DF", pad=(10, 4), font=FONT_SMALL_BOLD)
    button("Big.TButton", COLOR_ACCENT, COLOR_TEXT_DARK, COLOR_ACCENT_HOVER, pad=(14, 12),
           font=(FONT_HEAD_FAMILY, 13, "bold"))

    # Tab con trong một trang (ví dụ Kho hàng, Hệ thống)
    style.configure("TNotebook", background=COLOR_BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", background=COLOR_SAND, foreground=COLOR_TEXT_MUTED, padding=(16, 7),
                    font=FONT_BOLD, borderwidth=0)
    style.map("TNotebook.Tab", background=[("selected", COLOR_CARD)],
              foreground=[("selected", COLOR_PRIMARY)], expand=[("selected", (0, 0, 0, 0))])

    style.configure("TLabelframe", background=COLOR_CARD, bordercolor=COLOR_BORDER)
    style.configure("TLabelframe.Label", background=COLOR_CARD, foreground=COLOR_PRIMARY, font=FONT_SMALL_BOLD)

    style.configure("Vertical.TScrollbar", background=COLOR_SAND, troughcolor="#FFFFFF", bordercolor="#FFFFFF",
                    arrowcolor=COLOR_TEXT_MUTED, lightcolor=COLOR_SAND, darkcolor=COLOR_SAND)
    style.configure("Horizontal.TScrollbar", background=COLOR_SAND, troughcolor="#FFFFFF", bordercolor="#FFFFFF",
                    arrowcolor=COLOR_TEXT_MUTED, lightcolor=COLOR_SAND, darkcolor=COLOR_SAND)
    style.configure("TSeparator", background=COLOR_BORDER)
    return style

