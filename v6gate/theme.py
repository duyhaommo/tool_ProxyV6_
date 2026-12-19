"""Bang mau (sang/toi) va stylesheet (QSS) cho giao dien."""
from pathlib import Path

LIGHT = {
    # Nen trang, diem nhan cam
    "canvas": "#F6F6F7", "surface": "#FFFFFF", "sidebar": "#FAFAFB",
    "ink": "#FFFFFF", "ink_text": "#1F1F24", "ink_muted": "#6E6E78", "ink_line": "#E4E4E9",
    "text": "#1F1F24", "muted": "#6E6E78", "faint": "#A9A9B3", "line": "#E8E8EC",
    "accent": "#F26B1D", "accent_hover": "#D85A0F", "accent_soft": "#FFF1E7",
    "brand": "#F26B1D",
    "danger": "#C0362C", "danger_soft": "#FDECEA",
    "sel": "#FFF3EA", "hover": "#F4F4F6",
    "ok_fg": "#146C43", "ok_bg": "#DCF2E5",
    "off_fg": "#55555F", "off_bg": "#EFEFF2",
    "warn_fg": "#8A6100", "warn_bg": "#FFF5D1",       # vang ho phach: khong lan voi cam thuong hieu
    "bad_fg": "#B42318", "bad_bg": "#FDE3E0",
    "busy_fg": "#1D4ED8", "busy_bg": "#E8EFFE",
    "dot_ok": "#1F9D57", "dot_off": "#B4B4BE", "dot_warn": "#D9A400", "dot_busy": "#2563EB",
    "v6_prefix": "#B0B0BA", "v6_suffix": "#1F1F24",
    "tip_bg": "#1F1F24", "tip_text": "#FFFFFF",
    "rail_top": "#FF8A3D", "rail_bottom": "#E2560B", "alt": "#FAFAFB", "main": "#F6F6F7",
}

DARK = {
    "canvas": "#111216", "surface": "#18191E", "sidebar": "#15161A",
    "ink": "#0D0E11", "ink_text": "#EDEDF0", "ink_muted": "#8A8A95", "ink_line": "#2A2B32",
    "text": "#E8E8EC", "muted": "#9C9CA7", "faint": "#5F5F6A", "line": "#2A2B32",
    "accent": "#FF8A3D", "accent_hover": "#FFA466", "accent_soft": "#3A2416",
    "brand": "#FF8A3D",
    "danger": "#F0776B", "danger_soft": "#3A1F1E",
    "sel": "#33221A", "hover": "#202128",
    "ok_fg": "#72D49E", "ok_bg": "#15301F",
    "off_fg": "#A9A9B3", "off_bg": "#24252C",
    "warn_fg": "#F2C94C", "warn_bg": "#382F12",
    "bad_fg": "#F49C93", "bad_bg": "#3B1D1B",
    "busy_fg": "#8FB3F5", "busy_bg": "#1C2A45",
    "dot_ok": "#3CC47A", "dot_off": "#5E5E69", "dot_warn": "#E8B730", "dot_busy": "#5B8DEF",
    "v6_prefix": "#62626D", "v6_suffix": "#E8E8EC",
    "tip_bg": "#EDEDF0", "tip_text": "#111216",
    "rail_top": "#D9661C", "rail_bottom": "#8F3B08", "alt": "#1C1D22", "main": "#111216",
}

THEMES = {"light": LIGHT, "dark": DARK}
MONO = '"Cascadia Mono", "Consolas", "Courier New"'
# Thu muc chua mui ten SVG (dung "/" de Qt doc duoc tren Windows)
from v6gate.settings import ROOT as _ROOT
ARROWS = (_ROOT / "v6gate" / "icons").as_posix()


