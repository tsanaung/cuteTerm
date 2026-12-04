# cuteTerm 🖥️

[![Version](https://img.shields.io/badge/version-1.3.2-blue)](https://github.com/tsanaung/cuteTerm/releases)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows_10_|_11-lightgrey)]()
[![Python](https://img.shields.io/badge/python-3.14+-yellow)]()
[![PyQt5](https://img.shields.io/badge/PyQt5-5.15+-orange)]()

> A modern, Cutefish OS-inspired terminal emulator for Windows with Bash-to-PowerShell auto-translation, Dracula theme, and macOS-style traffic light buttons.

---

## ✨ Features

- 🗂️ **Inline Tabbed Interface** — Tabs integrated directly into the title bar alongside window controls
- 🔄 **Bash/Zsh to PowerShell Translator** — Run Unix commands (`ls`, `rm -rf`, `touch`, `grep`, `cp`, `find`, `which`, `man`) natively on Windows
- 🎨 **5 Beautiful Color Schemes** — Dracula, Monokai, Nord, One Dark, Solarized Dark
- 💎 **Acrylic Blur Effect** — Transparent blur background on Windows 10/11 (adjustable opacity)
- 🍎 **macOS-Style Traffic Lights** — Red / Yellow / Green circular window controls
- 🇲🇲 **Pyidaungsu Font Support** — Default font optimized for Myanmar language users
- 📐 **Flat Typography Design** — No gradients, clean solid colors only
- ⚙️ **Customizable Settings** — Font, Color Scheme, Background Opacity
- 🧠 **Tab Auto-Complete** — Press `Tab` to auto-complete commands and file/folder paths
- 📄 **HTML Output Rendering** — Color-coded command output with proper formatting
- 📦 **Windows Installer** — Easy setup via Inno Setup (`.exe` installer included)

---

## 📸 Screenshots

 ![Welcome](screenshots/start.png) 

| Settings Window | About Tab |
|---|---|
| ![Settings](screenshots/settings.png) | ![About](screenshots/about.png) |

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl + T` | New Tab |
| `Ctrl + Shift + N` | New Window |
| `Ctrl + W` | Close Current Tab |
| `Ctrl + L` | Clear Screen |
| `Ctrl + C` | Stop / Terminate Running Command |
| `Ctrl + Shift + C` | Copy Selected Text |
| `Tab` | Auto-Complete Command / Path |
| `Enter` | Execute Command |
| `settings` | Open Settings Window |
| `exit` | Close Current Tab |

---

## 📥 Installation

### Option 1: Windows Installer (Recommended) ⭐

1. Go to the [Releases](https://github.com/yourusername/cuteTerm/releases) page
2. Download `cuteTerm_Setup_v1.3.2.exe`
3. Run the installer and follow the setup wizard
4. Launch `cuteTerm` from the Desktop shortcut or Start Menu

### Option 2: From Source

**Prerequisites:**
- Python 3.14+
- Git

```bash
# Clone the repository
git clone https://github.com/yourusername/cuteTerm.git
cd cuteTerm

# Install dependencies
pip install PyQt5 pyinstaller pywin32

# Run the application
python main.py
