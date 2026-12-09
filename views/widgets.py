"""
Các widget dùng chung cho mọi màn hình (widgets.py).
Chỉ chứa code hiển thị, không truy cập CSDL.
"""
import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk

from views.style_config import (
    COLOR_ACCENT, COLOR_BG, COLOR_BORDER, COLOR_CARD, COLOR_DANGER, COLOR_PRIMARY, COLOR_PRIMARY_LIGHT,
    COLOR_SUCCESS, COLOR_TEXT_DARK, COLOR_TEXT_MUTED, COLOR_WARNING, FONT_BOLD, FONT_BODY,
    FONT_KPI_VAL, FONT_PAGE_TITLE, FONT_SMALL, FONT_SMALL_BOLD, FONT_TITLE, GAP, ROW_ALT, ROW_LOW,
    ROW_MUTED_FG, ROW_OUT,
)


# ====================================================================== khung trang & thẻ
class PageHeader(tk.Frame):
    """Tiêu đề trang: vạch màu + tên trang bên trái, các nút thao tác (`actions`) bên phải."""

    def __init__(self, parent, title):
        super().__init__(parent, bg=COLOR_BG)
        tk.Frame(self, bg=COLOR_ACCENT, width=5).pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        tk.Label(self, text=title, font=FONT_PAGE_TITLE, fg=COLOR_TEXT_DARK, bg=COLOR_BG).pack(side=tk.LEFT)
        self.actions = tk.Frame(self, bg=COLOR_BG)
        self.actions.pack(side=tk.RIGHT, anchor="e")


class Card(tk.Frame):
    """Thẻ nền trắng có viền mảnh. Nội dung đặt vào `card.body`; nút phụ trên tiêu đề đặt vào `card.actions`."""

    def __init__(self, parent, title: str = None, padx: int = 14, pady: int = 12, **kwargs):
        super().__init__(parent, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER, **kwargs)
        if title:
            head = tk.Frame(self, bg=COLOR_CARD)
            head.pack(fill=tk.X, padx=padx, pady=(pady, 0))
            tk.Label(head, text=title.upper(), font=FONT_SMALL_BOLD, fg=COLOR_PRIMARY, bg=COLOR_CARD).pack(side=tk.LEFT)
            self.actions = tk.Frame(head, bg=COLOR_CARD)
            self.actions.pack(side=tk.RIGHT)
        else:
            self.actions = None
        self.body = tk.Frame(self, bg=COLOR_CARD)
        self.body.pack(fill=tk.BOTH, expand=True, padx=padx, pady=pady)


def field_label(parent, text: str, required: bool = False) -> tk.Label:
    """Nhãn nhỏ phía trên ô nhập."""
    return tk.Label(parent, text=text + (" *" if required else ""), font=FONT_SMALL_BOLD,
                    fg=COLOR_TEXT_MUTED, bg=parent["bg"], anchor="w")


def set_entry(entry, value, readonly_after: bool = False):
    """Ghi giá trị vào ttk.Entry (kể cả khi đang readonly)."""
    entry.config(state="normal")
    entry.delete(0, tk.END)
    entry.insert(0, "" if value is None else str(value))
    if readonly_after:
        entry.config(state="readonly")


class StatTile(tk.Frame):
    """Ô chỉ số (KPI) có vạch màu bên trái."""

    def __init__(self, parent, title: str, color: str = COLOR_PRIMARY, hint: str = ""):
        super().__init__(parent, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER)
        tk.Frame(self, bg=color, width=4).pack(side=tk.LEFT, fill=tk.Y)
        inner = tk.Frame(self, bg=COLOR_CARD, padx=12, pady=10)
        inner.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tk.Label(inner, text=title.upper(), font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD).pack(anchor="w")
        self.value = tk.Label(inner, text="—", font=FONT_KPI_VAL, fg=color, bg=COLOR_CARD)
        self.value.pack(anchor="w", pady=(2, 0))
        self.hint = tk.Label(inner, text=hint, font=FONT_SMALL, fg=COLOR_TEXT_MUTED, bg=COLOR_CARD)
        self.hint.pack(anchor="w")

    def set(self, value: str, hint: str = None):
        self.value.config(text=value)
        if hint is not None:
            self.hint.config(text=hint)