def qss(t: dict) -> str:
    return f"""
QMainWindow, QFrame#root {{ background: {t['canvas']}; }}
QToolTip {{ background: {t['tip_bg']}; color: {t['tip_text']}; border: none; padding: 6px 8px; }}

/* ---------- thanh cam ben trai ---------- */
QFrame#rail {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t['rail_top']}, stop:1 {t['rail_bottom']}); }}
QPushButton#railBtn {{ background: transparent; border: none; border-radius: 10px; padding: 0; }}
QPushButton#railBtn:hover {{ background: rgba(255,255,255,0.18); }}
QPushButton#railBtn:checked {{ background: rgba(255,255,255,0.26); }}
QPushButton#railBtn:disabled {{ background: transparent; }}

QLabel#appName {{ color: {t['text']}; font-size: 14px; font-weight: 700; }}
QLabel#credit {{ color: {t['brand']}; font-size: 11px; font-weight: 600; }}
QFrame#mainArea {{ background: {t['main']}; }}
QFrame#prefixChip {{ background: {t['surface']}; border: 1px solid {t['line']}; border-radius: 13px; }}
QLabel#netDot {{ background: {t['dot_off']}; border-radius: 4px; }}
QLabel#netDot[ok="true"] {{ background: {t['dot_ok']}; }}
QLabel#prefixValue {{ color: {t['text']}; font-family: {MONO}; font-size: 12px; font-weight: 600; }}
QLabel#envText {{ color: {t['muted']}; }}
QLabel#adminPill {{ border-radius: 10px; padding: 2px 10px; font-weight: 600;
                    background: {t['warn_bg']}; color: {t['warn_fg']}; }}
QLabel#adminPill[ok="true"] {{ background: {t['accent_soft']}; color: {t['accent']}; }}

QLabel#banner {{ padding: 5px 14px; }}
QLabel#banner[kind="err"] {{ background: {t['bad_bg']}; color: {t['bad_fg']}; }}
QLabel#banner[kind="warn"] {{ background: {t['warn_bg']}; color: {t['warn_fg']}; }}

/* ---------- cot nhom ---------- */
QFrame#sidebar {{ background: {t['sidebar']}; border-right: 1px solid {t['line']}; }}
QLabel#sideTitle {{ color: {t['text']}; font-size: 12px; font-weight: 600; }}
QLabel#sideSummary {{ color: {t['muted']}; padding: 0 16px; }}
QPushButton#createBtn {{ padding: 6px 10px; font-weight: 600; }}
QListWidget#groupList {{ background: transparent; border: none; outline: none; }}

/* ---------- chi tiet ---------- */
QFrame#detail, QFrame#emptyPage {{ background: {t['main']}; }}
QFrame#hero {{ background: {t['surface']}; border: 1px solid {t['line']}; border-radius: 12px; }}
QLabel#groupTitle {{ color: {t['text']}; font-size: 18px; font-weight: 700; }}
QLabel#meta {{ color: {t['muted']}; }}
QLabel#stats {{ color: {t['text']}; }}
QPushButton#bigBtn {{ padding: 8px 16px; font-size: 13px; font-weight: 700; border-radius: 8px; }}
QPushButton#iconBtn, QPushButton#iconBtnDanger {{ padding: 4px 8px; min-width: 18px; }}
QPushButton#iconBtnDanger {{ border-color: {t['danger']}; }}
QPushButton[kind="accentOutline"] {{ color: {t['accent']}; border-color: {t['accent']}; font-weight: 600; }}
QPushButton[kind="accentOutline"]:hover {{ background: {t['accent_soft']}; }}
QFrame#segment {{ background: {t['surface']}; border: 1px solid {t['line']}; border-radius: 9px; }}
QFrame#tableCard {{ background: {t['surface']}; border: 1px solid {t['line']}; border-radius: 10px; }}
QLabel#mergeWarn {{ background: {t['warn_bg']}; color: {t['warn_fg']}; border-radius: 6px; padding: 6px 10px; }}
QLabel#mergeSummary {{ color: {t['text']}; font-weight: 600; padding-top: 4px; }}
QPlainTextEdit#pasteBox {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['line']};
                           border-radius: 5px; font-family: {MONO}; font-size: 11px; }}
QFrame#footer QLabel#footerDot {{ background: {t['dot_ok']}; border-radius: 3px; }}
QLabel#pcount {{ color: {t['muted']}; }}
QLabel#emptyTitle {{ color: {t['text']}; font-size: 16px; font-weight: 600; }}
QLabel#emptyText {{ color: {t['muted']}; }}
QLabel#statePill {{ border-radius: 9px; padding: 1px 8px; font-weight: 600; }}
QLabel#statePill[state="ok"] {{ background: {t['ok_bg']}; color: {t['ok_fg']}; }}
QLabel#statePill[state="off"] {{ background: {t['off_bg']}; color: {t['off_fg']}; }}
QLabel#statePill[state="warn"] {{ background: {t['warn_bg']}; color: {t['warn_fg']}; }}
QLabel#statePill[state="busy"] {{ background: {t['busy_bg']}; color: {t['busy_fg']}; }}

/* ---------- nut ---------- */
QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['line']};
               border-radius: 5px; padding: 4px 10px; }}
QPushButton:hover {{ background: {t['hover']}; }}
QPushButton:disabled {{ color: {t['faint']}; background: {t['surface']}; border-color: {t['line']}; }}
QPushButton[kind="primary"] {{ background: {t['accent']}; color: #FFFFFF; border: 1px solid {t['accent']}; }}
QPushButton[kind="primary"]:hover {{ background: {t['accent_hover']}; border-color: {t['accent_hover']}; }}
QPushButton[kind="primary"]:disabled {{ background: {t['accent_soft']}; color: {t['faint']};
                                        border-color: {t['accent_soft']}; }}
QPushButton[kind="danger"] {{ color: {t['danger']}; }}
QPushButton[kind="danger"]:hover {{ background: {t['danger_soft']}; border-color: {t['danger']}; }}
QPushButton[kind="danger"]:disabled {{ color: {t['faint']}; background: {t['surface']}; border-color: {t['line']}; }}
QPushButton[kind="chip"] {{ border: none; border-radius: 7px; padding: 4px 12px; color: {t['muted']};
                           background: transparent; }}
QPushButton[kind="chip"]:hover {{ color: {t['text']}; }}
QPushButton[kind="chip"]:checked {{ background: {t['accent']}; color: #FFFFFF; }}

/* ---------- bang proxy ---------- */
QTableWidget {{ background: {t['surface']}; alternate-background-color: {t['alt']}; border: none;
                border-radius: 10px; color: {t['text']}; outline: none; }}
QTableWidget::item {{ border: none; padding-left: 8px; }}
QTableWidget::item:selected {{ background: {t['sel']}; color: {t['text']}; }}
QHeaderView::section {{ background: {t['surface']}; color: {t['muted']}; border: none;
                        border-bottom: 1px solid {t['line']}; padding: 7px 8px; font-weight: 600; }}
QTableCornerButton::section {{ background: {t['surface']}; border: none; }}

/* ---------- nhat ky + chan trang ---------- */
QFrame#logBox {{ background: {t['surface']}; border-top: 1px solid {t['line']}; }}
QPlainTextEdit#log {{ background: {t['surface']}; color: {t['muted']}; border: none;
                      font-family: {MONO}; font-size: 11px; padding: 2px 8px; }}
QFrame#footer {{ background: {t['surface']}; border-top: 1px solid {t['line']}; }}
QLabel#footerText {{ color: {t['muted']}; }}
QLabel#footerCredit {{ color: {t['brand']}; font-weight: 600; padding-left: 8px; }}
QPushButton#logToggle {{ border: none; background: transparent; color: {t['muted']}; padding: 2px 6px; }}
QPushButton#logToggle:hover {{ color: {t['text']}; }}
QSplitter::handle {{ background: {t['line']}; }}

/* ---------- toast ---------- */
QLabel#toast {{ border-radius: 7px; padding: 8px 14px; font-weight: 600; }}
QLabel#toast[kind="ok"] {{ background: {t['tip_bg']}; color: {t['tip_text']}; border-left: 4px solid {t['accent']}; }}
QLabel#toast[kind="warn"] {{ background: {t['warn_bg']}; color: {t['warn_fg']}; border: 1px solid {t['warn_fg']}; }}

/* ---------- menu, hop thoai, o nhap ---------- */
QMenu {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['line']}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {t['sel']}; }}
QMenu::item:disabled {{ color: {t['faint']}; }}
QMenu::separator {{ height: 1px; background: {t['line']}; margin: 4px 6px; }}
QDialog, QMessageBox {{ background: {t['surface']}; }}
QDialog QLabel, QMessageBox QLabel {{ color: {t['text']}; }}
QLabel#dlgTitle {{ font-size: 15px; font-weight: 600; }}
QLabel#dlgSection {{ color: {t['muted']}; font-weight: 600; padding-top: 6px; }}
QLabel#hint {{ color: {t['muted']}; }}
QLineEdit, QSpinBox, QComboBox {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['line']};
                                  border-radius: 5px; padding: 3px 6px; min-height: 18px; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {t['accent']}; }}
QSpinBox {{ padding-right: 2px; }}
QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: padding; width: 18px;
                                              border: none; border-left: 1px solid {t['line']};
                                              background: transparent; }}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {t['accent_soft']}; }}
QSpinBox::up-arrow {{ image: url({ARROWS}/up.svg); width: 8px; height: 8px; }}
QSpinBox::down-arrow {{ image: url({ARROWS}/down.svg); width: 8px; height: 8px; }}
QComboBox {{ padding-right: 22px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 20px; border: none; }}
QComboBox::down-arrow {{ image: url({ARROWS}/down.svg); width: 8px; height: 8px; }}
QComboBox QAbstractItemView {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['line']};
                               selection-background-color: {t['sel']}; selection-color: {t['text']}; }}
QCheckBox {{ color: {t['text']}; }}
QListWidget#settingsList {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['line']};
                            border-radius: 6px; padding: 4px; outline: none; }}
QListWidget#settingsList::item {{ padding: 4px 4px; }}
QListWidget#settingsList:disabled {{ color: {t['faint']}; }}

/* ---------- thanh cuon ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['line']}; border-radius: 3px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['line']}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""
