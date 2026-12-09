"""
Màn hình Báo cáo (report_view.py) - biểu đồ Matplotlib nhúng trong Tkinter (FigureCanvasTkAgg):
- 5 ô chỉ số: doanh thu, lợi nhuận, số hóa đơn, sản phẩm bán ra, trung bình mỗi đơn.
- 4 biểu đồ: doanh thu & lợi nhuận theo thời gian, cơ cấu theo danh mục,
  top sản phẩm bán chạy, top khách hàng chi tiêu.
"""
import tkinter as tk
from tkinter import ttk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from utils.validator import format_currency
from views.style_config import (
    CHART_COLORS, COLOR_ACCENT, COLOR_BG, COLOR_BORDER, COLOR_CARD, COLOR_PRIMARY, COLOR_TEXT_DARK,
    COLOR_TEXT_MUTED, GAP,
)
from views.widgets import Card, DateRangeBar, PageHeader, SegmentedChoice, StatTile

matplotlib.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
matplotlib.rcParams["axes.edgecolor"] = COLOR_BORDER
matplotlib.rcParams["axes.labelcolor"] = COLOR_TEXT_MUTED
matplotlib.rcParams["xtick.color"] = COLOR_TEXT_MUTED
matplotlib.rcParams["ytick.color"] = COLOR_TEXT_MUTED

GROUP_OPTIONS = {"Theo ngày": "day", "Theo tháng": "month", "Theo năm": "year"}


def _millions(value, _pos=None) -> str:
    return f"{value / 1_000_000:,.0f}tr".replace(",", ".")