# ====================================================================== bảng dữ liệu
class DataTable(tk.Frame):
    """
    Bảng dữ liệu = ttk.Treeview + thanh cuộn, các dòng tô màu xen kẽ, hiện chữ "Không có dữ liệu" khi bảng trống.
    columns: danh sách (id, tiêu đề, độ rộng, căn lề) - căn lề: 'w', 'center', 'e'.
    """

    def __init__(self, parent, columns: list[tuple], height: int = 10, stretch: str = None,
                 empty_text: str = "Không có dữ liệu", xscroll: bool = False, selectmode: str = "browse"):
        super().__init__(parent, bg=COLOR_CARD)
        self.col_ids = [c[0] for c in columns]
        self.tree = ttk.Treeview(self, columns=self.col_ids, show="headings", height=height, selectmode=selectmode)
        for col_id, text, width, anchor in columns:
            self.tree.heading(col_id, text=text, anchor=anchor)
            self.tree.column(col_id, width=width, minwidth=40, anchor=anchor,
                             stretch=(stretch is None or col_id == stretch))

        vsb = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        if xscroll:
            hsb = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.tree.xview)
            self.tree.configure(xscrollcommand=hsb.set)
            hsb.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.tree.tag_configure("even", background="#FFFFFF")
        self.tree.tag_configure("odd", background=ROW_ALT)
        self.tree.tag_configure("low", background=ROW_LOW)
        self.tree.tag_configure("out", background=ROW_OUT)
        self.tree.tag_configure("muted", foreground=ROW_MUTED_FG)
        self.tree.tag_configure("good", foreground=COLOR_SUCCESS)
        self.tree.tag_configure("bad", foreground=COLOR_DANGER)
        self.tree.tag_configure("strong", font=FONT_BOLD)

        self.empty_label = tk.Label(self.tree, text=empty_text, font=FONT_BODY, fg=COLOR_TEXT_MUTED, bg="#FFFFFF")

    def set_rows(self, rows: list[tuple]):
        """
        rows: danh sách (iid, values) hoặc (iid, values, tags).
        Dòng có tag nền riêng ('low'/'out') không bị tô sọc để màu cảnh báo luôn hiện rõ.
        """
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(rows):
            iid, values = row[0], row[1]
            tags = list(row[2]) if len(row) > 2 and row[2] else []
            if not any(t in ("low", "out") for t in tags):
                tags.insert(0, "odd" if index % 2 else "even")
            self.tree.insert("", tk.END, iid=str(iid), values=values, tags=tags)
        if rows:
            self.empty_label.place_forget()
        else:
            self.empty_label.place(relx=0.5, rely=0.45, anchor="center")

    def selected_iid(self) -> str | None:
        sel = self.tree.selection()
        return sel[0] if sel else None

    def selected_id(self) -> int | None:
        iid = self.selected_iid()
        try:
            return int(iid) if iid is not None else None
        except ValueError:
            return None

    def clear_selection(self):
        self.tree.selection_remove(*self.tree.selection())

# ====================================================================== thông báo nổi (toast)
_TOAST_COLORS = {"success": COLOR_SUCCESS, "info": COLOR_PRIMARY, "warning": COLOR_WARNING, "error": COLOR_DANGER}


def toast(widget, message: str, kind: str = "success", ms: int = 2600):
    """Thông báo nhỏ tự biến mất ở góc phải dưới cửa sổ (không cần bấm OK)."""
    try:
        root = widget.winfo_toplevel()
        root.update_idletasks()
        tip = tk.Toplevel(root)
        tip.overrideredirect(True)
        try:
            tip.attributes("-topmost", True)
        except tk.TclError:
            pass
        color = _TOAST_COLORS.get(kind, COLOR_PRIMARY)
        frame = tk.Frame(tip, bg=color, padx=2, pady=2)
        frame.pack()
        icon = {"success": "✔", "info": "ℹ", "warning": "⚠", "error": "✖"}.get(kind, "•")
        tk.Label(frame, text=f"{icon}  {message}", font=FONT_BOLD, fg="#FFFFFF", bg=color,
                 padx=14, pady=9, wraplength=380, justify="left").pack()
        tip.update_idletasks()
        x = root.winfo_rootx() + root.winfo_width() - tip.winfo_reqwidth() - 24
        y = root.winfo_rooty() + root.winfo_height() - tip.winfo_reqheight() - 40
        tip.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        tip.after(ms, tip.destroy)
    except tk.TclError:
        pass


# ====================================================================== khung cuộn
class ScrollableFrame(tk.Frame):
    """Khung có thanh cuộn dọc; đặt widget con vào `self.inner`."""

    def __init__(self, parent, bg: str = COLOR_BG, **kwargs):
        super().__init__(parent, bg=bg, **kwargs)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        for w in (self.canvas, self.inner):
            w.bind("<Enter>", self._bind_wheel)
            w.bind("<Leave>", self._unbind_wheel)

    def _on_wheel(self, event):
        if self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _bind_wheel(self, _event):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _event):
        self.canvas.unbind_all("<MouseWheel>")

    def scroll_top(self):
        self.canvas.yview_moveto(0)


