"""
Điểm khởi chạy ứng dụng (main.py).
Tuân thủ tuyệt đối quy tắc kiến trúc MVC môn học:
Chỉ khởi tạo root = tk.Tk(), truyền vào app = MainController(root) và gọi root.mainloop().
"""
import tkinter as tk
from controllers.main_controller import MainController


def main():
    root = tk.Tk()
    app = MainController(root)
    root.mainloop()


if __name__ == "__main__":
    main()
