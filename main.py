import sys
import os
import re
import json
import ctypes
import ctypes.wintypes
import subprocess
from pathlib import Path
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QTextEdit, QLabel,
                             QPushButton, QDialog, QComboBox,
                             QSlider, QGroupBox, QTextBrowser, QTabBar, QStackedWidget, QLineEdit)
from PyQt5.QtCore import Qt, QProcess, QEvent
from PyQt5.QtGui import QFont, QColor, QPalette, QTextCursor, QIcon

# ============ Windows Constants for Native Resize ============
WM_NCHITTEST = 0x0084
HTLEFT = 10
HTRIGHT = 11
HTTOP = 12
HTTOPLEFT = 13
HTTOPRIGHT = 14
HTBOTTOM = 15
HTBOTTOMLEFT = 16
HTBOTTOMRIGHT = 17

# ============ Windows DWM Blur API ============
dwmapi = ctypes.WinDLL("dwmapi")

class MARGINS(ctypes.Structure):
    _fields_ = [("cxLeftWidth", ctypes.c_int), ("cxRightWidth", ctypes.c_int),
                ("cyTopHeight", ctypes.c_int), ("cyBottomHeight", ctypes.c_int)]

class ACCENT_POLICY(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_uint), ("AccentFlags", ctypes.c_uint),
                ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_uint)]

class WINCOMPATTRDATA(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.POINTER(ACCENT_POLICY)),
                ("SizeOfData", ctypes.c_size_t)]

def enable_acrylic_blur(hwnd, opacity=204):
    try:
        accent = ACCENT_POLICY()
        accent.AccentState = 4
        accent.GradientColor = (opacity << 24) | 0x282a36
        accent.AccentFlags = 2
        data = WINCOMPATTRDATA()
        data.Attribute = 19
        data.Data = ctypes.pointer(accent)
        data.SizeOfData = ctypes.sizeof(accent)
        user32 = ctypes.WinDLL("user32")
        return user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data)) != 0
    except Exception: return False

def enable_dwm_blur(hwnd):
    try:
        margins = MARGINS(-1, -1, -1, -1)
        dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
        return True
    except Exception: return False


# ============ Settings Manager ============
class SettingsManager:
    def __init__(self):
        self.config_dir = Path.home() / ".cuteterm"
        self.config_dir.mkdir(exist_ok=True)
        self.config_file = self.config_dir / "settings.json"
        self.defaults = {"font_family": "Pyidaungsu", "font_size": 14, "color_scheme": "Dracula", "bg_opacity": 80}
        self.settings = self.load()

    def load(self):
        if self.config_file.exists():
            with open(self.config_file, "r", encoding="utf-8") as f: return {**self.defaults, **json.load(f)}
        return self.defaults.copy()

    def save(self):
        with open(self.config_file, "w", encoding="utf-8") as f: json.dump(self.settings, f, indent=2)

    def get(self, key): return self.settings.get(key, self.defaults[key])
    def set(self, key, value): self.settings[key] = value; self.save()


# ============ Color Schemes ============
COLOR_SCHEMES = {
    "Dracula": {"bg": "#282a36", "current_line": "#44475a", "fg": "#f8f8f2", "comment": "#6272a4", "cyan": "#8be9fd", "green": "#50fa7b", "orange": "#ffb86c", "pink": "#ff79c6", "purple": "#bd93f9", "red": "#ff5555", "yellow": "#f1fa8c"},
    "Monokai": {"bg": "#272822", "current_line": "#3e3d32", "fg": "#f8f8f2", "comment": "#75715e", "cyan": "#66d9ef", "green": "#a6e22e", "orange": "#fd971f", "pink": "#f92672", "purple": "#ae81ff", "red": "#f92672", "yellow": "#e6db74"},
    "Nord": {"bg": "#2e3440", "current_line": "#3b4252", "fg": "#eceff4", "comment": "#4c566a", "cyan": "#88c0d0", "green": "#a3be8c", "orange": "#d08770", "pink": "#b48ead", "purple": "#b48ead", "red": "#bf616a", "yellow": "#ebcb8b"},
    "One Dark": {"bg": "#282c34", "current_line": "#3e4451", "fg": "#abb2bf", "comment": "#5c6370", "cyan": "#56b6c2", "green": "#98c379", "orange": "#d19a66", "pink": "#c678dd", "purple": "#c678dd", "red": "#e06c75", "yellow": "#e5c07b"},
    "Solarized Dark": {"bg": "#002b36", "current_line": "#073642", "fg": "#839496", "comment": "#586e75", "cyan": "#2aa198", "green": "#859900", "orange": "#cb4b16", "pink": "#d33682", "purple": "#6c71c4", "red": "#dc322f", "yellow": "#b58900"},
}


