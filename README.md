# PhantomScript

![Screenshot 1](https://i.imgur.com/ZGxVHxH.png)
![Screenshot 2](https://i.imgur.com/brybocj.png)
![Screenshot 3](https://i.imgur.com/BTk8cVd.png)

PhantomScript is a transparent floating teleprompter overlay for Windows, built with Python 3.10+ and PyQt6.
It displays smooth scrolling text on top of all windows with a karaoke highlight effect while staying completely click-through (`WS_EX_TRANSPARENT`).

## Key Features
- **120 FPS Smooth Scrolling & Karaoke Effect** — native `QTextLayout` word wrapping, visible-line culling, and HiDPI LRU line caching for silky-smooth rendering.
- **Multi-Panel Support** — run multiple independent panels (e.g., original text + translation) with synchronized scrolling.
- **Reverse Scroll** — toggle scroll direction on the fly via button or hotkey.
- **Click-Through Overlay & Edit Mode** — easily drag, resize, and align panels in Edit Mode, then switch to transparent click-through Overlay Mode with one hotkey (`Ctrl+Shift+O`).
- **Layout-Independent Global Hotkeys** — keyboard (Win32 Virtual-Key codes work identically across EN/RU and other keyboard layouts) and mouse bindings (side buttons, middle click, scroll wheel) with Primary and Alternative slots.
- **Text Stroke & Styling** — customizable font, size, text/karaoke/stroke colors, stroke width (0–10 px), and text/background opacity.
- **Instant EN / RU Language Switch** — switch interface language live without restarting.
- **Auto-Save & Config Import/Export** — atomic JSON persistence with full config export/import.
- **Silent Startup** — hidden launch without console window flashing (standalone `.exe` or `Launch.vbs`).

## Download & Installation

### Option 1: Standalone Executable (Recommended)
1. Download `PhantomScript.exe` from the [Latest Release](https://github.com/Vadson159/PhantomScript/releases/latest).
2. Place it in any folder and run it — no Python installation required. Settings are automatically saved to `config.json` next to the `.exe`.

### Option 2: Run from Source
Requires **Python 3.10+** on Windows.
- Double-click `start.bat` (automatically creates `.venv`, installs dependencies from `requirements.txt`, and launches silently via `Launch.vbs`).
- On subsequent launches, you can run either `start.bat` or `Launch.vbs`.

## Default Hotkeys
| Action | Primary | Alternative |
|---|---|---|
| Play / Pause | `Space` | Middle Mouse |
| Speed Up | `Ctrl+Up` | Wheel Up |
| Speed Down | `Ctrl+Down` | Wheel Down |
| Nudge Up / Down | `Ctrl+Shift+Up` / `Ctrl+Shift+Down` | — |
| Toggle Edit / Overlay Mode | `Ctrl+Shift+O` | Mouse X1 |
| Paste Text from Clipboard | `Ctrl+Shift+V` | — |
| Reset Scroll | `Ctrl+Shift+R` | Mouse X2 |
| Reverse Scroll | *(unbound)* | — |

---

If you like this project, you can support me:
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-Support%20me-yellow?style=for-the-badge&logo=buy-me-a-coffee)](https://buymeacoffee.com/vadson)
