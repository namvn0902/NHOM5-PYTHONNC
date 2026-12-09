"""
Controller Hệ thống (system_controller.py): quản lý tài khoản, xem nhật ký hoạt động, sao lưu / khôi phục.
"""
import os
from datetime import datetime
from tkinter import filedialog, messagebox, simpledialog

from models.audit_model import AuditModel
from config import BACKUP_DIR
from models.backup_model import BackupModel
from models.user_model import UserModel
from views.system_view import SystemView

CONFIRM_WORD = "XAC NHAN"


class SystemController:
    def __init__(self, view: SystemView, ctx):
        self.view = view
        self.ctx = ctx
        self.user_model = UserModel()
        self.audit_model = AuditModel()
        self.backup_model = BackupModel()
        v = self.view
        v.btn_create_user.config(command=self.create_user)
        v.btn_toggle_user.config(command=self.toggle_user)
        v.btn_reset_password.config(command=self.reset_password)
        v.btn_audit_refresh.config(command=self.load_audit)
        v.entry_audit.bind("<KeyRelease>", lambda e: self.load_audit())   # gõ đến đâu lọc đến đó
        v.entry_audit.bind("<Return>", lambda e: self.load_audit())
        v.btn_backup.config(command=lambda: self.backup(ask_path=False))
        v.btn_backup_as.config(command=lambda: self.backup(ask_path=True))
        v.btn_restore.config(command=self.restore)
        v.btn_open_folder.config(command=self.open_folder)
        v.backup_table.tree.bind("<Double-1>", lambda e: self.restore_selected())

    def load_data(self):
        self.load_users()
        self.load_audit()
        self.load_backups()

    # ------------------------------------------------------------------ tài khoản
    def load_users(self):
        self.view.populate_users(self.user_model.get_all(), self.ctx.user_id)

    def create_user(self):
        data = self.view.get_new_user()
        try:
            self.user_model.insert(data)
        except ValueError as e:
            messagebox.showerror("Không tạo được tài khoản", str(e))
            return
        self.ctx.log("Tạo tài khoản", f"{data['username']} ({data['role']})")
        self.ctx.notify(f"Đã tạo tài khoản {data['username']}")
        self.view.clear_new_user()
        self.load_users()

    def toggle_user(self):
        uid = self.view.users_table.selected_id()
        if not uid:
            messagebox.showwarning("Chưa chọn", "Chọn tài khoản trong bảng!")
            return
        if uid == self.ctx.user_id:
            messagebox.showwarning("Không thể khóa", "Không thể tự khóa tài khoản đang đăng nhập.")
            return
        user = self.user_model.get_by_id(uid)
        new_state = not user["is_active"]
        if not new_state:
            admins = [u for u in self.user_model.get_all() if u["role"] == "ADMIN" and u["is_active"]]
            if user["role"] == "ADMIN" and len(admins) <= 1:
                messagebox.showwarning("Không thể khóa", "Phải còn ít nhất một quản trị viên hoạt động.")
                return
        self.user_model.set_active(uid, new_state)
        self.ctx.log("Mở khóa tài khoản" if new_state else "Khóa tài khoản", user["username"])
        self.ctx.notify(f"Đã {'mở khóa' if new_state else 'khóa'} tài khoản {user['username']}")
        self.load_users()

    def reset_password(self):
        uid = self.view.users_table.selected_id()
        if not uid:
            messagebox.showwarning("Chưa chọn", "Chọn tài khoản cần đặt lại mật khẩu!")
            return
        user = self.user_model.get_by_id(uid)
        pwd = simpledialog.askstring("Đặt lại mật khẩu", f"Mật khẩu mới cho '{user['username']}' (≥ 6 ký tự):",
                                     show="•", parent=self.view)
        if not pwd:
            return
        try:
            self.user_model.change_password(uid, pwd)
        except ValueError as e:
            messagebox.showerror("Không hợp lệ", str(e))
            return
        self.ctx.log("Đặt lại mật khẩu", user["username"])
        self.ctx.notify("Đã đặt lại mật khẩu")

    # ------------------------------------------------------------------ nhật ký
    def load_audit(self):
        self.view.populate_audit(self.audit_model.search(self.view.entry_audit.get()))

    # ------------------------------------------------------------------ sao lưu
    def load_backups(self):
        files = []
        if BACKUP_DIR.is_dir():
            for f in sorted(BACKUP_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]:
                st = f.stat()
                files.append((f.name, datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
                              f"{st.st_size / 1024:,.0f} KB".replace(",", ".")))
        self.view.populate_backups(files)

    def backup(self, ask_path: bool):
        path = None
        if ask_path:
            path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Sao lưu JSON", "*.json")],
                                                initialfile=f"backup_{datetime.now():%Y%m%d_%H%M%S}.json",
                                                initialdir=str(BACKUP_DIR),
                                                title="Lưu bản sao lưu")
            if not path:
                return
        try:
            saved = self.backup_model.export_to_file(path)
        except Exception as e:
            self.view.set_backup_status(f"Sao lưu thất bại: {e}", error=True)
            return
        self.ctx.log("Sao lưu dữ liệu", str(saved))
        self.view.set_backup_status(f"✔ Đã sao lưu: {saved}")
        self.ctx.notify("Đã sao lưu dữ liệu")
        self.load_backups()

    def restore_selected(self):
        name = self.view.backup_table.selected_iid()
        if name:
            self._restore_path(BACKUP_DIR / name)

    def restore(self):
        path = filedialog.askopenfilename(filetypes=[("Sao lưu JSON", "*.json")], title="Chọn file sao lưu",
                                          initialdir=str(BACKUP_DIR) if BACKUP_DIR.is_dir() else None)
        if path:
            self._restore_path(path)

    def _restore_path(self, path):
        try:
            data = self.backup_model.read_backup(path)
        except Exception as e:
            messagebox.showerror("File không hợp lệ", str(e))
            return
        counts = ", ".join(f"{t}: {len(rows)}" for t, rows in data["tables"].items())
        typed = simpledialog.askstring(
            "Khôi phục dữ liệu - GHI ĐÈ TOÀN BỘ",
            f"Bản sao lưu lúc {data.get('created_at')}\n({counts})\n\n"
            f"Toàn bộ dữ liệu hiện tại sẽ bị thay thế. Ứng dụng sẽ tự sao lưu dữ liệu hiện tại trước.\n"
            f"Gõ đúng chữ {CONFIRM_WORD} để tiếp tục:", parent=self.view)
        if (typed or "").strip().upper() != CONFIRM_WORD:
            self.view.set_backup_status("Đã hủy khôi phục (chưa gõ đúng chữ xác nhận).", error=True)
            return
        try:
            safety = self.backup_model.export_to_file()
            self.backup_model.restore_from_file(path)
        except Exception as e:
            messagebox.showerror("Khôi phục thất bại", f"Dữ liệu chưa bị thay đổi.\n{e}")
            return
        self.ctx.log("Khôi phục dữ liệu", f"từ {path} (bản an toàn: {safety.name})")
        self.view.set_backup_status(f"✔ Đã khôi phục từ {path}\nBản sao lưu an toàn trước khi ghi đè: {safety.name}")
        messagebox.showinfo("Hoàn tất", "Đã khôi phục dữ liệu. Nên đăng xuất và đăng nhập lại để làm mới mọi màn hình.")
        self.load_data()

    def open_folder(self):
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(BACKUP_DIR)  # Windows
        except (AttributeError, OSError):
            messagebox.showinfo("Thư mục sao lưu", str(BACKUP_DIR))