# ====================================================================== bộ lọc khoảng ngày
class DateRangeBar(tk.Frame):
    """
    Ô 'Từ ngày' / 'Đến ngày' (dd/mm/yyyy, để trống = không lọc) và các nút chọn nhanh:
    Hôm nay / 7 ngày / Tháng này / Năm nay / Tất cả. Gọi on_change() mỗi khi chọn nhanh hoặc Enter.
    """

    def __init__(self, parent, on_change=None, bg: str = COLOR_CARD, default: str = "all"):
        super().__init__(parent, bg=bg)
        self.on_change = on_change
        tk.Label(self, text="Từ", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=bg).pack(side=tk.LEFT)
        self.entry_from = ttk.Entry(self, width=11)
        self.entry_from.pack(side=tk.LEFT, padx=(4, 8))
        tk.Label(self, text="đến", font=FONT_SMALL_BOLD, fg=COLOR_TEXT_MUTED, bg=bg).pack(side=tk.LEFT)
        self.entry_to = ttk.Entry(self, width=11)
        self.entry_to.pack(side=tk.LEFT, padx=(4, 8))
        for e in (self.entry_from, self.entry_to):
            e.bind("<Return>", lambda _e: self._changed())

        self.preset_buttons = {}
        for key, label in (("today", "Hôm nay"), ("7d", "7 ngày"), ("month", "Tháng này"),
                           ("year", "Năm nay"), ("all", "Tất cả")):
            btn = ttk.Button(self, text=label, style="Small.TButton", command=lambda k=key: self.apply_preset(k))
            btn.pack(side=tk.LEFT, padx=(0, 4))
            self.preset_buttons[key] = btn
        self.apply_preset(default, notify=False)

    def apply_preset(self, key: str, notify: bool = True):
        today = date.today()
        ranges = {
            "today": (today, today),
            "7d": (today - timedelta(days=6), today),
            "month": (today.replace(day=1), today),
            "year": (today.replace(month=1, day=1), today),
            "all": (None, None),
        }
        start, end = ranges.get(key, (None, None))
        set_entry(self.entry_from, start.strftime("%d/%m/%Y") if start else "")
        set_entry(self.entry_to, end.strftime("%d/%m/%Y") if end else "")
        for k, btn in self.preset_buttons.items():
            btn.configure(style="SmallPrimary.TButton" if k == key else "Small.TButton")
        if notify:
            self._changed()

    def _changed(self):
        for btn in self.preset_buttons.values():
            btn.configure(style="Small.TButton")
        if self.on_change:
            self.on_change()

    def get_texts(self) -> tuple[str, str]:
        return self.entry_from.get().strip(), self.entry_to.get().strip()


# ====================================================================== tiện ích nhỏ
class SegmentedChoice(tk.Frame):
    """Nhóm nút chọn một (thay cho Combobox) - dùng cho hình thức thanh toán, nhóm thời gian..."""

    def __init__(self, parent, options: list[str], value: str = None, bg: str = COLOR_CARD, command=None):
        super().__init__(parent, bg=bg)
        self.var = tk.StringVar(value=value or options[0])
        self.buttons = {}
        self.command = command
        for opt in options:
            b = tk.Label(self, text=opt, font=FONT_SMALL_BOLD, padx=10, pady=5, cursor="hand2",
                         highlightthickness=1)
            b.pack(side=tk.LEFT, padx=(0, 4))
            b.bind("<Button-1>", lambda e, o=opt: self.set(o, notify=True))
            self.buttons[opt] = b
        self._refresh()

    def set(self, value: str, notify: bool = False):
        self.var.set(value)
        self._refresh()
        if notify and self.command:
            self.command(value)

    def get(self) -> str:
        return self.var.get()

    def _refresh(self):
        for opt, b in self.buttons.items():
            active = opt == self.var.get()
            b.config(bg=COLOR_PRIMARY if active else "#FFFFFF", fg="#FFFFFF" if active else COLOR_TEXT_DARK,
                     highlightbackground=COLOR_PRIMARY if active else COLOR_BORDER)


def stock_badge_colors(stock: int, min_stock: int) -> tuple[str, str, str]:
    """(chữ, màu chữ, màu nền) cho nhãn tồn kho."""
    if stock <= 0:
        return "Hết hàng", COLOR_DANGER, ROW_OUT
    if stock <= min_stock:
        return f"Còn {stock}", COLOR_WARNING, ROW_LOW
    return f"Còn {stock}", COLOR_SUCCESS, COLOR_PRIMARY_LIGHT


def center_dialog(dlg: tk.Toplevel, parent: tk.Widget, width: int, height: int):
    """Đặt hộp thoại giữa cửa sổ cha."""
    parent.update_idletasks()
    top = parent.winfo_toplevel()
    x = top.winfo_rootx() + max((top.winfo_width() - width) // 2, 0)
    y = top.winfo_rooty() + max((top.winfo_height() - height) // 3, 0)
    dlg.geometry(f"{width}x{height}+{x}+{y}")


def dialog_shell(parent, title: str, width: int, height: int) -> tuple[tk.Toplevel, tk.Frame]:
    """Tạo hộp thoại modal với dải tiêu đề màu rêu. Trả về (dlg, body)."""
    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.configure(bg=COLOR_BG)
    dlg.transient(parent.winfo_toplevel())
    center_dialog(dlg, parent, width, height)
    head = tk.Frame(dlg, bg=COLOR_PRIMARY, padx=16, pady=10)
    head.pack(fill=tk.X)
    tk.Label(head, text=title, font=FONT_TITLE, fg="#FFFFFF", bg=COLOR_PRIMARY).pack(anchor="w")
    body = tk.Frame(dlg, bg=COLOR_BG, padx=GAP * 2, pady=GAP * 2)
    body.pack(fill=tk.BOTH, expand=True)
    try:
        dlg.grab_set()
    except tk.TclError:
        pass
    return dlg, body
