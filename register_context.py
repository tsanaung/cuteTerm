import sys
import os
import ctypes
import winreg
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QCheckBox, QPushButton, QLabel, QMessageBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon

class RegisterApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("cuteTerm Integration Tool")
        self.resize(450, 250)
        
        # Dracula Theme Colors
        self.colors = {
            "bg": "#282a36", "fg": "#f8f8f2", "comment": "#6272a4",
            "green": "#50fa7b", "red": "#ff5555", "purple": "#bd93f9",
            "yellow": "#f1fa8c", "current_line": "#44475a"
        }
        c = self.colors

        # Check Admin
        if not ctypes.windll.shell32.IsUserAnAdmin():
            QMessageBox.critical(self, "Error", "Please run this tool as Administrator!\n(Right-click -> Run as administrator)")
            sys.exit(1)

        # Main Widget
        widget = QWidget()
        widget.setStyleSheet(f"QWidget {{ background-color: {c['bg']}; }}")
        self.setCentralWidget(widget)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)

        # Title
        title = QLabel("⚙️ Windows Explorer Integration")
        title.setStyleSheet(f"color: {c['purple']}; font-size: 18px; font-weight: bold; margin-bottom: 10px;")
        layout.addWidget(title)

        # Checkboxes
        self.chk_context = QCheckBox("Add 'Open with cuteTerm' to Right-Click Menu")
        self.chk_default = QCheckBox("Set as Default Program for text files (.txt, .py, .md)")
        
        checkbox_style = f"""
            QCheckBox {{ color: {c['fg']}; font-size: 13px; spacing: 10px; margin: 5px 0; }}
            QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 3px; border: 1px solid {c['comment']}; background: {c['bg']}; }}
            QCheckBox::indicator:checked {{ background: {c['green']}; border: 1px solid {c['green']}; }}
        """
        self.chk_context.setStyleSheet(checkbox_style)
        self.chk_default.setStyleSheet(checkbox_style)
        
        self.chk_context.setChecked(self._check_reg(r"Directory\Background\shell\cuteTerm"))
        self.chk_default.setChecked(self._check_reg(r"Applications\cuteTerm.exe"))
        
        layout.addWidget(self.chk_context)
        layout.addWidget(self.chk_default)
        layout.addSpacing(20)

        # Buttons
        btn_layout = QHBoxLayout()
        
        self.btn_apply = QPushButton("Apply Changes")
        self.btn_apply.setStyleSheet(f"""
            QPushButton {{ background-color: {c['purple']}; color: {c['bg']}; border: none; border-radius: 6px; padding: 10px 20px; font-size: 13px; font-weight: bold; }}
            QPushButton:hover {{ background-color: #d4a8ff; }}
        """)
        self.btn_apply.clicked.connect(self.apply_changes)
        btn_layout.addWidget(self.btn_apply)

        self.btn_remove = QPushButton("Remove All")
        self.btn_remove.setStyleSheet(f"""
            QPushButton {{ background-color: transparent; color: {c['red']}; border: 1px solid {c['red']}; border-radius: 6px; padding: 10px 20px; font-size: 13px; font-weight: bold; }}
            QPushButton:hover {{ background-color: {c['red']}; color: {c['fg']}; }}
        """)
        self.btn_remove.clicked.connect(self.remove_changes)
        btn_layout.addWidget(self.btn_remove)
        
        layout.addLayout(btn_layout)

        # Status
        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {c['comment']}; font-size: 12px; margin-top: 10px;")
        layout.addWidget(self.status)

    def _check_reg(self, path):
        try:
            winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, path)
            return True
        except FileNotFoundError:
            return False

    def get_cute_term_path(self):
        # Look for cuteTerm.exe in the same directory as this exe
        app_dir = os.path.dirname(os.path.abspath(sys.executable))
        exe_path = os.path.join(app_dir, "cuteTerm.exe")
        if os.path.exists(exe_path):
            return exe_path
        return sys.executable # Fallback

    def apply_changes(self):
        exe_path = self.get_cute_term_path()
        try:
            if self.chk_context.isChecked():
                for loc in [r"Directory\Background\shell\cuteTerm", r"Directory\shell\cuteTerm"]:
                    key = winreg.CreateKey(winreg.HKEY_CLASSES_ROOT, loc)
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "Open with cuteTerm")
                    winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, exe_path)
                    winreg.CloseKey(key)
                    key = winreg.CreateKey(winreg.HKEY_CLASSES_ROOT, loc + r"\command")
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{exe_path}" "%V"')
                    winreg.CloseKey(key)

            if self.chk_default.isChecked():
                key = winreg.CreateKey(winreg.HKEY_CLASSES_ROOT, r"Applications\cuteTerm.exe")
                winreg.SetValueEx(key, "FriendlyAppName", 0, winreg.REG_SZ, "cuteTerm")
                winreg.CloseKey(key)
                key = winreg.CreateKey(winreg.HKEY_CLASSES_ROOT, r"Applications\cuteTerm.exe\shell\open\command")
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{exe_path}" "%1"')
                winreg.CloseKey(key)
                
                for ext in [".txt", ".py", ".md", ".json", ".log"]:
                    key = winreg.CreateKey(winreg.HKEY_CLASSES_ROOT, ext + r"\OpenWithProgids")
                    winreg.SetValueEx(key, "cuteTerm_auto_file", 0, winreg.REG_NONE, b"")
                    winreg.CloseKey(key)

            ctypes.windll.user32.SendMessageW(0xFFFF, 0x001A, 0, 0)
            self.status.setStyleSheet(f"color: {self.colors['green']}; font-size: 12px; margin-top: 10px;")
            self.status.setText("✅ Successfully applied! Restart Explorer to see changes.")
        except Exception as e:
            self.status.setStyleSheet(f"color: {self.colors['red']}; font-size: 12px; margin-top: 10px;")
            self.status.setText(f"❌ Error: {str(e)}")

    def remove_changes(self):
        try:
            for path in [r"Directory\Background\shell\cuteTerm", r"Directory\shell\cuteTerm", r"Applications\cuteTerm.exe"]:
                try: winreg.DeleteKey(winreg.HKEY_CLASSES_ROOT, path)
                except: pass
            
            ctypes.windll.user32.SendMessageW(0xFFFF, 0x001A, 0, 0)
            self.chk_context.setChecked(False)
            self.chk_default.setChecked(False)
            self.status.setStyleSheet(f"color: {self.colors['green']}; font-size: 12px; margin-top: 10px;")
            self.status.setText("✅ Successfully removed all integrations.")
        except Exception as e:
            self.status.setStyleSheet(f"color: {self.colors['red']}; font-size: 12px; margin-top: 10px;")
            self.status.setText(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    
    # Icon
    app_dir = os.path.dirname(os.path.abspath(sys.executable))
    icon_path = os.path.join(app_dir, "cuteTerm.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = RegisterApp()
    window.show()
    sys.exit(app.exec_())