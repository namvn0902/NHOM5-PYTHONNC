"""
Xuất dữ liệu bảng ra file Excel (.xlsx, cần thư viện openpyxl) hoặc CSV (UTF-8 có BOM để Excel đọc đúng dấu).
Mỗi "sheet" là một bộ (tiêu đề cột, các dòng). Số tiền nên truyền vào dạng số để Excel tính toán được.
"""
import csv
from pathlib import Path
from tkinter import filedialog

from config import EXPORTS_DIR

try:  # openpyxl là tùy chọn: thiếu thì vẫn xuất được CSV
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:  # pragma: no cover - phụ thuộc máy
    HAS_OPENPYXL = False

HEADER_FILL = "0F766E"


def ask_save_path(title: str, file_name: str) -> str:
    """Hộp thoại chọn nơi lưu, mặc định mở thư mục exports/. Trả về "" nếu người dùng bấm Hủy."""
    types = [("CSV (Excel đọc được)", "*.csv")]
    if HAS_OPENPYXL:   # ưu tiên Excel nếu máy có openpyxl
        types.insert(0, ("Excel Workbook", "*.xlsx"))
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return filedialog.asksaveasfilename(title=title, initialfile=file_name, initialdir=str(EXPORTS_DIR),
                                        filetypes=types, defaultextension=".xlsx" if HAS_OPENPYXL else ".csv")


def export_sheets(file_path: str, sheets: list[tuple[str, list[str], list[list]]], title: str = "") -> Path:
    """
    Ghi nhiều bảng ra một file.
    - .xlsx: mỗi bảng một sheet, tiêu đề cột tô màu, cột tiền định dạng #,##0.
    - .csv : các bảng nối tiếp nhau, cách nhau một dòng trống.
    """
    path = Path(file_path)
    if path.suffix.lower() == ".xlsx":
        if not HAS_OPENPYXL:
            raise RuntimeError("Máy chưa cài openpyxl. Chạy: python -m pip install openpyxl (hoặc chọn lưu .csv).")
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        for sheet_name, headers, rows in sheets:
            ws = wb.create_sheet(title=sheet_name[:31])
            start_row = 1
            if title:
                ws.cell(row=1, column=1, value=title).font = Font(bold=True, size=13)
                start_row = 3
            for col, head in enumerate(headers, start=1):
                cell = ws.cell(row=start_row, column=col, value=head)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor=HEADER_FILL)
                cell.alignment = Alignment(horizontal="center", vertical="center")
            for r_index, row in enumerate(rows, start=start_row + 1):
                for c_index, value in enumerate(row, start=1):
                    cell = ws.cell(row=r_index, column=c_index, value=value)
                    if isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) >= 1000:
                        cell.number_format = "#,##0"
            for col in range(1, len(headers) + 1):
                values = [str(headers[col - 1])] + [str(r[col - 1]) for r in rows if col - 1 < len(r)]
                ws.column_dimensions[get_column_letter(col)].width = min(max(len(v) for v in values) + 3, 48)
            ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
        wb.save(path)
        return path

    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if title:
            writer.writerow([title])
            writer.writerow([])
        for index, (sheet_name, headers, rows) in enumerate(sheets):
            if len(sheets) > 1:
                writer.writerow([f"--- {sheet_name.upper()} ---"])
            writer.writerow(headers)
            writer.writerows(rows)
            if index < len(sheets) - 1:
                writer.writerow([])
    return path