# ============ Custom LineEdit ============
class TerminalLineEdit(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_term = parent

    def event(self, event):
        if event.type() == QEvent.KeyPress:
            modifiers = event.modifiers()
            key = event.key()

            if key == Qt.Key_Up:
                self.parent_term.navigate_history(-1)
                return True
            if key == Qt.Key_Down:
                self.parent_term.navigate_history(1)
                return True

            if key == Qt.Key_Tab:
                self.auto_complete()
                return True

            if modifiers == (Qt.ControlModifier | Qt.ShiftModifier) and key == Qt.Key_C:
                if self.parent_term.output.textCursor().hasSelection():
                    self.parent_term.output.copy()
                return True

            if modifiers == Qt.ControlModifier and key == Qt.Key_C:
                if self.parent_term.process_running:
                    self.parent_term.stop_process()
                return True

        return super().event(event)

    def auto_complete(self):
        text = self.text()
        cursor_pos = self.cursorPosition()
        text_before = text[:cursor_pos]
        parts = text_before.split(' ')
        current_word = parts[-1]
        
        if not current_word: return
            
        is_first_word = (len(parts) == 1)
        completions = []
        
        if is_first_word:
            commands = [
                "ls", "cd", "pwd", "echo", "cat", "rm", "cp", "mv", "mkdir", "touch", 
                "grep", "find", "which", "man", "clear", "cls", "exit", "settings", 
                "help", "python", "node", "git", "npm", "pip", "code", "explorer", "powershell",
                "Get-ChildItem", "Remove-Item", "Copy-Item", "New-Item"
            ]
            completions = [c for c in commands if c.lower().startswith(current_word.lower())]
        else:
            try:
                items = os.listdir(self.parent_term.current_dir)
                if not current_word.startswith('.'):
                    items = [i for i in items if not i.startswith('.')]
                completions = [i for i in items if i.lower().startswith(current_word.lower())]
            except Exception: pass
                
        if len(completions) == 1:
            new_word = completions[0]
            new_text = ' '.join(parts[:-1] + [new_word])
            if len(parts) > 1: new_text += ' '
            self.setText(new_text)
            self.setCursorPosition(len(new_text))
        elif len(completions) > 1:
            self.parent_term.append_html(f"<br><span style='color:{self.parent_term.dracula['comment']}'>{ '  '.join(completions) }</span><br>")


# ============ Bash/Zsh to PowerShell Translator ============
def translate_to_powershell(cmd):
    cmd = re.sub(r'\$([A-Za-z_][A-Za-z0-9_]*)', r'$env:\1', cmd)
    cmd = cmd.replace('$env:true', '$true').replace('$env:false', '$false')
    cmd = cmd.replace('$env:null', '$null').replace('$env:_', '$_')

    match = re.match(r'^([a-zA-Z0-9_\-\.]+)(.*)', cmd)
    if not match: return cmd

    base_cmd = match.group(1).lower()
    rest_of_cmd = match.group(2).strip()

    if base_cmd == 'ls':
        args = rest_of_cmd.split()
        force = False; detailed = False; path = None
        for arg in args:
            if arg.startswith('-'):
                if 'a' in arg: force = True
                if 'l' in arg: detailed = True
            else: path = arg
            
        ps_cmd = "Get-ChildItem"
        if force: ps_cmd += " -Force"
        if path: ps_cmd += f" -LiteralPath \"{path}\""
        if detailed: ps_cmd += " | Format-List Name, Length, LastWriteTime, Mode"
        return ps_cmd

    if base_cmd == 'touch': return f"New-Item -ItemType File -Path {rest_of_cmd} -Force"
    elif base_cmd == 'rm':
        flags = ""
        if '-rf' in rest_of_cmd: flags = "-Recurse -Force"; rest_of_cmd = rest_of_cmd.replace('-rf', '').strip()
        elif '-r' in rest_of_cmd: flags = "-Recurse"; rest_of_cmd = rest_of_cmd.replace('-r', '').strip()
        elif '-f' in rest_of_cmd: flags = "-Force"; rest_of_cmd = rest_of_cmd.replace('-f', '').strip()
        return f"Remove-Item {flags} {rest_of_cmd}".strip()
    elif base_cmd == 'cp':
        flags = "-Recurse" if '-r' in rest_of_cmd else ""
        rest_of_cmd = rest_of_cmd.replace('-r', '').strip() if '-r' in rest_of_cmd else rest_of_cmd
        return f"Copy-Item {flags} {rest_of_cmd}".strip()
    elif base_cmd == 'find':
        if '-name' in rest_of_cmd:
            parts = rest_of_cmd.split('-name')
            path = parts[0].strip() or '.'
            pattern = parts[1].strip() if len(parts) > 1 else '*'
            return f"Get-ChildItem -Path {path} -Recurse -Filter {pattern}"
        return f"Get-ChildItem -Recurse {rest_of_cmd}"
    elif base_cmd == 'which': return f"Get-Command {rest_of_cmd}"
    elif base_cmd == 'man': return f"Get-Help {rest_of_cmd}"
    return cmd


# ============ Terminal Widget ============
class TerminalWidget(QWidget):
    def __init__(self, colors, settings_manager, cwd, main_window, parent=None):
        super().__init__(parent)
        self.dracula = colors
        self.sm = settings_manager
        self.main_window = main_window
        self.current_dir = cwd
        self.process = QProcess()
        self.process_running = False
        self.history = []
        self.history_index = -1
        
        self._setup_ui()
        self._setup_process()
        self._show_welcome()

    def _setup_ui(self):
        c = self.dracula
        font_family = self.sm.get("font_family")
        font_size = self.sm.get("font_size")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet(f"""
            QTextEdit {{ background-color: transparent; color: {c['fg']}; border: none;
            font-family: '{font_family}', 'Cascadia Code', 'Consolas', monospace;
            font-size: {font_size}px; selection-background-color: {c['current_line']};
            selection-color: {c['fg']}; padding: 8px 12px; }}
            QScrollBar:vertical {{ background: {c['bg']}; width: 8px; border: none; }}
            QScrollBar::handle:vertical {{ background: {c['current_line']}; border-radius: 4px; min-height: 20px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        """)
        layout.addWidget(self.output)

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(12, 4, 12, 12)
        input_layout.setSpacing(6)

        self.prompt = QLabel()
        self.prompt.setStyleSheet(f"QLabel {{ color: {c['green']}; font-size: {font_size}px; font-weight: bold; background: transparent; border: none; font-family: '{font_family}', 'Cascadia Code', 'Consolas', monospace; }}")
        input_layout.addWidget(self.prompt)

        self.input_field = TerminalLineEdit(self)
        self.input_field.setStyleSheet(f"QLineEdit {{ background-color: transparent; color: {c['fg']}; border: none; font-family: '{font_family}', 'Cascadia Code', 'Consolas', monospace; font-size: {font_size}px; padding: 2px 0px; }} QLineEdit:focus {{ outline: none; }}")
        self.input_field.returnPressed.connect(self.run_command)
        input_layout.addWidget(self.input_field)
        layout.addLayout(input_layout)

    def _setup_process(self):
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.readyReadStandardError.connect(self.read_output)
        self.process.finished.connect(self.command_finished)

    def _show_welcome(self):
        c = self.dracula
        self.append_html(f"<span style='color:{c['purple']}'>Welcome to cuteTerm</span> - {self.sm.get('color_scheme')} Theme<br>")
        self.append_html(f"<span style='color:{c['cyan']}'>Engine: Bash-to-PowerShell Auto-Translator</span><br>")
        self.append_html(f"<span style='color:{c['comment']}'>Ctrl+T: New Tab | Ctrl+Shift+N: New Window | Ctrl+C: Stop | Tab: Auto-complete | ↑↓: History</span><br><br>")
        self.update_prompt()
        self.input_field.setFocus()

    def update_prompt(self):
        dir_name = os.path.basename(self.current_dir)
        if not dir_name: dir_name = "~"
        self.prompt.setText(f"{dir_name} ❯")

    def append_html(self, html_text):
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertHtml(html_text)
        self.output.setTextCursor(cursor)
        self.output.ensureCursorVisible()

    def navigate_history(self, direction):
        if not self.history: return
        new_index = self.history_index + direction
        if 0 <= new_index <= len(self.history):
            self.history_index = new_index
            if self.history_index < len(self.history):
                self.input_field.setText(self.history[self.history_index])
            else:
                self.input_field.clear()
            self.input_field.setCursorPosition(len(self.input_field.text()))

    def stop_process(self):
        if self.process_running:
            self.process.kill()
            self.process_running = False
            self.append_html("<span style='color:#ff5555'>^C</span><br>")
            self.input_field.setEnabled(True)
            self.input_field.setFocus()

    def run_command(self):
        cmd = self.input_field.text().strip()
        if not cmd: return

        if not self.history or self.history[-1] != cmd:
            self.history.append(cmd)
        self.history_index = len(self.history)

        c = self.dracula
        dir_name = os.path.basename(self.current_dir)
        if not dir_name: dir_name = "~"

        self.append_html(f"<span style='color:{c['green']}'>{dir_name} ❯</span> {cmd}<br>")
        self.input_field.clear()
        self.input_field.setEnabled(False)

        if cmd.lower() in ['cls', 'clear']:
            self.output.clear()
            self.input_field.setEnabled(True); self.input_field.setFocus()
            return
        if cmd.lower() == 'exit':
            if self.main_window: self.main_window.close_current_tab()
            return
        if cmd.lower() in ['settings', 'cuteterm -s', 'prefs', 'preferences']:
            if self.main_window: self.main_window.open_settings()
            self.input_field.setEnabled(True); self.input_field.setFocus()
            return
        if cmd.lower() == 'help':
            help_text = f"""
<span style='color:{c['cyan']}'>Available commands:</span><br>
&nbsp;&nbsp;<span style='color:{c['yellow']}'>ls, cat, rm, cp, mv, grep, pwd</span> (Unix aliases)<br>
&nbsp;&nbsp;<span style='color:{c['yellow']}'>rm -rf &lt;dir&gt;</span> -> Remove-Item -Recurse -Force<br>
&nbsp;&nbsp;<span style='color:{c['yellow']}'>touch &lt;file&gt;</span> -> New-Item -ItemType File<br>
&nbsp;&nbsp;<span style='color:{c['yellow']}'>$VAR</span> -> $env:VAR (Auto-translated)<br>
&nbsp;&nbsp;<span style='color:{c['yellow']}'>settings</span> -> Open Settings window<br>
&nbsp;&nbsp;<span style='color:{c['yellow']}'>exit</span> -> Close current tab<br><br>
<span style='color:{c['comment']}'>Shortcuts: Ctrl+T (New Tab) | Ctrl+Shift+N (New Window) | Ctrl+C (Stop) | Tab (Complete) | ↑↓ (History)</span><br><br>
"""
            self.append_html(help_text)
            self.input_field.setEnabled(True); self.input_field.setFocus()
            return

        if cmd.lower().startswith('cd '):
            path = cmd[3:].strip().strip('"')
            if os.path.isdir(path):
                os.chdir(path)
                self.current_dir = os.getcwd()
                self.update_prompt()
                if self.main_window:
                    index = self.main_window.stacked_widget.indexOf(self)
                    if index >= 0:
                        new_name = os.path.basename(self.current_dir) or "~"
                        self.main_window.tab_bar.setTabText(index, new_name)
            else:
                self.append_html(f"<span style='color:{c['red']}'>cd: no such file or directory: {path}</span><br>")
            self.input_field.setEnabled(True); self.input_field.setFocus()
            return

        ps_cmd = translate_to_powershell(cmd)
        self.process.setWorkingDirectory(self.current_dir)
        self.process.start('powershell.exe', ['-NoProfile', '-Command', ps_cmd])
        self.process_running = True

    def read_output(self):
        c = self.dracula
        data = self.process.readAllStandardOutput().data().decode('utf-8', errors='ignore')
        data = data.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        data = data.replace('\n', '<br>')
        self.append_html(data)

    def command_finished(self):
        self.process_running = False
        self.input_field.setEnabled(True)
        self.input_field.setFocus()

    def clear_screen(self):
        self.output.clear()

    def apply_theme(self, colors, settings_manager):
        self.dracula = colors
        self.sm = settings_manager
        c = colors
        font_family = settings_manager.get("font_family")
        font_size = settings_manager.get("font_size")

        self.output.setStyleSheet(f"""
            QTextEdit {{ background-color: transparent; color: {c['fg']}; border: none;
            font-family: '{font_family}', 'Cascadia Code', 'Consolas', monospace;
            font-size: {font_size}px; selection-background-color: {c['current_line']};
            selection-color: {c['fg']}; padding: 8px 12px; }}
            QScrollBar:vertical {{ background: {c['bg']}; width: 8px; border: none; }}
            QScrollBar::handle:vertical {{ background: {c['current_line']}; border-radius: 4px; min-height: 20px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        """)
        self.prompt.setStyleSheet(f"QLabel {{ color: {c['green']}; font-size: {font_size}px; font-weight: bold; background: transparent; border: none; font-family: '{font_family}', 'Cascadia Code', 'Consolas', monospace; }}")
        self.input_field.setStyleSheet(f"QLineEdit {{ background-color: transparent; color: {c['fg']}; border: none; font-family: '{font_family}', 'Cascadia Code', 'Consolas', monospace; font-size: {font_size}px; padding: 2px 0px; }} QLineEdit:focus {{ outline: none; }}")


# ============ Settings Window ============
class SettingsWindow(QDialog):
    def __init__(self, settings_manager, main_window):
        super().__init__()
        self.sm = settings_manager
        self.main = main_window
        self.setWindowTitle("cuteTerm Settings")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(650, 500)

        c = self.main.dracula
        self.container = QWidget()
        self.container.setStyleSheet(f"QWidget {{ background-color: {c['bg']}; border-radius: 12px; border: 1px solid {c['current_line']}; }}")
        layout = QVBoxLayout(self.container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title_bar = QWidget()
        title_bar.setFixedHeight(40)
        title_bar.setStyleSheet(f"QWidget {{ background-color: transparent; border: none; border-top-left-radius: 12px; border-top-right-radius: 12px; }}")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(15, 0, 15, 0)
        title_label = QLabel("⚙ Settings")
        title_label.setStyleSheet(f"QLabel {{ color: {c['fg']}; font-size: 14px; font-weight: bold; background: transparent; border: none; }}")
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(30, 30)
        close_btn.setStyleSheet(f"QPushButton {{ background-color: transparent; color: {c['red']}; border: none; border-radius: 15px; font-size: 14px; font-weight: bold; }} QPushButton:hover {{ background-color: {c['red']}; color: {c['fg']}; }}")
        close_btn.clicked.connect(self.close)
        title_layout.addWidget(close_btn)
        layout.addWidget(title_bar)

        from PyQt5.QtWidgets import QTabWidget
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"QTabWidget::pane {{ border: none; background-color: transparent; }} QTabBar::tab {{ background-color: transparent; color: {c['comment']}; padding: 10px 20px; border: none; border-bottom: 2px solid transparent; font-size: 13px; font-weight: 600; }} QTabBar::tab:selected {{ color: {c['purple']}; border-bottom: 2px solid {c['purple']}; }} QTabBar::tab:hover {{ color: {c['fg']}; }}")
        self.tabs.addTab(self._create_font_tab(), "Font")
        self.tabs.addTab(self._create_color_tab(), "Color Scheme")
        self.tabs.addTab(self._create_opacity_tab(), "Background")
        self.tabs.addTab(self._create_shortcuts_tab(), "Shortcuts")
        self.tabs.addTab(self._create_about_tab(), "About")
        layout.addWidget(self.tabs)

        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(15, 10, 15, 15)
        btn_layout.addStretch()
        reset_btn = QPushButton("Reset to Default")
        reset_btn.setStyleSheet(f"QPushButton {{ background-color: transparent; color: {c['comment']}; border: 1px solid {c['current_line']}; border-radius: 6px; padding: 8px 16px; font-size: 12px; }} QPushButton:hover {{ background-color: {c['current_line']}; color: {c['fg']}; }}")
        reset_btn.clicked.connect(self.reset_to_default)
        btn_layout.addWidget(reset_btn)
        apply_btn = QPushButton("Apply")
        apply_btn.setStyleSheet(f"QPushButton {{ background-color: {c['green']}; color: {c['bg']}; border: none; border-radius: 6px; padding: 8px 20px; font-size: 12px; font-weight: bold; }} QPushButton:hover {{ background-color: #7dffb0; }}")
        apply_btn.clicked.connect(self.apply_settings)
        btn_layout.addWidget(apply_btn)
        layout.addLayout(btn_layout)

        dlg_layout = QVBoxLayout(self)
        dlg_layout.setContentsMargins(0, 0, 0, 0)
        dlg_layout.addWidget(self.container)

    def _create_font_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        c = self.main.dracula
        family_group = QGroupBox("Font Family")
        family_group.setStyleSheet(f"QGroupBox {{ color: {c['fg']}; border: 1px solid {c['current_line']}; border-radius: 8px; margin-top: 10px; padding-top: 15px; font-weight: bold; }} QGroupBox::title {{ subcontrol-origin: margin; left: 15px; padding: 0 5px; }}")
        family_layout = QVBoxLayout(family_group)
        self.font_combo = QComboBox()
        self.font_combo.addItems(["Pyidaungsu", "Cascadia Code", "Fira Code", "Consolas", "JetBrains Mono", "Source Code Pro", "Segoe UI", "Courier New"])
        self.font_combo.setCurrentText(self.sm.get("font_family"))
        self.font_combo.setStyleSheet(f"QComboBox {{ background-color: {c['current_line']}; color: {c['fg']}; border: 1px solid {c['comment']}; border-radius: 6px; padding: 8px 12px; font-size: 13px; }} QComboBox::drop-down {{ border: none; width: 30px; }} QComboBox QAbstractItemView {{ background-color: {c['bg']}; color: {c['fg']}; selection-background-color: {c['purple']}; border: 1px solid {c['current_line']}; }}")
        family_layout.addWidget(self.font_combo)
        layout.addWidget(family_group)

        size_group = QGroupBox("Font Size")
        size_group.setStyleSheet(family_group.styleSheet())
        size_layout = QVBoxLayout(size_group)
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setMinimum(10)
        self.size_slider.setMaximum(24)
        self.size_slider.setValue(self.sm.get("font_size"))
        self.size_slider.setStyleSheet(f"QSlider::groove:horizontal {{ background: {c['current_line']}; height: 6px; border-radius: 3px; }} QSlider::handle:horizontal {{ background: {c['purple']}; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; }} QSlider::sub-page:horizontal {{ background: {c['purple']}; border-radius: 3px; }}")
        self.size_label = QLabel(f"{self.sm.get('font_size')}px")
        self.size_label.setStyleSheet(f"QLabel {{ color: {c['cyan']}; font-size: 14px; font-weight: bold; background: transparent; }}")
        self.size_slider.valueChanged.connect(lambda v: self.size_label.setText(f"{v}px"))
        size_layout.addWidget(self.size_slider)
        size_layout.addWidget(self.size_label, alignment=Qt.AlignCenter)
        layout.addWidget(size_group)
        layout.addStretch()
        return widget

    def _create_color_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        c = self.main.dracula
        color_group = QGroupBox("Color Scheme")
        color_group.setStyleSheet(f"QGroupBox {{ color: {c['fg']}; border: 1px solid {c['current_line']}; border-radius: 8px; margin-top: 10px; padding-top: 15px; font-weight: bold; }} QGroupBox::title {{ subcontrol-origin: margin; left: 15px; padding: 0 5px; }}")
        color_layout = QVBoxLayout(color_group)
        self.color_combo = QComboBox()
        self.color_combo.addItems(list(COLOR_SCHEMES.keys()))
        self.color_combo.setCurrentText(self.sm.get("color_scheme"))
        self.color_combo.setStyleSheet(f"QComboBox {{ background-color: {c['current_line']}; color: {c['fg']}; border: 1px solid {c['comment']}; border-radius: 6px; padding: 8px 12px; font-size: 13px; }} QComboBox::drop-down {{ border: none; width: 30px; }} QComboBox QAbstractItemView {{ background-color: {c['bg']}; color: {c['fg']}; selection-background-color: {c['purple']}; border: 1px solid {c['current_line']}; }}")
        color_layout.addWidget(self.color_combo)
        preview_label = QLabel("Preview:")
        preview_label.setStyleSheet(f"color: {c['comment']}; font-size: 12px; background: transparent;")
        color_layout.addWidget(preview_label)
        self.color_preview = QTextEdit()
        self.color_preview.setReadOnly(True)
        self.color_preview.setFixedHeight(120)
        color_layout.addWidget(self.color_preview)
        self._update_color_preview()
        self.color_combo.currentTextChanged.connect(self._update_color_preview)
        layout.addWidget(color_group)
        layout.addStretch()
        return widget

    def _update_color_preview(self):
        scheme_name = self.color_combo.currentText()
        scheme = COLOR_SCHEMES.get(scheme_name, COLOR_SCHEMES["Dracula"])
        self.color_preview.setStyleSheet(f"QTextEdit {{ background-color: {scheme['bg']}; color: {scheme['fg']}; border: 1px solid {scheme['current_line']}; border-radius: 6px; font-family: 'Consolas', monospace; font-size: 12px; padding: 8px; }}")
        self.color_preview.setHtml(f"<span style='color:{scheme['green']}'>user@cuteterm</span> <span style='color:{scheme['cyan']}'>~</span> ❯ <span style='color:{scheme['fg']}'>echo \"Hello\"</span><br><span style='color:{scheme['fg']}'>Hello</span><br><span style='color:{scheme['comment']}'># This is a comment</span><br><span style='color:{scheme['purple']}'>print</span>(<span style='color:{scheme['yellow']}'>\"cuteTerm\"</span>)")

    def _create_opacity_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        c = self.main.dracula
        opacity_group = QGroupBox("Background Opacity")
        opacity_group.setStyleSheet(f"QGroupBox {{ color: {c['fg']}; border: 1px solid {c['current_line']}; border-radius: 8px; margin-top: 10px; padding-top: 15px; font-weight: bold; }} QGroupBox::title {{ subcontrol-origin: margin; left: 15px; padding: 0 5px; }}")
        opacity_layout = QVBoxLayout(opacity_group)
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setMinimum(20)
        self.opacity_slider.setMaximum(100)
        self.opacity_slider.setValue(self.sm.get("bg_opacity"))
        self.opacity_slider.setStyleSheet(f"QSlider::groove:horizontal {{ background: {c['current_line']}; height: 6px; border-radius: 3px; }} QSlider::handle:horizontal {{ background: {c['cyan']}; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; }} QSlider::sub-page:horizontal {{ background: {c['cyan']}; border-radius: 3px; }}")
        self.opacity_label = QLabel(f"{self.sm.get('bg_opacity')}%")
        self.opacity_label.setStyleSheet(f"QLabel {{ color: {c['green']}; font-size: 14px; font-weight: bold; background: transparent; }}")
        self.opacity_slider.valueChanged.connect(lambda v: self.opacity_label.setText(f"{v}%"))
        opacity_layout.addWidget(self.opacity_slider)
        opacity_layout.addWidget(self.opacity_label, alignment=Qt.AlignCenter)
        info_label = QLabel("💡 Lower opacity = more transparent (blur effect visible)")
        info_label.setStyleSheet(f"color: {c['comment']}; font-size: 11px; background: transparent;")
        opacity_layout.addWidget(info_label, alignment=Qt.AlignCenter)
        layout.addWidget(opacity_group)
        layout.addStretch()
        return widget

    def _create_shortcuts_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        c = self.main.dracula
        shortcuts_group = QGroupBox("Keyboard Shortcuts")
        shortcuts_group.setStyleSheet(f"QGroupBox {{ color: {c['fg']}; border: 1px solid {c['current_line']}; border-radius: 8px; margin-top: 10px; padding-top: 15px; font-weight: bold; }} QGroupBox::title {{ subcontrol-origin: margin; left: 15px; padding: 0 5px; }}")
        shortcuts_layout = QVBoxLayout(shortcuts_group)
        shortcuts = [
            ("Ctrl + T", "New Tab"), ("Ctrl + Shift + N", "New Window"),
            ("Ctrl + W", "Close Current Tab"), ("Ctrl + L", "Clear Screen"),
            ("Ctrl + C", "Terminate/Stop running command"),
            ("Ctrl + Shift + C", "Copy selected text"),
            ("Tab", "Auto-complete command/path"),
            ("Up / Down Arrow", "Navigate Command History"),
            ("Enter", "Execute command"), ("settings", "Open Settings window"), ("exit", "Close current tab"),
        ]
        for key, desc in shortcuts:
            row = QHBoxLayout()
            key_label = QLabel(key)
            key_label.setStyleSheet(f"QLabel {{ background-color: {c['current_line']}; color: {c['cyan']}; border: 1px solid {c['comment']}; border-radius: 4px; padding: 4px 10px; font-family: 'Consolas', monospace; font-size: 12px; font-weight: bold; }}")
            key_label.setFixedWidth(180)
            row.addWidget(key_label)
            desc_label = QLabel(desc)
            desc_label.setStyleSheet(f"color: {c['fg']}; font-size: 12px; background: transparent;")
            row.addWidget(desc_label)
            row.addStretch()
            shortcuts_layout.addLayout(row)
        shortcuts_layout.addStretch()
        layout.addWidget(shortcuts_group)
        return widget

    def _create_about_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        c = self.main.dracula
        about_text = QTextBrowser()
        about_text.setOpenExternalLinks(False)
        about_text.setStyleSheet(f"QTextBrowser {{ background-color: {c['bg']}; color: {c['fg']}; border: 1px solid {c['current_line']}; border-radius: 8px; padding: 15px; font-size: 13px; line-height: 1.6; }} QTextBrowser a {{ color: {c['cyan']}; text-decoration: none; }} QTextBrowser a:hover {{ text-decoration: underline; }}")
        about_html = f"""
        <div style='text-align: center; margin-bottom: 20px;'>
            <h2 style='color: {c['purple']}; margin: 0;'>cuteTerm</h2>
            <p style='color: {c['comment']}; margin: 5px 0;'>Version 1.3.4</p>
            <p style='color: {c['comment']}; margin: 5px 0;'>by NMH DTP Studio</p>
        </div>
        <h3 style='color: {c['cyan']};'>✨ Features</h3>
        <ul>
            <li><b style='color: {c['green']};'>Inline Tabbed Interface</b><br><span style='color: {c['comment']};'>Tab များကို Title Bar ထဲတွင် Window Control Button များနှင့် တတန်းတည်း ပြသထားသည်</span></li>
            <li><b style='color: {c['green']};'>Bash-to-PowerShell Auto-Translator</b><br><span style='color: {c['comment']};'>Unix commands (ls, rm -rf, touch, grep) ကို Windows PowerShell အဖြစ် အလိုလျှောက် ပြောင်းလဲပေးသည်</span></li>
            <li><b style='color: {c['green']};'>Tab Auto-Complete & History</b><br><span style='color: {c['comment']};'>Tab နှိပ်၍ Command ဖြည့်စွက်နိုင်ပြီး ↑↓ Arrow ဖြင့် ယခင် Command များ ပြန်ခေါ်နိုင်သည်</span></li>
            <li><b style='color: {c['green']};'>Native Window Resize</b><br><span style='color: {c['comment']};'>Windows Native WM_NCHITTEST ကို သုံးထားသဖြင့် Frameless Window ဖြစ်သော်လည်း အနားသတ်များမှ ဆွဲ၍ Window အရွယ်အစား ပြောင်းလဲနိုင်သည်</span></li>
            <li><b style='color: {c['green']};'>Terminal Shortcuts</b><br><span style='color: {c['comment']};'>Ctrl+C (Stop), Ctrl+Shift+C (Copy), Ctrl+T (New Tab)</span></li>
            <li><b style='color: {c['green']};'>Multiple Color Schemes</b><br><span style='color: {c['comment']};'>Dracula, Monokai, Nord, One Dark, Solarized Dark themes များ ပါဝင်သည်</span></li>
            <li><b style='color: {c['green']};'>macOS-style Traffic Light Buttons</b><br><span style='color: {c['comment']};'>အနီ/အဝါ/အစိမ်း စက်ဝိုင်း ၃ လုံးဖြင့် window control</span></li>
            <li><b style='color: {c['green']};'>Acrylic Blur Effect</b><br><span style='color: {c['comment']};'>Windows 10/11 တွင် transparent blur background effect</span></li>
            <li><b style='color: {c['green']};'>Pyidaungsu Font Support</b><br><span style='color: {c['comment']};'>မြန်မာစာအတွက် Pyidaungsu font ကို default အဖြစ် သုံးထားသည်</span></li>
        </ul>
        <div style='margin-top: 20px; padding-top: 15px; border-top: 1px solid {c['current_line']}; text-align: center;'>
            <p style='color: {c['fg']}; font-size: 12px; margin-bottom: 5px;'><b>Developed by</b> Tsan Aung</p>
            <p style='color: {c['comment']}; font-size: 11px; margin-bottom: 15px;'>AI Assistance by Qwen</p>
            <p style='color: {c['comment']}; font-size: 11px;'>Made with ❤ in Myanmar 🇲🇲</p>
        </div>
        """
        about_text.setHtml(about_html)
        layout.addWidget(about_text)
        return widget

    def apply_settings(self):
        self.sm.set("font_family", self.font_combo.currentText())
        self.sm.set("font_size", self.size_slider.value())
        self.sm.set("color_scheme", self.color_combo.currentText())
        self.sm.set("bg_opacity", self.opacity_slider.value())
        self.main.apply_settings()
        self.close()

    def reset_to_default(self):
        self.font_combo.setCurrentText("Pyidaungsu")
        self.size_slider.setValue(14)
        self.color_combo.setCurrentText("Dracula")
        self.opacity_slider.setValue(80)


# ============ Main Terminal Window ============
class CuteTerm(QMainWindow):
    MAX_TABS = 10

    def __init__(self):
        super().__init__()
        self.setWindowTitle("cuteTerm")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(900, 580)

        self.sm = SettingsManager()
        self.dracula = COLOR_SCHEMES[self.sm.get("color_scheme")]
        self.current_dir = os.getcwd()
        self.drag_pos = None

        self._setup_ui()
        self.new_tab()

    def _setup_ui(self):
        c = self.dracula

        self.main_widget = QWidget()
        self._update_main_widget_style()
        self.setCentralWidget(self.main_widget)

        layout = QVBoxLayout(self.main_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.title_bar = QWidget()
        self.title_bar.setFixedHeight(38)
        self.title_bar.setStyleSheet(f"QWidget {{ background-color: transparent; border: none; border-top-left-radius: 10px; border-top-right-radius: 10px; }}")
        title_layout = QHBoxLayout(self.title_bar)
        title_layout.setContentsMargins(12, 0, 8, 0)
        title_layout.setSpacing(10)

        btn_size = 14
        btn_style_base = f"QPushButton {{ border: none; border-radius: {btn_size // 2}px; width: {btn_size}px; height: {btn_size}px; min-width: {btn_size}px; min-height: {btn_size}px; max-width: {btn_size}px; max-height: {btn_size}px; }}"
        
        self.btn_close = QPushButton()
        self.btn_close.setStyleSheet(btn_style_base + f"QPushButton {{ background-color: {c['red']}; }} QPushButton:hover {{ background-color: #ff6e6e; }}")
        self.btn_close.setToolTip("Close")
        self.btn_min = QPushButton()
        self.btn_min.setStyleSheet(btn_style_base + f"QPushButton {{ background-color: {c['yellow']}; }} QPushButton:hover {{ background-color: #ffff99; }}")
        self.btn_min.setToolTip("Minimize")
        self.btn_max = QPushButton()
        self.btn_max.setStyleSheet(btn_style_base + f"QPushButton {{ background-color: {c['green']}; }} QPushButton:hover {{ background-color: #7dffb0; }}")
        self.btn_max.setToolTip("Maximize")

        self.btn_close.clicked.connect(self.close)
        self.btn_min.clicked.connect(self.showMinimized)
        self.btn_max.clicked.connect(self.toggle_maximize)

        title_layout.addWidget(self.btn_close)
        title_layout.addWidget(self.btn_min)
        title_layout.addWidget(self.btn_max)

        self.tab_bar = QTabBar()
        self.tab_bar.setTabsClosable(True)
        self.tab_bar.setMovable(True)
        self.tab_bar.setExpanding(False)
        self.tab_bar.tabCloseRequested.connect(self.close_tab_at)
        self.tab_bar.currentChanged.connect(self.on_tab_changed)
        self.tab_bar.setStyleSheet(f"""
            QTabBar {{ background-color: transparent; border: none; }}
            QTabBar::tab {{ background-color: transparent; color: {c['comment']}; padding: 0 16px; height: 38px; border: none; border-bottom: 2px solid transparent; font-size: 12px; font-weight: 600; margin-right: 4px; }}
            QTabBar::tab:selected {{ color: {c['purple']}; border-bottom: 2px solid {c['purple']}; }}
            QTabBar::tab:hover {{ color: {c['fg']}; background-color: {c['current_line']}; }}
            QTabBar::close-button {{ padding: 2px; border-radius: 2px; margin-left: 8px; subcontrol-position: right; }}
            QTabBar::close-button:hover {{ background-color: {c['red']}; }}
        """)
        title_layout.addWidget(self.tab_bar)
        title_layout.addStretch()

        self.add_tab_btn = QPushButton("+")
        self.add_tab_btn.setFixedSize(28, 22)
        self.add_tab_btn.setStyleSheet(f"QPushButton {{ background-color: transparent; color: {c['green']}; border: 1px solid {c['current_line']}; border-radius: 4px; font-size: 14px; font-weight: bold; }} QPushButton:hover {{ background-color: {c['green']}; color: {c['bg']}; }}")
        self.add_tab_btn.clicked.connect(self.new_tab)
        title_layout.addWidget(self.add_tab_btn)

        layout.addWidget(self.title_bar)

        self.stacked_widget = QStackedWidget()
        self.stacked_widget.setStyleSheet("QStackedWidget { background-color: transparent; border: none; }")
        layout.addWidget(self.stacked_widget)

    def _update_main_widget_style(self):
        c = self.dracula
        opacity = self.sm.get("bg_opacity")
        bg_alpha = f"rgba(40, 42, 54, {opacity / 100})"
        self.main_widget.setStyleSheet(f"QWidget {{ background-color: {bg_alpha}; border-radius: 10px; border: 1px solid {c['current_line']}; }}")

    # ============ Native Window Resize (WM_NCHITTEST) ============
    def nativeEvent(self, eventType, message):
        if eventType == "windows_generic_MSG":
            msg = ctypes.wintypes.MSG.from_address(message.__int__())
            if msg.message == WM_NCHITTEST:
                # Calculate cursor position relative to the window
                x = (msg.lParam & 0xFFFF) - self.frameGeometry().x()
                y = ((msg.lParam >> 16) & 0xFFFF) - self.frameGeometry().y()
                w = self.width()
                h = self.height()
                m = 5  # Resize margin (5px)

                if self.isMaximized():
                    return False, 0

                # Check corners
                if x < m and y < m: return True, HTTOPLEFT
                if x > w - m and y < m: return True, HTTOPRIGHT
                if x < m and y > h - m: return True, HTBOTTOMLEFT
                if x > w - m and y > h - m: return True, HTBOTTOMRIGHT
                
                # Check edges
                if x < m: return True, HTLEFT
                if x > w - m: return True, HTRIGHT
                if y < m: return True, HTTOP
                if y > h - m: return True, HTBOTTOM

        return super().nativeEvent(eventType, message)

    def new_tab(self):
        if self.tab_bar.count() >= self.MAX_TABS:
            current = self.current_terminal()
            if current: current.append_html(f"<span style='color:{self.dracula['red']}'>Maximum {self.MAX_TABS} tabs allowed.</span><br>")
            return

        terminal = TerminalWidget(self.dracula, self.sm, self.current_dir, self)
        index = self.tab_bar.addTab("Tab")
        self.stacked_widget.addWidget(terminal)
        self.tab_bar.setCurrentIndex(index)
        terminal.input_field.setFocus()

    def close_tab_at(self, index):
        if self.tab_bar.count() > 1:
            widget = self.stacked_widget.widget(index)
            self.stacked_widget.removeWidget(widget)
            self.tab_bar.removeTab(index)
        else: self.close()

    def close_current_tab(self):
        index = self.tab_bar.currentIndex()
        if index >= 0: self.close_tab_at(index)

    def on_tab_changed(self, index):
        if index >= 0:
            self.stacked_widget.setCurrentIndex(index)
            terminal = self.stacked_widget.widget(index)
            if terminal: terminal.input_field.setFocus()

    def current_terminal(self):
        index = self.tab_bar.currentIndex()
        if index >= 0: return self.stacked_widget.widget(index)
        return None

    def clear_current_tab(self):
        terminal = self.current_terminal()
        if terminal: terminal.clear_screen()

    def new_window(self):
        if getattr(sys, 'frozen', False): subprocess.Popen([sys.executable])
        else: subprocess.Popen([sys.executable, os.path.abspath(__file__)])

    def open_settings(self):
        settings_window = SettingsWindow(self.sm, self)
        settings_window.exec_()
        terminal = self.current_terminal()
        if terminal: terminal.input_field.setFocus()

    def apply_settings(self):
        self.dracula = COLOR_SCHEMES[self.sm.get("color_scheme")]
        self._update_main_widget_style()

        c = self.dracula
        btn_size = 14
        btn_style_base = f"QPushButton {{ border: none; border-radius: {btn_size // 2}px; width: {btn_size}px; height: {btn_size}px; min-width: {btn_size}px; min-height: {btn_size}px; max-width: {btn_size}px; max-height: {btn_size}px; }}"
        self.btn_close.setStyleSheet(btn_style_base + f"QPushButton {{ background-color: {c['red']}; }} QPushButton:hover {{ background-color: #ff6e6e; }}")
        self.btn_min.setStyleSheet(btn_style_base + f"QPushButton {{ background-color: {c['yellow']}; }} QPushButton:hover {{ background-color: #ffff99; }}")
        self.btn_max.setStyleSheet(btn_style_base + f"QPushButton {{ background-color: {c['green']}; }} QPushButton:hover {{ background-color: #7dffb0; }}")

        self.tab_bar.setStyleSheet(f"""
            QTabBar {{ background-color: transparent; border: none; }}
            QTabBar::tab {{ background-color: transparent; color: {c['comment']}; padding: 0 16px; height: 38px; border: none; border-bottom: 2px solid transparent; font-size: 12px; font-weight: 600; margin-right: 4px; }}
            QTabBar::tab:selected {{ color: {c['purple']}; border-bottom: 2px solid {c['purple']}; }}
            QTabBar::tab:hover {{ color: {c['fg']}; background-color: {c['current_line']}; }}
            QTabBar::close-button {{ padding: 2px; border-radius: 2px; margin-left: 8px; subcontrol-position: right; }}
            QTabBar::close-button:hover {{ background-color: {c['red']}; }}
        """)

        self.add_tab_btn.setStyleSheet(f"QPushButton {{ background-color: transparent; color: {c['green']}; border: 1px solid {c['current_line']}; border-radius: 4px; font-size: 14px; font-weight: bold; }} QPushButton:hover {{ background-color: {c['green']}; color: {c['bg']}; }}")

        for i in range(self.tab_bar.count()):
            terminal = self.stacked_widget.widget(i)
            if terminal: terminal.apply_theme(self.dracula, self.sm)

        hwnd = int(self.winId())
        opacity_hex = int(self.sm.get("bg_opacity") * 2.55)
        enable_acrylic_blur(hwnd, opacity_hex)

    def showEvent(self, event):
        super().showEvent(event)
        hwnd = int(self.winId())
        opacity_hex = int(self.sm.get("bg_opacity") * 2.55)
        if not enable_acrylic_blur(hwnd, opacity_hex): enable_dwm_blur(hwnd)

    def keyPressEvent(self, event):
        modifiers = event.modifiers()
        key = event.key()

        if modifiers == (Qt.ControlModifier | Qt.ShiftModifier):
            if key == Qt.Key_N: self.new_window(); return
        elif modifiers == Qt.ControlModifier:
            if key == Qt.Key_T: self.new_tab(); return
            elif key == Qt.Key_W: self.close_current_tab(); return
            elif key == Qt.Key_L: self.clear_current_tab(); return

        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.title_bar.geometry().contains(event.pos()):
                if not self.tab_bar.geometry().contains(self.title_bar.mapFrom(self, event.pos())):
                    self.drag_pos = event.globalPos() - self.frameGeometry().topLeft()
                    event.accept()
                else: 
                    self.drag_pos = None
            else:
                terminal = self.current_terminal()
                if terminal: terminal.input_field.setFocus()
                self.drag_pos = None

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self.drag_pos is not None:
            self.move(event.globalPos() - self.drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.drag_pos = None

    def toggle_maximize(self):
        if self.isMaximized(): self.showNormal()
        else: self.showMaximized()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    if getattr(sys, 'frozen', False):
        app.setWindowIcon(QIcon(sys.executable))
    else:
        if os.path.exists("cuteTerm.ico"):
            app.setWindowIcon(QIcon("cuteTerm.ico"))

    font = QFont("Pyidaungsu", 10)
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#282a36"))
    palette.setColor(QPalette.WindowText, QColor("#f8f8f2"))
    app.setPalette(palette)

    window = CuteTerm()
    window.show()
    sys.exit(app.exec_())