class ReportView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLOR_BG)
        self.parent = parent
        self._build_ui()

    def _build_ui(self):
        header = PageHeader(self, "Báo cáo kinh doanh")
        header.pack(fill=tk.X, pady=(0, 10))
        self.btn_export_csv = ttk.Button(header.actions, text="⭳ Xuất báo cáo", style="Primary.TButton")
        self.btn_export_csv.pack(side=tk.RIGHT)
        self.btn_refresh = ttk.Button(header.actions, text="⟳ Làm mới")
        self.btn_refresh.pack(side=tk.RIGHT, padx=(0, GAP))

        filters = tk.Frame(self, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER, padx=12, pady=8)
        filters.pack(fill=tk.X, pady=(0, 10))
        self.date_bar = DateRangeBar(filters, default="all")
        self.date_bar.pack(side=tk.LEFT)
        self.group_choice = SegmentedChoice(filters, list(GROUP_OPTIONS))
        self.group_choice.pack(side=tk.RIGHT)

        tiles = tk.Frame(self, bg=COLOR_BG)
        tiles.pack(fill=tk.X, pady=(0, 10))
        tiles.columnconfigure(tuple(range(5)), weight=1, uniform="kpi")
        self.tile_revenue = StatTile(tiles, "Doanh thu", COLOR_PRIMARY)
        self.tile_profit = StatTile(tiles, "Lợi nhuận", "#2E7D4F")
        self.tile_orders = StatTile(tiles, "Hóa đơn", "#2B6CB0")
        self.tile_items = StatTile(tiles, "Sản phẩm bán ra", "#B7700B")
        self.tile_avg = StatTile(tiles, "Trung bình / đơn", "#7C5CBF")
        for i, t in enumerate((self.tile_revenue, self.tile_profit, self.tile_orders, self.tile_items, self.tile_avg)):
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else GAP, 0))

        grid = tk.Frame(self, bg=COLOR_BG)
        grid.pack(fill=tk.BOTH, expand=True)
        grid.columnconfigure(0, weight=3, uniform="c")
        grid.columnconfigure(1, weight=2, uniform="c")
        grid.rowconfigure((0, 1), weight=1, uniform="r")

        self.fig_time, self.ax_time, self.canvas_time = self._chart(grid, "Doanh thu & lợi nhuận theo thời gian", 0, 0)
        self.fig_cat, self.ax_cat, self.canvas_cat = self._chart(grid, "Cơ cấu doanh số theo danh mục", 0, 1)
        self.fig_top, self.ax_top, self.canvas_top = self._chart(grid, "Top sản phẩm bán chạy (số lượng)", 1, 0)
        self.fig_cust, self.ax_cust, self.canvas_cust = self._chart(grid, "Top khách hàng theo chi tiêu", 1, 1)

    def _chart(self, parent, title: str, row: int, col: int):
        card = Card(parent, title=title, padx=8, pady=6)
        card.grid(row=row, column=col, sticky="nsew", padx=(0 if col == 0 else GAP, 0), pady=(0 if row == 0 else GAP, 0))
        fig = Figure(figsize=(4, 2.2), dpi=96, facecolor=COLOR_CARD)
        ax = fig.add_subplot(111)
        canvas = FigureCanvasTkAgg(fig, master=card.body)
        widget = canvas.get_tk_widget()
        widget.configure(bg=COLOR_CARD, highlightthickness=0)
        widget.pack(fill=tk.BOTH, expand=True)
        return fig, ax, canvas

    @staticmethod
    def _style_axes(ax):
        ax.set_facecolor(COLOR_CARD)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=8)

    @staticmethod
    def _empty(ax, text="Chưa có dữ liệu trong khoảng thời gian này"):
        ax.text(0.5, 0.5, text, ha="center", va="center", color=COLOR_TEXT_MUTED, fontsize=9, transform=ax.transAxes)
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)

    @staticmethod
    def _draw(fig, canvas):
        try:
            fig.tight_layout(pad=0.8)
        except Exception:
            pass
        canvas.draw_idle()

    # --- Các hàm cập nhật số liệu dành cho Controller ---
    def update_kpis(self, kpi: dict):
        revenue = float(kpi.get("total_revenue", 0))
        profit = float(kpi.get("total_profit", 0))
        margin = f"biên {profit / revenue * 100:.1f}%" if revenue else "—"
        self.tile_revenue.set(format_currency(revenue), "tiền khách thực trả")
        self.tile_profit.set(format_currency(profit), margin)
        self.tile_orders.set(f"{kpi.get('total_orders', 0):,}".replace(",", "."), "đơn hoàn tất")
        self.tile_items.set(f"{kpi.get('items_sold', 0):,}".replace(",", "."),
                            f"{kpi.get('low_stock_count', 0)} mặt hàng sắp hết")
        self.tile_avg.set(format_currency(kpi.get("avg_order_value", 0)), f"{kpi.get('total_products', 0)} sản phẩm đang bán")

    def render_time_chart(self, series: list[dict]):
        ax = self.ax_time
        ax.clear()
        if not series:
            self._empty(ax)
        else:
            self._style_axes(ax)
            labels = [s["label"] for s in series]
            x = list(range(len(labels)))
            revenue = [float(s["revenue"] or 0) for s in series]
            profit = [float(s["profit"] or 0) for s in series]
            ax.bar(x, revenue, color=COLOR_PRIMARY, width=0.6, label="Doanh thu", zorder=2)
            ax.plot(x, profit, color=COLOR_ACCENT, marker="o", linewidth=2, markersize=4, label="Lợi nhuận", zorder=3)
            step = max(1, len(labels) // 10)
            ax.set_xticks(x[::step])
            ax.set_xticklabels([lbl[:5] if len(lbl) == 10 else lbl for lbl in labels[::step]], rotation=0)
            ax.yaxis.set_major_formatter(FuncFormatter(_millions))
            ax.grid(axis="y", color="#EFE8DA", zorder=0)
            ax.legend(fontsize=8, frameon=False, loc="upper left")
        self._draw(self.fig_time, self.canvas_time)

    def render_category_chart(self, data: list[dict]):
        ax = self.ax_cat
        ax.clear()
        if not data:
            self._empty(ax)
        else:
            values = [float(c["category_revenue"]) for c in data]
            wedges, _texts, autotexts = ax.pie(
                values, labels=None, autopct=lambda p: f"{p:.0f}%" if p >= 5 else "", startangle=90,
                colors=CHART_COLORS[:len(values)], pctdistance=0.78,
                wedgeprops={"width": 0.42, "edgecolor": COLOR_CARD, "linewidth": 2}, textprops={"fontsize": 8})
            for t in autotexts:
                t.set_color("#FFFFFF")
                t.set_fontweight("bold")
            ax.legend(wedges, [c["category_name"] for c in data], fontsize=8, frameon=False,
                      loc="center left", bbox_to_anchor=(0.95, 0.5))
            ax.set_aspect("equal")
        self._draw(self.fig_cat, self.canvas_cat)

    def _barh(self, ax, labels, values, color, money: bool):
        self._style_axes(ax)
        y = list(range(len(labels)))[::-1]
        ax.barh(y, values, color=color, height=0.6, zorder=2)
        ax.set_yticks(y)
        ax.set_yticklabels([lbl if len(lbl) <= 24 else lbl[:23] + "…" for lbl in labels], fontsize=8)
        ax.grid(axis="x", color="#EFE8DA", zorder=0)
        if money:
            ax.xaxis.set_major_formatter(FuncFormatter(_millions))
        for yi, v in zip(y, values):
            ax.text(v, yi, f" {_millions(v) if money else int(v)}", va="center", fontsize=8, color=COLOR_TEXT_DARK)

    def render_top_products(self, products: list[dict]):
        ax = self.ax_top
        ax.clear()
        if not products:
            self._empty(ax)
        else:
            self._barh(ax, [p["product_name"] for p in products], [float(p["total_sold"]) for p in products],
                       COLOR_PRIMARY, money=False)
        self._draw(self.fig_top, self.canvas_top)

    def render_top_customers(self, customers: list[dict]):
        ax = self.ax_cust
        ax.clear()
        if not customers:
            self._empty(ax, "Chưa có khách hàng thành viên mua trong kỳ")
        else:
            self._barh(ax, [c["full_name"] for c in customers], [float(c["total_spent"]) for c in customers],
                       COLOR_ACCENT, money=True)
        self._draw(self.fig_cust, self.canvas_cust)

    # Giữ tên hàm cũ để tương thích
    def get_group_by(self) -> str:
        return GROUP_OPTIONS.get(self.group_choice.get(), "day")

