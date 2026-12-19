"""V6Gate - giao dien PySide6 (Qt chinh hang, build .exe bang Nuitka on dinh).

Chay:  V6Gate.exe (ban build)  hoac  python app.py (ma nguon)
Moi thao tac nang (gan IPv6, chay 3proxy, check live) chay o luong nen de cua so khong bi treo.
"""
import ctypes
import ipaddress
import logging
import os
import sys
import time
import traceback
from datetime import datetime
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import (QObject, QPointF, QRectF, QRunnable, QSettings, QSize, Qt, QThreadPool,
                          QTimer, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QGuiApplication, QIcon, QPainter,
                         QPen, QPixmap)
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFormLayout,
    QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox, QSplitter,
    QStackedWidget, QStyle,
    QStyledItemDelegate, QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from v6gate import ipv6, settings
from v6gate.service import PROTOCOLS, V6Gate
from v6gate.theme import THEMES, qss

log = logging.getLogger("v6gate")
APP_NAME = "V6Gate"
APP_CREDIT = "Claude - Duyhaommo"   # ghi cong: tac gia cua tool
ROLE = Qt.ItemDataRole.UserRole
LEFT_V = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT_V = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

# trang thai 1 proxy -> nhom mau trong theme
PROXY_STATUS = {"alive": ("ok", "Sống"), "mismatch": ("warn", "Sai IP"),
                "dead": ("bad", "Chết"), "unknown": ("off", "Chưa kiểm tra")}


# ======================================================================
# Tien ich
# ======================================================================
def mono_font(size: float = 9.5) -> QFont:
    f = QFont()
    f.setFamilies(["Cascadia Mono", "Consolas", "Courier New"])
    f.setPointSizeF(size)
    return f


def split_v6(s: str) -> tuple[str, str]:
    """'2405:4802:1d5d:e5b0:8777:bdc1:7486:5316' -> ('2405:4802:1d5d:e5b0:', '8777:bdc1:7486:5316').
    Nua dau = dai /64 nha mang cap (so nha), nua sau = phan rieng tung proxy (so phong)."""
    try:
        h = [x.lstrip("0") or "0" for x in ipaddress.IPv6Address(s).exploded.split(":")]
    except ValueError:
        return "", s or ""
    return ":".join(h[:4]) + ":", ":".join(h[4:])


def make_logo(size: int, t: dict) -> QPixmap:
    """Logo: o vuong mau nhan, 1 nut goc toa ra 3 nut (1 dai -> nhieu dia chi)."""
    pm = QPixmap(size * 2, size * 2)      # ve gap doi de net tren man hinh do phan giai cao
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(t["accent"]))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.24, size * 0.24)
    root = QPointF(size * 0.5, size * 0.3)
    leaves = [QPointF(size * x, size * 0.72) for x in (0.24, 0.5, 0.76)]
    pen = QPen(QColor("#FFFFFF"))
    pen.setWidthF(max(1.2, size * 0.07))
    p.setPen(pen)
    for leaf in leaves:
        p.drawLine(root, leaf)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    r = size * 0.09
    for pt in [root] + leaves:
        p.drawEllipse(pt, r, r)
    p.end()
    return pm


def _time(ts) -> str:
    if not ts:
        return "–"
    d = datetime.fromtimestamp(ts)
    return d.strftime("%H:%M:%S") if d.date() == datetime.now().date() else d.strftime("%H:%M %d/%m")


# ======================================================================
# Icon net (SVG tu ve), to mau theo theme
# ======================================================================
_ICON_SVG = {
    "layers": '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/>',
    "list": '<path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="8" stroke-dasharray="3 2.3"/>',
    "moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "pulse": '<path d="M3 12h4l3 7 4-14 3 7h4"/>',
    "power": '<path d="M12 3v9M6.4 6.4a8 8 0 1 0 11.2 0"/>',
    "copy": '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    "merge": '<path d="M6 3v6a6 6 0 0 0 6 6h0a6 6 0 0 0 6-6V3"/><path d="M12 15v6"/><path d="M9 18l3 3 3-3"/>',
}


def make_icon(name: str, color: str, size: int = 20) -> QIcon:
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" '
           f'stroke-linejoin="round">{_ICON_SVG[name]}</svg>')
    pm = QPixmap()
    pm.loadFromData(svg.encode("utf-8"), "SVG")
    return QIcon(pm)


def make_rail_logo(size: int, t: dict) -> QPixmap:
    """Logo tren thanh cam: o vuong trang, hinh 1 nut toa 3 nut mau cam."""
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.26, size * 0.26)
    root = QPointF(size * 0.5, size * 0.3)
    leaves = [QPointF(size * x, size * 0.72) for x in (0.26, 0.5, 0.74)]
    pen = QPen(QColor(t["accent"]))
    pen.setWidthF(max(1.2, size * 0.07))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for leaf in leaves:
        p.drawLine(root, leaf)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(t["accent"]))
    for pt in [root] + leaves:
        p.drawEllipse(pt, size * 0.085, size * 0.085)
    p.end()
    return pm


def _label(text: str = "", name: str = "") -> QLabel:
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    return lb


class ElidedLabel(QLabel):
    """Nhan tu rut gon thanh '…' khi khong du cho, thay vi day cac nut ra ngoai.
    Di chuot vao de xem day du."""

    def __init__(self, text: str = "", name: str = ""):
        super().__init__(text)
        if name:
            self.setObjectName(name)
        # Preferred: du cho thi hien du chu; thieu cho thi co lai toi minimumSizeHint roi rut gon
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

    def minimumSizeHint(self):
        return QSize(30, super().minimumSizeHint().height())

    def setText(self, text):
        super().setText(text)
        self.setToolTip(text or "")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setFont(self.font())
        p.setPen(self.palette().color(self.foregroundRole()))
        r = self.contentsRect()
        shown = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, r.width())
        p.drawText(QRectF(r), LEFT_V, shown)
        p.end()


def _button(text: str, kind: str = "", slot=None) -> QPushButton:
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if slot:
        b.clicked.connect(lambda _checked=False, s=slot: s())
    return b


def _repolish(w) -> None:
    """Ap lai stylesheet sau khi doi thuoc tinh dong (kind/state)."""
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


# ======================================================================
# Chay ham o luong nen
# ======================================================================
class WorkerSignals(QObject):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(object)


class Worker(QRunnable):
    def __init__(self, fn, *args, with_progress=False, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.with_progress = with_progress
        self.signals = WorkerSignals()

    def run(self):
        try:
            if self.with_progress:
                self.kwargs["progress"] = self._safe_progress
            result = self.fn(*self.args, **self.kwargs)
        except Exception as e:
            log.debug("Loi luong nen:\n%s", traceback.format_exc())
            self._safe_emit(self.signals.failed, str(e) or type(e).__name__)
            return
        self._safe_emit(self.signals.done, result)

    def _safe_progress(self, p):
        self._safe_emit(self.signals.progress, p)

    @staticmethod
    def _safe_emit(signal, value):
        """Cua so da dong (doi tuong Qt bi huy) trong luc viec nen con chay -> bo qua ket qua."""
        try:
            signal.emit(value)
        except (RuntimeError, AttributeError):
            pass


# ======================================================================
# Log: ghi file data/app.log + hien len o nhat ky
# ======================================================================
class LogBridge(QObject):
    message = Signal(str, int)


class QtLogHandler(logging.Handler):
    def __init__(self, bridge: LogBridge):
        super().__init__(logging.INFO)
        self.bridge = bridge

    def emit(self, record):
        self.bridge.message.emit(self.format(record), record.levelno)


def setup_logging(bridge: LogBridge) -> None:
    log.setLevel(logging.DEBUG)
    settings.DATA.mkdir(exist_ok=True)
    fh = RotatingFileHandler(settings.DATA / "app.log", maxBytes=1_000_000, backupCount=2,
                             encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    qh = QtLogHandler(bridge)
    qh.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))
    log.addHandler(fh)
    log.addHandler(qh)


# ======================================================================
# Delegate: tu ve o trong bang/danh sach
# ======================================================================
class _BaseDelegate(QStyledItemDelegate):
    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def _background(self, painter, option, index):
        """Ve nen o (chon/hover theo stylesheet) nhung khong ve chu; tra ve (opt, text)."""
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""
        widget = opt.widget
        style = widget.style() if widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        return opt, text


class V6Delegate(_BaseDelegate):
    """IPv6 hai tong mau: dai /64 chung (mo) + phan rieng cua proxy (dam)."""

    def paint(self, painter, option, index):
        opt, text = self._background(painter, option, index)
        t = self.win.t
        pre, suf = split_v6(text)
        painter.save()
        f = mono_font()
        painter.setFont(f)
        fm = QFontMetricsF(f)
        r = QRectF(opt.rect).adjusted(10, 0, -6, 0)
        painter.setPen(QColor(t["v6_prefix"]))
        painter.drawText(r, LEFT_V, pre)
        painter.setPen(QColor(t["v6_suffix"]))
        painter.drawText(r.adjusted(fm.horizontalAdvance(pre), 0, 0, 0), LEFT_V, suf)
        painter.restore()

    def sizeHint(self, option, index):
        s = super().sizeHint(option, index)
        pre, suf = split_v6(str(index.data() or ""))
        w = QFontMetricsF(mono_font()).horizontalAdvance(pre + suf)
        return QSize(int(w) + 28, s.height())


class BadgeDelegate(_BaseDelegate):
    """Nhan trang thai bo tron (Song / Chet / Sai IP / Chua kiem tra)."""

    def paint(self, painter, option, index):
        opt, text = self._background(painter, option, index)
        tone = PROXY_STATUS.get(index.data(ROLE) or "unknown", ("off", ""))[0]
        t = self.win.t
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = QFont(opt.font)
        if f.pointSizeF() <= 0:
            f.setPointSizeF(9)
        f.setPointSizeF(max(7.5, f.pointSizeF() - 0.5))
        f.setWeight(QFont.Weight.DemiBold)
        painter.setFont(f)
        fm = QFontMetricsF(f)
        h = fm.height() + 6
        w = fm.horizontalAdvance(text) + 20
        rr = QRectF(opt.rect.x() + 10, opt.rect.y() + (opt.rect.height() - h) / 2, w, h)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t[tone + "_bg"]))
        painter.drawRoundedRect(rr, h / 2, h / 2)
        painter.setPen(QColor(t[tone + "_fg"]))
        painter.drawText(rr, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()


class GroupDelegate(_BaseDelegate):
    """Danh sach nhom chia muc: dong tieu de muc (Dang chay / Can xu ly / Da tat) va dong nhom."""

    def sizeHint(self, option, index):
        return QSize(200, 30 if isinstance(index.data(ROLE), str) else 52)

    def paint(self, painter, option, index):
        data = index.data(ROLE)
        t = self.win.t
        base = QFont(option.font)
        if base.pointSizeF() <= 0:
            base.setPointSizeF(9)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(option.rect)
        if isinstance(data, str):                      # tieu de muc
            f = QFont(base)
            f.setPointSizeF(max(7.5, base.pointSizeF() - 0.5))
            painter.setFont(f)
            painter.setPen(QColor(t["faint"]))
            painter.drawText(r.adjusted(16, 6, -8, 0), LEFT_V, data)
            painter.restore()
            return
        g = self.win.groups.get(data)
        if not g:
            painter.restore()
            return
        key, label = self.win.group_state(g)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.setPen(Qt.PenStyle.NoPen)
        if selected or hover:
            painter.setBrush(QColor(t["sel"] if selected else t["hover"]))
            painter.drawRect(r)
        if selected:
            painter.setBrush(QColor(t["accent"]))
            painter.drawRect(QRectF(r.left(), r.top(), 3, r.height()))
        painter.setBrush(QColor(t["dot_" + key]))
        painter.drawEllipse(QRectF(r.left() + 16, r.center().y() - 3.5, 7, 7))

        f_name = QFont(base)
        f_name.setWeight(QFont.Weight.DemiBold)
        f_small = QFont(base)
        f_small.setPointSizeF(max(7.5, base.pointSizeF() - 0.5))
        x, right_w = r.left() + 32, 70
        text_w = max(20, r.width() - 32 - right_w - 14)
        painter.setFont(f_name)
        painter.setPen(QColor(t["text"]))
        name = QFontMetricsF(f_name).elidedText(g["name"], Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(QRectF(x, r.top() + 7, text_w, 20), LEFT_V, name)
        painter.setFont(f_small)
        painter.setPen(QColor(t["muted"]))
        sub = f"{g['total']} proxy {PROTOCOLS[g['protocol']]}"
        if self.win.autostart_on and g.get("autostart"):
            sub += ", tự bật"
        sub = QFontMetricsF(f_small).elidedText(sub, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(QRectF(x, r.top() + 27, text_w, 18), LEFT_V, sub)

        rr = QRectF(r.right() - right_w - 12, r.top(), right_w, r.height())
        if key in ("warn", "busy"):                    # nhan bo tron: Loi / Dang bat...
            f = QFont(f_small)
            f.setWeight(QFont.Weight.DemiBold)
            painter.setFont(f)
            fm = QFontMetricsF(f)
            text = fm.elidedText(label, Qt.TextElideMode.ElideRight, right_w - 14)
            w = fm.horizontalAdvance(text) + 16
            h = fm.height() + 4
            pill = QRectF(rr.right() - w, rr.center().y() - h / 2, w, h)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t[key + "_bg"]))
            painter.drawRoundedRect(pill, h / 2, h / 2)
            painter.setPen(QColor(t[key + "_fg"]))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)
        elif key == "ok":
            f = QFont(f_small)
            f.setWeight(QFont.Weight.Bold)
            painter.setFont(f)
            if g["checked_count"]:
                a, n = g["alive_count"], g["total"]
                tone = "ok" if a == n else ("bad" if a == 0 else "warn")
                painter.setPen(QColor(t[tone + "_fg"]))
                painter.drawText(rr, RIGHT_V, f"{a}/{n}")
            else:
                painter.setFont(f_small)
                painter.setPen(QColor(t["faint"]))
                painter.drawText(rr, RIGHT_V, "chưa check")
        painter.restore()


class Donut(QWidget):
    """Vong tron ty le proxy song cua nhom (theo lan check gan nhat)."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.alive = self.total = 0
        self.checked = False
        self.setFixedSize(86, 86)

    def set_values(self, alive: int, total: int, checked: bool):
        self.alive, self.total, self.checked = alive, total, checked
        self.update()

    def paintEvent(self, event):
        t = self.win.t
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ring = QRectF(7, 7, 72, 72)
        pen = QPen(QColor(t["line"]))
        pen.setWidthF(8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(ring, 0, 360 * 16)
        if self.checked and self.total:
            pen.setColor(QColor(t["accent"]))
            p.setPen(pen)
            p.drawArc(ring, 90 * 16, -int(360 * 16 * self.alive / self.total))
        big = QFont(self.font())
        big.setPointSizeF(12)
        big.setWeight(QFont.Weight.Bold)
        small = QFont(self.font())
        small.setPointSizeF(7.5)
        p.setFont(big)
        p.setPen(QColor(t["text"]))
        main = f"{self.alive}/{self.total}" if self.checked else "–"
        p.drawText(QRectF(0, 22, 86, 26), Qt.AlignmentFlag.AlignCenter, main)
        p.setFont(small)
        p.setPen(QColor(t["muted"]))
        p.drawText(QRectF(0, 46, 86, 16), Qt.AlignmentFlag.AlignCenter,
                   "sống" if self.checked else "chưa check")
        p.end()


# ======================================================================
# Toast: thong bao nho goc duoi phai, tu an
# ======================================================================
class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        self.hide()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def show_msg(self, text: str, kind: str = "ok"):
        self.setProperty("kind", kind)
        _repolish(self)
        self.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        self.move(p.width() - self.width() - 24, p.height() - self.height() - 56)
        self.raise_()
        self.show()
        self.timer.start(3200)


# ======================================================================
# Hop thoai tao nhom
# ======================================================================
class CreateGroupDialog(QDialog):
    def __init__(self, parent, default_name: str, default_port: int):
        super().__init__(parent)
        self.setWindowTitle("Tạo nhóm proxy")
        self.setMinimumWidth(400)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)
        lay.addWidget(_label("Tạo nhóm proxy", "dlgTitle"))
        hint = _label("Mỗi proxy dùng một cổng trên máy này và đi ra Internet bằng một IPv6 riêng.",
                      "hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        self.name = QLineEdit(default_name)
        self.count = QSpinBox()
        self.count.setRange(1, 1000)
        self.count.setValue(10)
        self.protocol = QComboBox()
        self.protocol.addItem("HTTP / HTTPS", "http")
        self.protocol.addItem("SOCKS5", "socks5")
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(default_port)
        lay.addWidget(_label("Proxy", "dlgSection"))
        f1 = QFormLayout()
        f1.setHorizontalSpacing(14)
        f1.setVerticalSpacing(8)
        f1.addRow("Tên nhóm", self.name)
        f1.addRow("Số lượng", self.count)
        f1.addRow("Giao thức", self.protocol)
        f1.addRow("Cổng bắt đầu", self.port)
        lay.addLayout(f1)

        self.access = QComboBox()
        self.access.addItem("Chỉ máy này (127.0.0.1)", "127.0.0.1")
        self.access.addItem("Cả mạng LAN (0.0.0.0)", "0.0.0.0")
        self.user = QLineEdit()
        self.pwd = QLineEdit()
        self.access.currentIndexChanged.connect(lambda _i: self._update_placeholders())
        lay.addWidget(_label("Ai được dùng", "dlgSection"))
        f2 = QFormLayout()
        f2.setHorizontalSpacing(14)
        f2.setVerticalSpacing(8)
        f2.addRow("Truy cập", self.access)
        f2.addRow("Username", self.user)
        f2.addRow("Password", self.pwd)
        lay.addLayout(f2)
        self._update_placeholders()

        self.enable = QCheckBox("Bật nhóm ngay sau khi tạo")
        self.enable.setChecked(True)
        lay.addSpacing(4)
        lay.addWidget(self.enable)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(_button("Hủy", slot=self.reject))
        ok = _button("Tạo nhóm", "primary", self._validate)
        ok.setDefault(True)
        row.addWidget(ok)
        lay.addSpacing(8)
        lay.addLayout(row)

    def _update_placeholders(self):
        need = self.access.currentData() == "0.0.0.0"
        tip = "bắt buộc khi mở cho mạng LAN" if need else "để trống nếu không cần"
        self.user.setPlaceholderText(tip)
        self.pwd.setPlaceholderText(tip)

    def _validate(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "Thiếu tên nhóm", "Đặt tên cho nhóm để phân biệt với nhóm khác.")
            return
        u, p = self.user.text().strip(), self.pwd.text().strip()
        if bool(u) != bool(p):
            QMessageBox.warning(self, "Thiếu thông tin đăng nhập",
                                "Nhập cả username lẫn password, hoặc để trống cả hai.")
            return
        if self.access.currentData() == "0.0.0.0" and not u:
            QMessageBox.warning(self, "Cần username và password",
                                "Nhóm mở cho cả mạng LAN phải có username/password, "
                                "nếu không mọi máy trong mạng đều dùng được proxy của bạn.")
            return
        self.accept()

    def values(self) -> dict:
        return {"name": self.name.text().strip(), "count": self.count.value(),
                "protocol": self.protocol.currentData(), "start_port": self.port.value(),
                "listen_ip": self.access.currentData(), "username": self.user.text().strip(),
                "password": self.pwd.text().strip(), "enable": self.enable.isChecked()}


# ======================================================================
# Hop thoai cai dat chung
# ======================================================================
class GeneralSettingsDialog(QDialog):
    def __init__(self, parent, data: dict):
        super().__init__(parent)
        self.setWindowTitle("Cài đặt chung")
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)
        lay.addWidget(_label("Cài đặt chung", "dlgTitle"))

        # --- Khi mo tool ---
        lay.addWidget(_label("Khi mở tool", "dlgSection"))
        self.auto_cb = QCheckBox("Tự động bật nhóm proxy khi mở tool")
        self.auto_cb.setChecked(bool(data["autostart_enabled"]))
        lay.addWidget(self.auto_cb)
        hint = _label("Chỉ những nhóm được đánh dấu bên dưới mới tự bật. Các nhóm còn lại "
                      "giữ trạng thái tắt cho đến khi bạn bấm Bật nhóm.", "hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        self.glist = QListWidget()
        self.glist.setObjectName("settingsList")
        self.glist.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for g in data["groups"]:
            it = QListWidgetItem(f"{g['name']}   ({g['total']} proxy {PROTOCOLS[g['protocol']]})")
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if g["autostart"] else Qt.CheckState.Unchecked)
            it.setData(ROLE, g["id"])
            self.glist.addItem(it)
        self.glist.setMinimumHeight(150)
        self.empty = _label("Chưa có nhóm nào. Tạo nhóm trước rồi quay lại chọn.", "hint")
        lay.addWidget(self.glist)
        lay.addWidget(self.empty)
        has_groups = bool(data["groups"])
        self.glist.setVisible(has_groups)
        self.empty.setVisible(not has_groups)

        sel = QHBoxLayout()
        self.btn_all = _button("Chọn tất cả", slot=lambda: self._check_all(True))
        self.btn_none = _button("Bỏ chọn tất cả", slot=lambda: self._check_all(False))
        sel.addWidget(self.btn_all)
        sel.addWidget(self.btn_none)
        sel.addStretch(1)
        lay.addLayout(sel)
        self.btn_all.setVisible(has_groups)
        self.btn_none.setVisible(has_groups)
        self.auto_cb.toggled.connect(lambda _on: self._sync_enabled())
        self._sync_enabled()

        # --- Check live ---
        lay.addSpacing(6)
        lay.addWidget(_label("Check live", "dlgSection"))
        self.timeout = QSpinBox()
        self.timeout.setRange(3, 120)
        self.timeout.setSuffix(" giây")
        self.timeout.setValue(int(data["check_timeout"]))
        self.threads = QSpinBox()
        self.threads.setRange(1, 200)
        self.threads.setValue(int(data["threads"]))
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(8)
        form.addRow("Thời gian chờ mỗi proxy", self.timeout)
        form.addRow("Số proxy check cùng lúc", self.threads)
        lay.addLayout(form)

        lay.addSpacing(6)
        lay.addWidget(_label(f"{APP_NAME}, phát triển bởi {APP_CREDIT}", "hint"))

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(_button("Hủy", slot=self.reject))
        ok = _button("Lưu cài đặt", "primary", self.accept)
        ok.setDefault(True)
        row.addWidget(ok)
        lay.addSpacing(8)
        lay.addLayout(row)

    def _sync_enabled(self):
        on = self.auto_cb.isChecked()
        for w in (self.glist, self.btn_all, self.btn_none):
            w.setEnabled(bool(on))

    def _check_all(self, checked: bool):
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.glist.count()):
            self.glist.item(i).setCheckState(state)

    def values(self) -> dict:
        ids = [self.glist.item(i).data(ROLE) for i in range(self.glist.count())
               if self.glist.item(i).checkState() == Qt.CheckState.Checked]
        return {"autostart_enabled": self.auto_cb.isChecked(), "autostart_ids": ids,
                "check_timeout": self.timeout.value(), "threads": self.threads.value()}


# ======================================================================
# Cua so chinh
# ======================================================================
# ======================================================================
# Hop thoai gop nhom
# ======================================================================
class MergeDialog(QDialog):
    """Chon >= 2 nhom, chon proxy giu lai (tich hoac dan danh sach), dat ten nhom moi."""

    def __init__(self, win, preselect: int | None):
        super().__init__(win)
        self.win, self.hub = win, win.hub
        self.setWindowTitle("Gộp nhóm")
        self.setMinimumSize(560, 640)
        self._proxies: dict[int, list[dict]] = {}
        self._checked: dict[int, bool] = {}            # proxy id -> giu lai?
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 14)
        lay.setSpacing(7)
        lay.addWidget(_label("Gộp nhóm", "dlgTitle"))
        hint = _label("Proxy được giữ lại dùng đúng cổng và IPv6 cũ, nên profile trong GPM/FPlus "
                      "không cần nhập lại. Proxy không giữ sẽ bị xóa.", "hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        lay.addWidget(_label("1. Chọn các nhóm cần gộp", "dlgSection"))
        self.glist = QListWidget()
        self.glist.setObjectName("settingsList")
        self.glist.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for g in win.groups.values():
            it = QListWidgetItem(f"{g['name']}   ({g['total']} proxy {PROTOCOLS[g['protocol']]}"
                                 f"{', LAN' if g['listen_ip'] == '0.0.0.0' else ''})")
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if g["id"] == preselect else Qt.CheckState.Unchecked)
            it.setData(ROLE, g["id"])
            self.glist.addItem(it)
        self.glist.setFixedHeight(min(120, 28 * max(2, len(win.groups)) + 10))
        self.glist.itemChanged.connect(lambda _it: self._rebuild())
        lay.addWidget(self.glist)

        lay.addWidget(_label("2. Chọn proxy giữ lại", "dlgSection"))
        self.plist = QListWidget()
        self.plist.setObjectName("settingsList")
        self.plist.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.plist.itemChanged.connect(self._on_proxy_changed)
        lay.addWidget(self.plist, 1)
        sel = QHBoxLayout()
        sel.addWidget(_button("Chọn tất cả", slot=lambda: self._set_all(True)))
        sel.addWidget(_button("Bỏ chọn tất cả", slot=lambda: self._set_all(False)))
        sel.addStretch(1)
        lay.addLayout(sel)

        lay.addWidget(_label("Hoặc dán danh sách proxy đang dùng (mỗi dòng một proxy, vd 127.0.0.1:20005)",
                             "hint"))
        prow = QHBoxLayout()
        self.paste = QPlainTextEdit()
        self.paste.setObjectName("pasteBox")
        self.paste.setFixedHeight(58)
        self.paste.setPlaceholderText("127.0.0.1:20003\n127.0.0.1:20004:user:pass")
        prow.addWidget(self.paste, 1)
        prow.addWidget(_button("Tích theo danh sách", slot=self._apply_paste), 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(prow)

        lay.addWidget(_label("3. Nhóm mới", "dlgSection"))
        form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)
        self.name = QLineEdit("Nhóm gộp")
        self.base = QComboBox()
        self.base.currentIndexChanged.connect(lambda _i: self._update_summary())
        form.addRow("Tên nhóm", self.name)
        form.addRow("Lấy cấu hình từ", self.base)
        lay.addLayout(form)
        self.warn = _label("", "mergeWarn")
        self.warn.setWordWrap(True)
        lay.addWidget(self.warn)
        self.summary = _label("", "mergeSummary")
        lay.addWidget(self.summary)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(_button("Hủy", slot=self.reject))
        self.ok = _button("Gộp nhóm", "primary", self._confirm)
        row.addWidget(self.ok)
        lay.addLayout(row)
        self._rebuild()

    # ----- du lieu -----
    def selected_gids(self) -> list[int]:
        return [self.glist.item(i).data(ROLE) for i in range(self.glist.count())
                if self.glist.item(i).checkState() == Qt.CheckState.Checked]

    def _rebuild(self):
        gids = self.selected_gids()
        self.plist.blockSignals(True)
        self.plist.clear()
        for gid in gids:
            g = self.win.groups[gid]
            if gid not in self._proxies:
                self._proxies[gid] = self.hub.store.proxies(gid)
            head = QListWidgetItem(f"{g['name']}")
            head.setFlags(Qt.ItemFlag.NoItemFlags)
            f = head.font()
            f.setBold(True)
            head.setFont(f)
            self.plist.addItem(head)
            for p in self._proxies[gid]:
                state = {None: "chưa check", 1: "sống", 0: "chết"}[p["alive"]]
                it = QListWidgetItem(f"   {g['host']}:{p['port']}     {split_v6(p['ipv6'])[1]}     ({state})")
                it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked if self._checked.get(p["id"], True)
                                 else Qt.CheckState.Unchecked)
                it.setData(ROLE, p["id"])
                self.plist.addItem(it)
        self.plist.blockSignals(False)
        cur = self.base.currentData()
        self.base.blockSignals(True)
        self.base.clear()
        for gid in gids:
            g = self.win.groups[gid]
            access = "cả mạng LAN" if g["listen_ip"] == "0.0.0.0" else "chỉ máy này"
            self.base.addItem(f"{g['name']}  ({PROTOCOLS[g['protocol']]}, {access})", gid)
        if cur in gids:
            self.base.setCurrentIndex(gids.index(cur))
        self.base.blockSignals(False)
        self._update_summary()

    def _on_proxy_changed(self, it):
        pid = it.data(ROLE)
        if isinstance(pid, int):
            self._checked[pid] = it.checkState() == Qt.CheckState.Checked
            self._update_summary()

    def _proxy_items(self):
        for i in range(self.plist.count()):
            it = self.plist.item(i)
            if isinstance(it.data(ROLE), int):
                yield it

    def _set_all(self, on: bool):
        self.plist.blockSignals(True)
        for it in self._proxy_items():
            it.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            self._checked[it.data(ROLE)] = on
        self.plist.blockSignals(False)
        self._update_summary()

    def _apply_paste(self):
        ports = self.hub.parse_ports(self.paste.toPlainText())
        if not ports:
            self.win.notify("Không đọc được cổng nào trong danh sách dán", "warn")
            return
        port_of = {p["id"]: p["port"] for ps in self._proxies.values() for p in ps}
        found = set()
        self.plist.blockSignals(True)
        for it in self._proxy_items():
            keep = port_of[it.data(ROLE)] in ports
            if keep:
                found.add(port_of[it.data(ROLE)])
            it.setCheckState(Qt.CheckState.Checked if keep else Qt.CheckState.Unchecked)
            self._checked[it.data(ROLE)] = keep
        self.plist.blockSignals(False)
        self._update_summary()
        missing = len(ports - found)
        self.win.notify(f"Đã tích {len(found)} proxy" + (f", {missing} cổng không thuộc các nhóm đã chọn"
                                                         if missing else ""), "warn" if missing else "ok")

    def keep_ids(self) -> list[int]:
        return [it.data(ROLE) for it in self._proxy_items()
                if it.checkState() == Qt.CheckState.Checked]

    def _update_summary(self):
        gids = self.selected_gids()
        keep = len(self.keep_ids())
        total = sum(1 for _ in self._proxy_items())
        self.summary.setText(f"Giữ {keep} proxy, xóa {total - keep} proxy, gộp {len(gids)} nhóm thành 1"
                             if len(gids) >= 2 else "Chọn ít nhất 2 nhóm để gộp.")
        warn = []
        if len(gids) >= 2 and self.base.currentData() is not None:
            try:
                warn = self.hub.merge_check(gids, self.base.currentData())
            except Exception:
                warn = []
        self.warn.setText(("Lưu ý: các proxy sau sẽ đổi cách kết nối, profile dùng chúng phải sửa lại: "
                           + "; ".join(warn)) if warn else "")
        self.warn.setVisible(bool(warn))
        self.ok.setEnabled(bool(len(gids) >= 2 and keep > 0))

    def _confirm(self):
        gids = self.selected_gids()
        keep = len(self.keep_ids())
        total = sum(1 for _ in self._proxy_items())
        if not self.name.text().strip():
            QMessageBox.warning(self, "Thiếu tên nhóm", "Đặt tên cho nhóm mới.")
            return
        names = ", ".join(self.win.groups[g]["name"] for g in gids)
        r = QMessageBox.question(
            self, "Xác nhận gộp nhóm",
            f"Gộp {names} thành \"{self.name.text().strip()}\"?\n\n"
            f"Giữ {keep} proxy (giữ nguyên cổng và IPv6), xóa {total - keep} proxy.\n"
            "Các nhóm cũ sẽ bị xóa. Không thể hoàn tác.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if r == QMessageBox.StandardButton.Yes:
            self.accept()

    def values(self) -> dict:
        return {"gids": self.selected_gids(), "keep_ids": self.keep_ids(),
                "name": self.name.text().strip(), "base_gid": self.base.currentData()}


class MainWindow(QMainWindow):
    PROXY_COLS = ["Cổng", "IPv6 đi ra", "Trạng thái", "Độ trễ", "IP web nhìn thấy", "Kiểm tra lúc"]

    def __init__(self, hub: V6Gate, bridge: LogBridge):
        super().__init__()
        self.hub = hub
        self.qsettings = QSettings("V6Gate", "V6Gate")
        self.theme_name = str(self.qsettings.value("theme", "light"))
        if self.theme_name not in THEMES:
            self.theme_name = "light"
        self.t = THEMES[self.theme_name]

        self.pool = QThreadPool.globalInstance()
        self.workers: set[Worker] = set()
        self.busy: dict[int, str] = {}           # gid -> viec dang lam ("Dang bat"...)
        self.groups: dict[int, dict] = {}
        self.admin = ipv6.is_admin()
        self.autostart_on = hub.autostart_enabled()
        self.exe_problem: str | None = None
        self.env: dict = {}
        self._refreshing = False
        self._refresh_again = False
        self._reload_proxies = False
        self._pending_select: int | None = None
        self._shown_gid: int | None = None
        self._list_ids: list[int] = []
        self._proxy_rows: dict[int, int] = {}
        self._filter = "all"
        self._last_check_ts: float | None = None
        self._watchdog_ready = False
        self._restarts: dict[int, list[float]] = {}
        self._gave_up: set[int] = set()

        self.setWindowTitle(f"{APP_NAME} — {APP_CREDIT}")
        self.resize(960, 600)
        self.setMinimumSize(700, 440)          # keo nho gon duoc
        self._build_ui()
        self._restore_layout()                  # kich thuoc/vi tri/do rong khung lan truoc
        self._apply_theme()
        bridge.message.connect(self._append_log)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)
        QTimer.singleShot(0, self._startup)

    # ------------------------------------------------------------------
    # Dung giao dien
    # ------------------------------------------------------------------
    def _build_ui(self):
        root = QFrame()
        root.setObjectName("root")
        main = QHBoxLayout(root)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        # --- thanh cam ben trai: logo, dieu huong, cai dat, sang/toi ---
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(58)
        rl = QVBoxLayout(rail)
        rl.setContentsMargins(0, 12, 0, 12)
        rl.setSpacing(6)
        self.logo = QLabel()
        self.logo.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        rl.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignHCenter)
        rl.addSpacing(12)

        def rail_btn(tip, slot, checkable=False):
            b = QPushButton()
            b.setObjectName("railBtn")
            b.setFixedSize(38, 38)
            b.setIconSize(QSize(19, 19))
            b.setToolTip(tip)
            b.setCheckable(checkable)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False: slot())
            rl.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
            return b

        self.nav_groups = rail_btn("Danh sách nhóm (ẩn/hiện)", self.toggle_side, True)
        self.nav_log = rail_btn("Nhật ký (ẩn/hiện)", self.toggle_log, True)
        self.nav_merge = rail_btn("Gộp nhóm", self.on_merge)
        rl.addStretch(1)
        self.settings_btn = rail_btn("Cài đặt chung", self.open_settings)
        self.theme_btn = rail_btn("Chuyển giao diện sáng / tối", self.toggle_theme)
        main.addWidget(rail)

        content = QFrame()
        content.setObjectName("content")
        outer = QVBoxLayout(content)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        main.addWidget(content, 1)

        # --- bang canh bao (3proxy sai, khong co mang, khong co quyen Admin) ---
        self.banner = _label("", "banner")
        self.banner.setWordWrap(True)
        self.banner.hide()
        outer.addWidget(self.banner)

        # --- than: cot nhom | chi tiet ---
        self.hsplit = QSplitter(Qt.Orientation.Horizontal)
        self.hsplit.setHandleWidth(1)
        self.hsplit.setChildrenCollapsible(False)
        body = self.hsplit

        side = QFrame()
        side.setObjectName("sidebar")
        side.setMinimumWidth(200)
        self.side = side
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 14, 0, 8)
        sl.setSpacing(4)
        brand = QVBoxLayout()
        brand.setContentsMargins(16, 0, 12, 0)
        brand.setSpacing(0)
        brand.addWidget(_label(APP_NAME, "appName"))
        brand.addWidget(_label(APP_CREDIT, "credit"))
        sl.addLayout(brand)
        sl.addSpacing(8)
        brow = QHBoxLayout()
        brow.setContentsMargins(12, 0, 12, 0)
        brow.setSpacing(6)
        self.btn_create = _button("Tạo nhóm", "primary", self.on_create)
        self.btn_create.setObjectName("createBtn")
        self.btn_merge = _button("Gộp", slot=self.on_merge)
        self.btn_merge.setToolTip("Gộp nhiều nhóm thành 1, chỉ giữ các proxy bạn chọn")
        brow.addWidget(self.btn_create, 1)
        brow.addWidget(self.btn_merge)
        sl.addLayout(brow)
        sl.addSpacing(4)
        self.glist = QListWidget()
        self.glist.setObjectName("groupList")
        self.glist.setItemDelegate(GroupDelegate(self))
        self.glist.setMouseTracking(True)
        self.glist.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.glist.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.glist.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.glist.customContextMenuRequested.connect(self._group_menu)
        self.glist.currentItemChanged.connect(lambda _cur, _prev: self._on_group_selected())
        sl.addWidget(self.glist, 1)
        self.side_summary = ElidedLabel("", "sideSummary")
        sl.addWidget(self.side_summary)
        self.hsplit.addWidget(side)

        right = QFrame()
        right.setObjectName("mainArea")
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(0)
        # thanh tren: dai IPv6 cua ban (so nha) + quyen Admin
        top = QHBoxLayout()
        top.setContentsMargins(18, 12, 18, 2)
        top.setSpacing(8)
        chip = QFrame()
        chip.setObjectName("prefixChip")
        cl = QHBoxLayout(chip)
        cl.setContentsMargins(10, 4, 12, 4)
        cl.setSpacing(7)
        self.net_dot = QLabel()
        self.net_dot.setObjectName("netDot")
        self.net_dot.setFixedSize(8, 8)
        cl.addWidget(self.net_dot)
        self.iface_label = ElidedLabel("đang dò card mạng…", "envText")
        self.iface_label.setMaximumWidth(150)
        cl.addWidget(self.iface_label)
        self.prefix_label = _label("", "prefixValue")
        self.prefix_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.prefix_label.setToolTip("Dải IPv6 /64 nhà mạng cấp cho bạn. Mọi proxy đều nằm trong dải này.")
        cl.addWidget(self.prefix_label)
        top.addWidget(chip)
        top.addStretch(1)
        self.admin_pill = _label("", "adminPill")
        top.addWidget(self.admin_pill)
        rlay.addLayout(top)

        self.stack = QStackedWidget()
        self.stack.setMinimumWidth(460)
        self.stack.addWidget(self._build_empty_page())
        self.stack.addWidget(self._build_detail_page())
        rlay.addWidget(self.stack, 1)
        self.hsplit.addWidget(right)
        self.hsplit.setStretchFactor(0, 0)
        self.hsplit.setStretchFactor(1, 1)
        self.hsplit.setSizes([236, 724])

        # --- nhat ky (keo de doi chieu cao) ---
        self.logbox = QFrame()
        self.logbox.setObjectName("logBox")
        ll = QVBoxLayout(self.logbox)
        ll.setContentsMargins(0, 0, 0, 0)
        self.logview = QPlainTextEdit()
        self.logview.setObjectName("log")
        self.logview.setReadOnly(True)
        self.logview.setMaximumBlockCount(2000)
        ll.addWidget(self.logview)
        self.vsplit = QSplitter(Qt.Orientation.Vertical)
        self.vsplit.setHandleWidth(1)
        self.vsplit.addWidget(body)
        self.vsplit.addWidget(self.logbox)
        self.vsplit.setStretchFactor(0, 1)
        self.vsplit.setSizes([480, 90])
        outer.addWidget(self.vsplit, 1)

        # --- chan trang: dong log moi nhat + ghi cong ---
        footer = QFrame()
        footer.setObjectName("footer")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(12, 3, 12, 3)
        fl.setSpacing(8)
        self.footer_dot = QLabel()
        self.footer_dot.setObjectName("footerDot")
        self.footer_dot.setFixedSize(7, 7)
        fl.addWidget(self.footer_dot)
        self.footer_text = ElidedLabel("", "footerText")
        fl.addWidget(self.footer_text, 1)
        fl.addWidget(_label(f"© {APP_CREDIT}", "footerCredit"))
        outer.addWidget(footer)

        self.setCentralWidget(root)
        self.toast = Toast(root)
        show_log = str(self.qsettings.value("show_log", "0")) == "1"
        self.logbox.setVisible(show_log)
        self.nav_log.setChecked(show_log)
        show_side = str(self.qsettings.value("show_side", "1")) == "1"
        self.side.setVisible(show_side)
        self.nav_groups.setChecked(show_side)
        self._update_actions()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # cua so hep: an vong tron + dong goi y de ten nhom, nut va bo loc du cho
        w = self.stack.width()
        self.donut.setVisible(w >= 600)
        self.table_hint.setVisible(w >= 640)

    def toggle_side(self):
        show = not self.side.isVisible()
        self.side.setVisible(show)
        self.nav_groups.setChecked(show)
        self.qsettings.setValue("show_side", "1" if show else "0")

    def _build_empty_page(self):
        page = QFrame()
        page.setObjectName("emptyPage")
        lay = QVBoxLayout(page)
        lay.addStretch(1)
        title = _label("Chưa có nhóm proxy nào", "emptyTitle")
        text = _label("Tạo một nhóm để có các cổng proxy, mỗi cổng đi ra Internet "
                      "bằng một IPv6 riêng trong dải của bạn.", "emptyText")
        text.setWordWrap(True)
        text.setMaximumWidth(420)
        for w in (title, text):
            w.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            lay.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(10)
        self.btn_create_empty = _button("Tạo nhóm đầu tiên", "primary", self.on_create)
        lay.addWidget(self.btn_create_empty, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(2)
        return page

    def _build_detail_page(self):
        page = QFrame()
        page.setObjectName("detail")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 8, 18, 12)
        lay.setSpacing(10)

        # The tong quan: vong tron song | ten + thong tin | nut
        hero = QFrame()
        hero.setObjectName("hero")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(14, 12, 16, 12)
        hl.setSpacing(16)
        self.donut = Donut(self)
        hl.addWidget(self.donut, 0, Qt.AlignmentFlag.AlignVCenter)
        info = QVBoxLayout()
        info.setSpacing(4)
        trow = QHBoxLayout()
        trow.setSpacing(8)
        self.g_title = ElidedLabel("", "groupTitle")
        self.g_pill = _label("", "statePill")
        trow.addWidget(self.g_title)
        trow.addWidget(self.g_pill, 0, Qt.AlignmentFlag.AlignVCenter)
        trow.addStretch(1)
        info.addStretch(1)
        info.addLayout(trow)
        self.g_meta = ElidedLabel("", "meta")
        info.addWidget(self.g_meta)
        self.g_stats = ElidedLabel("", "stats")
        info.addWidget(self.g_stats)
        info.addStretch(1)
        hl.addLayout(info, 1)

        acts = QVBoxLayout()
        acts.setSpacing(6)
        self.btn_check = _button("Check live", "primary", self.on_check)
        self.btn_check.setObjectName("bigBtn")
        self.btn_check.setMinimumWidth(124)
        acts.addWidget(self.btn_check)
        arow = QHBoxLayout()
        arow.setSpacing(6)
        self.btn_toggle = _button("Tắt", slot=self.on_toggle)
        self.btn_copy = _button("", slot=self.on_copy)
        self.btn_copy.setObjectName("iconBtn")
        self.btn_copy.setToolTip("Chép cả nhóm proxy vào clipboard")
        self.btn_delete = _button("", "danger", self.on_delete)
        self.btn_delete.setObjectName("iconBtnDanger")
        self.btn_delete.setToolTip("Xóa vĩnh viễn nhóm")
        self.btn_toggle.setMinimumWidth(96)
        arow.addWidget(self.btn_toggle, 1)
        arow.addWidget(self.btn_copy)
        arow.addWidget(self.btn_delete)
        acts.addLayout(arow)
        hl.addLayout(acts)
        lay.addWidget(hero)

        # Bo loc dang "segmented"
        frow = QHBoxLayout()
        frow.setSpacing(8)
        seg = QFrame()
        seg.setObjectName("segment")
        sgl = QHBoxLayout(seg)
        sgl.setContentsMargins(3, 3, 3, 3)
        sgl.setSpacing(2)
        self.chips: dict[str, QPushButton] = {}
        self.chip_group = QButtonGroup(self)
        self.chip_group.setExclusive(True)
        for i, key in enumerate(["all", "alive", "dead", "unknown"]):
            b = _button("", "chip")
            b.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            b.setCheckable(True)
            b.setChecked(key == "all")
            self.chip_group.addButton(b, i)
            self.chips[key] = b
            sgl.addWidget(b)
        self.chip_group.idClicked.connect(self._on_filter)
        frow.addWidget(seg)
        frow.addStretch(1)
        self.table_hint = _label("Nhấp đúp để chép một proxy", "hint")
        frow.addWidget(self.table_hint)
        lay.addLayout(frow)

        card = QFrame()
        card.setObjectName("tableCard")
        cardl = QVBoxLayout(card)
        cardl.setContentsMargins(1, 1, 1, 1)
        t = QTableWidget(0, len(self.PROXY_COLS))
        t.setHorizontalHeaderLabels(self.PROXY_COLS)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setShowGrid(False)
        t.setWordWrap(False)
        t.setAlternatingRowColors(True)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(30)
        t.setToolTip("Nhấp đúp một dòng để chép proxy đó, chuột phải để chép IPv6")
        t.setItemDelegateForColumn(1, V6Delegate(self))
        t.setItemDelegateForColumn(2, BadgeDelegate(self))
        h = t.horizontalHeader()
        h.setDefaultAlignment(LEFT_V)
        h.setHighlightSections(False)
        h.setStretchLastSection(False)
        for col, mode in enumerate([QHeaderView.ResizeMode.ResizeToContents,
                                    QHeaderView.ResizeMode.ResizeToContents,
                                    QHeaderView.ResizeMode.Fixed, QHeaderView.ResizeMode.Fixed,
                                    QHeaderView.ResizeMode.Stretch,
                                    QHeaderView.ResizeMode.ResizeToContents]):
            h.setSectionResizeMode(col, mode)
        h.resizeSection(2, 104)
        h.resizeSection(3, 72)
        t.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        t.customContextMenuRequested.connect(self._proxy_menu)
        t.cellDoubleClicked.connect(lambda row, _col: self._copy_row(row))
        t.setColumnHidden(5, True)        # gio check da hien o the tong quan + tooltip cot Trang thai
        self.ptable = t
        cardl.addWidget(t)
        lay.addWidget(card, 1)
        return page

    # ------------------------------------------------------------------
    # Giao dien sang/toi, nhat ky
    # ------------------------------------------------------------------
    def _apply_theme(self):
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(qss(self.t))
        self.logo.setPixmap(make_rail_logo(34, self.t))
        self.setWindowIcon(QIcon(make_logo(64, self.t)))
        white = "#FFFFFF"
        self.nav_groups.setIcon(make_icon("layers", white))
        self.nav_log.setIcon(make_icon("list", white))
        self.nav_merge.setIcon(make_icon("merge", white))
        self.settings_btn.setIcon(make_icon("gear", white))
        self.theme_btn.setIcon(make_icon("moon" if self.theme_name == "light" else "sun", white))
        self.btn_copy.setIcon(make_icon("copy", self.t["text"]))
        self.btn_delete.setIcon(make_icon("trash", self.t["danger"]))
        self.btn_create.setIcon(make_icon("plus", "#FFFFFF"))
        self.btn_merge.setIcon(make_icon("merge", self.t["text"]))
        self.donut.update()
        self.glist.viewport().update()
        self.ptable.viewport().update()

    def _restore_layout(self):
        """Mo lai dung kich thuoc, vi tri cua so va do rong cac khung cua lan truoc."""
        for key, apply in (("geometry", self.restoreGeometry),
                           ("hsplit", self.hsplit.restoreState),
                           ("vsplit", self.vsplit.restoreState)):
            try:
                data = self.qsettings.value(key)
                if data is not None:
                    apply(data)
            except Exception:
                pass

    def _save_layout(self):
        try:
            self.qsettings.setValue("geometry", self.saveGeometry())
            self.qsettings.setValue("hsplit", self.hsplit.saveState())
            self.qsettings.setValue("vsplit", self.vsplit.saveState())
        except Exception:
            pass

    def toggle_theme(self):
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.t = THEMES[self.theme_name]
        self.qsettings.setValue("theme", self.theme_name)
        self._apply_theme()

    def open_settings(self):
        try:
            data = self.hub.general_settings()
        except Exception as e:
            QMessageBox.warning(self, "Không mở được cài đặt", str(e))
            return
        dlg = GeneralSettingsDialog(self, data)
        if not dlg.exec():
            return
        v = dlg.values()
        try:
            self.hub.save_general(**v)
        except Exception as e:
            log.error("Luu cai dat that bai: %s", e)
            QMessageBox.warning(self, "Lưu cài đặt không thành công", str(e))
            return
        self.autostart_on = bool(v["autostart_enabled"])
        n = len(v["autostart_ids"])
        if self.autostart_on:
            self.notify(f"Đã lưu: {n} nhóm sẽ tự bật khi mở tool" if n
                        else "Đã lưu: chưa chọn nhóm nào để tự bật", "ok" if n else "warn")
        else:
            self.notify("Đã lưu: không tự bật nhóm nào khi mở tool")
        self.refresh()

    def toggle_log(self):
        show = not self.logbox.isVisible()
        self.logbox.setVisible(show)
        self.nav_log.setChecked(show)
        self.qsettings.setValue("show_log", "1" if show else "0")

    def _append_log(self, text: str, level: int):
        plain = text
        color = "#C0362C" if level >= logging.ERROR else "#C26A12" if level >= logging.WARNING else None
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.logview.appendHtml(f'<span style="color:{color}">{safe}</span>' if color else safe)
        self.footer_text.setText(plain if len(plain) <= 140 else plain[:137] + "…")

    def notify(self, text: str, kind: str = "ok"):
        self.toast.show_msg(text, kind)

    # ------------------------------------------------------------------
    # Chay viec nen
    # ------------------------------------------------------------------
    def run_bg(self, fn, *args, on_done=None, on_fail=None, on_progress=None, **kwargs):
        w = Worker(fn, *args, with_progress=on_progress is not None, **kwargs)
        self.workers.add(w)

        def done(res):
            self.workers.discard(w)
            if on_done:
                on_done(res)

        def fail(msg):
            self.workers.discard(w)
            if on_fail:
                on_fail(msg)
            else:
                log.error(msg)

        w.signals.done.connect(done)
        w.signals.failed.connect(fail)
        if on_progress:
            w.signals.progress.connect(on_progress)
        self.pool.start(w)

    def group_task(self, gid: int, action: str, busy: str, fn, *args, success=None,
                   use_progress=False, quiet=False, **kwargs):
        """Chay 1 thao tac tren nhom; khoa nhom trong luc chay.
        action: ten thao tac (hien khi loi), busy: chu hien trong luc chay."""
        self.busy[gid] = busy
        self._render_groups()

        def end():
            self.busy.pop(gid, None)
            self.refresh(reload_proxies=True)

        def ok(res):
            end()
            if success:
                success(res)

        def fail(msg):
            end()
            log.error("%s that bai: %s", action, msg)
            if not quiet:
                QMessageBox.warning(self, f"{action} không thành công", msg)

        self.run_bg(fn, *args, on_done=ok, on_fail=fail,
                    on_progress=self._on_progress if use_progress else None, **kwargs)

    def _on_progress(self, p):
        if isinstance(p, dict):       # ket qua check 1 proxy
            self._update_proxy_row(p)
        else:
            log.info("%s", p)

    # ------------------------------------------------------------------
    # Khoi dong, moi truong, watchdog
    # ------------------------------------------------------------------
    def _startup(self):
        log.info("Mo V6Gate. Du lieu luu tai %s", settings.DATA)
        try:
            n = self.hub.store.reset_checks()   # moi phien bat dau voi "Chua kiem tra"
            if n:
                log.info("Da xoa ket qua check live cua phien truoc (%d proxy)", n)
        except Exception as e:
            log.error("Khong xoa duoc ket qua check cu: %s", e)
        self.refresh()
        self.run_bg(self.hub.environment, on_done=self._on_env)

    def _on_env(self, env: dict):
        self.env = env
        self.exe_problem = env["exe_problem"]
        self.prefix_label.setText(env["prefix"] or "không tìm thấy IPv6")
        self.iface_label.setText(env["interface"] or "Không có card IPv6")
        self.net_dot.setProperty("ok", bool(env["prefix"]))
        _repolish(self.net_dot)
        if env["dry_run"]:
            self.iface_label.setText(self.iface_label.text() + "  (chạy thử)")

        problem, kind = None, "warn"
        if env["network_error"]:
            problem, kind = env["network_error"], "err"
            log.error("%s", env["network_error"])
        elif self.exe_problem:
            problem, kind = f"3proxy chưa dùng được: {self.exe_problem}", "err"
            log.error("3proxy.exe chua dung: %s", self.exe_problem)
        elif not self.admin:
            problem = ("Đang chạy không có quyền Admin nên chỉ xem và check live được. "
                       "Mở lại tool và chọn Yes ở hộp thoại quyền Admin để tạo, bật, tắt, xóa nhóm.")
            log.warning("Dang chay KHONG co quyen Admin.")
        if problem:
            self.banner.setText(problem)
            self.banner.setProperty("kind", kind)
            _repolish(self.banner)
            self.banner.show()
        else:
            self.banner.hide()

        # Chi tu bat cac nhom duoc chon trong Cai dat chung (neu cong tac dang bat)
        self.run_bg(self.hub.startup_groups, on_done=self._on_startup_done,
                    on_fail=self._on_startup_failed, on_progress=self._on_progress)
        self._update_actions()

    def _on_startup_done(self, res):
        if not self.autostart_on:
            log.info("Tu bat nhom khi mo tool: dang TAT (doi trong Cai dat).")
        started = 0
        for name, action, err in res:
            if action == "started":
                started += 1
                log.info("Tu bat nhom '%s' khi mo tool", name)
            elif action == "restarted":
                log.info("Khoi dong lai nhom '%s' de ap dung cau hinh moi", name)
            elif action == "off":
                log.info("Nhom '%s' khong nam trong danh sach tu bat -> de o trang thai tat", name)
            elif action == "failed":
                log.error("Khong tu bat duoc nhom '%s': %s", name, err)
        if started:
            self.notify(f"Đã tự bật {started} nhóm")
        self._watchdog_ready = True
        self.refresh(reload_proxies=True)

    def _on_startup_failed(self, msg):
        log.error("Khoi dong nhom khi mo tool that bai: %s", msg)
        self._watchdog_ready = True
        self.refresh(reload_proxies=True)

    def _watchdog(self):
        """Nhom dang 'bat' ma 3proxy chet bat ngo -> tu khoi dong lai, toi da 3 lan / 10 phut."""
        if not (self._watchdog_ready and self.admin and not self.exe_problem):
            return
        now = time.time()
        for gid, g in self.groups.items():
            if not g["enabled"] or g["running"] or gid in self.busy:
                continue
            tries = [x for x in self._restarts.get(gid, []) if now - x < 600]
            if len(tries) >= 3:
                if gid not in self._gave_up:
                    self._gave_up.add(gid)
                    log.error("Nhom '%s': 3proxy chet lien tuc, ngung tu khoi dong lai. "
                              "Xem data/groups/%d/3proxy.log roi bam Bat de thu lai.", g["name"], gid)
                continue
            tries.append(now)
            self._restarts[gid] = tries
            log.warning("3proxy cua nhom '%s' da dung bat ngo -> tu khoi dong lai (lan %d/3)",
                        g["name"], len(tries))
            self.group_task(gid, "Khởi động lại nhóm", "Đang khởi động lại", self.hub.enable_group,
                            gid, use_progress=True, quiet=True)

    # ------------------------------------------------------------------
    # Lam moi danh sach nhom
    # ------------------------------------------------------------------
    def refresh(self, reload_proxies: bool = False):
        if reload_proxies:
            self._reload_proxies = True
        if self._refreshing:
            self._refresh_again = True
            return
        self._refreshing = True

        def again():
            self._refreshing = False
            if self._refresh_again:
                self._refresh_again = False
                self.refresh()

        def done(groups):
            self.groups = {g["id"]: g for g in groups}
            self._render_groups()
            self._watchdog()
            again()

        def fail(msg):
            log.error("Lam moi that bai: %s", msg)
            again()

        self.run_bg(self.hub.groups, on_done=done, on_fail=fail)

    def group_state(self, g: dict) -> tuple[str, str]:
        if g["id"] in self.busy:
            return "busy", self.busy[g["id"]] + "…"
        if g["running"]:
            return "ok", "Đang chạy"
        if g["enabled"]:
            return "warn", "Lỗi"
        return "off", "Đã tắt"

    def selected_gid(self) -> int | None:
        it = self.glist.currentItem()
        v = it.data(ROLE) if it is not None else None
        return v if isinstance(v, int) else None

    SECTIONS = (("ok", "Đang chạy"), ("warn", "Cần xử lý"), ("busy", "Đang xử lý"), ("off", "Đã tắt"))

    def _group_layout(self) -> list:
        """Thu tu dong trong danh sach: tieu de muc (str) + id nhom (int)."""
        rows = []
        for key, title in self.SECTIONS:
            ids = [gid for gid, g in self.groups.items() if self.group_state(g)[0] == key]
            if ids:
                rows.append(title)
                rows.extend(ids)
        return rows

    def _row_of(self, gid) -> int:
        try:
            return self._list_ids.index(gid)
        except ValueError:
            return -1

    def _render_groups(self):
        rows = self._group_layout()
        want = self._pending_select if self._pending_select in self.groups else None
        if want is not None:
            self._pending_select = None
        if rows != self._list_ids:
            keep = want if want is not None else self.selected_gid()
            self.glist.blockSignals(True)
            self.glist.clear()
            for r in rows:
                it = QListWidgetItem()
                it.setData(ROLE, r)
                if isinstance(r, str):
                    it.setFlags(Qt.ItemFlag.NoItemFlags)
                self.glist.addItem(it)
            self._list_ids = rows
            row = self._row_of(keep)
            if row < 0:
                row = next((i for i, r in enumerate(rows) if isinstance(r, int)), -1)
            if row >= 0:
                self.glist.setCurrentRow(row)
            self.glist.blockSignals(False)
        else:
            if want is not None:
                self.glist.blockSignals(True)
                self.glist.setCurrentRow(self._row_of(want))
                self.glist.blockSignals(False)
            self.glist.viewport().update()

        now = self.selected_gid()
        if now != self._shown_gid or self._reload_proxies:
            self._reload_proxies = False
            self._show_group(now)
        else:
            self._update_header(now)
        running = sum(1 for g in self.groups.values() if g["running"])
        total = sum(g["total"] for g in self.groups.values())
        self.side_summary.setText(f"{running}/{len(self.groups)} nhóm đang chạy, {total} proxy"
                                  if self.groups else "")
        self._update_actions()

    def _on_group_selected(self):
        self._show_group(self.selected_gid())
        self._update_actions()

    # ------------------------------------------------------------------
    # Chi tiet nhom
    # ------------------------------------------------------------------
    def _show_group(self, gid):
        self._shown_gid = gid
        if gid is None or gid not in self.groups:
            self.stack.setCurrentIndex(0)
            self.ptable.setRowCount(0)
            self._proxy_rows = {}
            return
        self.stack.setCurrentIndex(1)
        self._update_header(gid)
        self._load_proxies(gid)

    def _update_header(self, gid):
        g = self.groups.get(gid)
        if not g:
            return
        key, label = self.group_state(g)
        self.g_title.setText(g["name"])
        self.g_pill.setText(label)
        self.g_pill.setProperty("state", key)
        _repolish(self.g_pill)
        if g["listen_ip"] == "0.0.0.0":
            access = f"{g['host']} (cả mạng LAN)"
        else:
            access = f"{g['host']} (chỉ máy này)"
        if g["username"]:
            access += f", user {g['username']}"
        ports = f"Cổng {g['port_min']}–{g['port_max']}" if g["total"] else "Không có cổng"
        self.g_meta.setText("  ·  ".join([f"{PROTOCOLS[g['protocol']]}", access, ports]))
        self.g_meta.setToolTip(f"Tạo lúc {_time(g['created_at'])}")
        if g["last_error"] and not g["running"]:
            self.g_pill.setToolTip(f"Lỗi gần nhất: {g['last_error']}")
        else:
            self.g_pill.setToolTip("")

    def _load_proxies(self, gid: int):
        proxies = self.hub.store.proxies(gid)
        self._last_check_ts = None
        self.ptable.setRowCount(len(proxies))
        self._proxy_rows = {}
        for row, p in enumerate(proxies):
            self._proxy_rows[p["id"]] = row
            port = QTableWidgetItem(str(p["port"]))
            port.setFont(mono_font())
            self.ptable.setItem(row, 0, port)
            self.ptable.setItem(row, 1, QTableWidgetItem(p["ipv6"]))
            self._fill_check(row, p["alive"], p["latency_ms"], p["seen_ip"], p["error"],
                             p["ipv6"], p["last_check"])
        self._update_chips()
        self._apply_filter()

    def _fill_check(self, row, alive, ms, seen, error, ipv6_addr, ts):
        if alive is None:
            status = "unknown"
        elif alive:
            status = "alive" if seen == ipv6_addr else "mismatch"
        else:
            status = "dead"
        badge = QTableWidgetItem(PROXY_STATUS[status][1])
        badge.setData(ROLE, status)
        if error:
            badge.setToolTip(error)
        elif status == "mismatch":
            badge.setToolTip("Proxy sống nhưng web nhìn thấy IP khác IPv6 của cổng này")
        elif ts and alive is not None:
            badge.setToolTip(f"Kiểm tra lúc {_time(ts)}")
        self.ptable.setItem(row, 2, badge)

        lat = QTableWidgetItem(f"{ms} ms" if ms is not None else "–")
        lat.setTextAlignment(RIGHT_V)
        self.ptable.setItem(row, 3, lat)

        if status == "alive":
            # Khop -> khong lap lai ca dia chi dai (bi cat chu), de IP day du o tooltip
            seen_item = QTableWidgetItem("Khớp IPv6 đi ra")
            seen_item.setForeground(QBrush(QColor(self.t["muted"])))
            seen_item.setToolTip(seen)
        else:
            seen_item = QTableWidgetItem(seen or (error or "–"))
            if error:
                seen_item.setForeground(QBrush(QColor(self.t["bad_fg"])))
                seen_item.setToolTip(error)
            elif status == "mismatch":
                seen_item.setForeground(QBrush(QColor(self.t["warn_fg"])))
                seen_item.setToolTip(f"Web nhìn thấy {seen}, khác IPv6 của cổng này")
            elif not seen:
                seen_item.setForeground(QBrush(QColor(self.t["faint"])))
        self.ptable.setItem(row, 4, seen_item)
        if alive is not None and ts and (self._last_check_ts is None or ts > self._last_check_ts):
            self._last_check_ts = ts
        when = QTableWidgetItem(_time(ts))
        when.setForeground(QBrush(QColor(self.t["muted"])))
        self.ptable.setItem(row, 5, when)

    def _update_proxy_row(self, r: dict):
        row = self._proxy_rows.get(r["id"])
        if row is None:
            return
        ip_item = self.ptable.item(row, 1)
        self._fill_check(row, r["alive"], r["ms"], r["seen_ip"], r["error"],
                         ip_item.text() if ip_item else None, time.time())
        self._update_chips()
        self._apply_filter()

    def _row_status(self, row: int) -> str:
        it = self.ptable.item(row, 2)
        return (it.data(ROLE) if it is not None else None) or "unknown"

    def _update_chips(self):
        counts = {"all": self.ptable.rowCount(), "alive": 0, "dead": 0, "unknown": 0}
        for row in range(self.ptable.rowCount()):
            s = self._row_status(row)
            counts["alive" if s in ("alive", "mismatch") else s] += 1
        names = {"all": "Tất cả", "alive": "Sống", "dead": "Chết", "unknown": "Chưa kiểm tra"}
        for key, b in self.chips.items():
            b.setText(f"{names[key]}  {counts[key]}")
        # dong thong ke trong the tong quan: do tre trung binh cua proxy song + gio check
        lats = []
        for row in range(self.ptable.rowCount()):
            if self._row_status(row) in ("alive", "mismatch"):
                txt = (self.ptable.item(row, 3).text() if self.ptable.item(row, 3) else "")
                if txt.endswith(" ms"):
                    lats.append(int(txt[:-3]))
        parts = []
        if lats:
            parts.append(f"Độ trễ trung bình  {round(sum(lats) / len(lats))} ms")
        if self._last_check_ts:
            parts.append(f"Check lúc {datetime.fromtimestamp(self._last_check_ts).strftime('%H:%M')}")
        self.donut.set_values(counts["alive"], counts["all"], counts["all"] - counts["unknown"] > 0)
        self.g_stats.setText("     ".join(parts) if parts else "Chưa check live trong phiên này")

    def _on_filter(self, idx: int):
        self._filter = ["all", "alive", "dead", "unknown"][idx]
        self._apply_filter()

    def _apply_filter(self):
        for row in range(self.ptable.rowCount()):
            s = self._row_status(row)
            group = "alive" if s in ("alive", "mismatch") else s
            self.ptable.setRowHidden(row, self._filter != "all" and group != self._filter)

    def _update_actions(self):
        gid = self.selected_gid()
        g = self.groups.get(gid) if gid is not None else None
        free = g is not None and gid not in self.busy
        # Qt bat buoc kieu bool -> ep bool() het
        self.btn_create.setEnabled(bool(self.admin))
        self.btn_create_empty.setEnabled(bool(self.admin))
        if g is not None and g["running"]:
            self.btn_toggle.setText("Tắt nhóm")
            self.btn_toggle.setIcon(make_icon("power", self.t["text"]))
            self.btn_check.setText("Check live")
            self.btn_check.setIcon(make_icon("pulse", "#FFFFFF"))
        else:
            self.btn_toggle.setText("Bật lại" if g is not None and g["enabled"] else "Bật nhóm")
            self.btn_toggle.setIcon(make_icon("power", self.t["text"]))
            self.btn_check.setText("Check live")
            self.btn_check.setIcon(make_icon("pulse", "#FFFFFF"))
        self.btn_toggle.setProperty("kind", "" if g is not None and g["running"] else "accentOutline")
        _repolish(self.btn_toggle)
        can_merge = bool(self.admin and len(self.groups) >= 2 and not self.busy)
        self.btn_merge.setEnabled(can_merge)
        self.nav_merge.setEnabled(can_merge)
        self.admin_pill.setText("Quyền Admin" if self.admin else "Không có quyền Admin")
        self.admin_pill.setProperty("ok", bool(self.admin))
        _repolish(self.admin_pill)
        can_on = not self.exe_problem
        self.btn_toggle.setEnabled(bool(self.admin and free and (g["running"] or can_on)))
        self.btn_check.setEnabled(bool(free and g["running"]))
        self.btn_copy.setEnabled(g is not None)
        self.btn_delete.setEnabled(bool(self.admin and free))

    # ------------------------------------------------------------------
    # Menu chuot phai
    # ------------------------------------------------------------------
    def _group_menu(self, pos):
        item = self.glist.itemAt(pos)
        if item is None:
            return
        self.glist.setCurrentItem(item)
        g = self.groups.get(item.data(ROLE))
        if not g:
            return
        free = g["id"] not in self.busy
        m = QMenu(self)
        entries = [
            ("Bật nhóm", self.on_enable, self.admin and free and not g["running"] and not self.exe_problem),
            ("Tắt nhóm", self.on_disable, self.admin and free and (g["running"] or g["enabled"])),
            None,
            ("Check live", self.on_check, free and g["running"]),
            ("Sao chép proxy", self.on_copy, True),
            ("Gộp với nhóm khác…", self.on_merge, self.admin and len(self.groups) >= 2 and not self.busy),
            None,
            ("Xóa nhóm…", self.on_delete, self.admin and free),
        ]
        for e in entries:
            if e is None:
                m.addSeparator()
                continue
            a = m.addAction(e[0])
            a.setEnabled(bool(e[2]))
            a.triggered.connect(lambda _checked=False, s=e[1]: s())
        m.exec(self.glist.viewport().mapToGlobal(pos))

    def _proxy_menu(self, pos):
        row = self.ptable.rowAt(pos.y())
        if row < 0:
            return
        self.ptable.selectRow(row)
        m = QMenu(self)
        a1 = m.addAction("Sao chép proxy này")
        a1.triggered.connect(lambda _c=False: self._copy_row(row))
        a2 = m.addAction("Sao chép IPv6")
        a2.triggered.connect(lambda _c=False: self._copy_ipv6(row))
        m.exec(self.ptable.viewport().mapToGlobal(pos))

    def _copy_row(self, row: int):
        gid = self.selected_gid()
        if gid is None:
            return
        lines = self.hub.proxy_lines(gid)
        if 0 <= row < len(lines):
            QGuiApplication.clipboard().setText(lines[row])
            self.notify(f"Đã chép {lines[row]}")

    def _copy_ipv6(self, row: int):
        it = self.ptable.item(row, 1)
        if it is not None:
            QGuiApplication.clipboard().setText(it.text())
            self.notify("Đã chép IPv6")

    # ------------------------------------------------------------------
    # Thao tac
    # ------------------------------------------------------------------
    def on_create(self):
        n = len(self.groups) + 1
        names = {g["name"].lower() for g in self.groups.values()}
        while f"nhóm {n}" in names:
            n += 1
        dlg = CreateGroupDialog(self, f"Nhóm {n}", self.hub.suggest_port())
        if not dlg.exec():
            return
        v = dlg.values()
        if v["enable"] and self.exe_problem:
            QMessageBox.warning(self, "3proxy chưa dùng được",
                                f"{self.exe_problem}\n\nNhóm sẽ được tạo ở trạng thái tắt.")
            v["enable"] = False
        log.info("Dang tao nhom '%s' (%d proxy)...", v["name"], v["count"])
        self.btn_create.setEnabled(False)

        def done(gid):
            self._pending_select = gid
            self.refresh(reload_proxies=True)
            self.notify(f"Đã tạo nhóm {v['name']}")

        def fail(msg):
            self._update_actions()
            log.error("Tao nhom that bai: %s", msg)
            QMessageBox.warning(self, "Tạo nhóm không thành công", msg)
            self.refresh()

        self.run_bg(self.hub.create_group, **v, on_done=done, on_fail=fail,
                    on_progress=self._on_progress)

    def on_merge(self):
        if not self.admin:
            QMessageBox.warning(self, "Cần quyền Admin", "Mở tool bằng quyền Admin để gộp nhóm.")
            return
        if len(self.groups) < 2:
            self.notify("Cần ít nhất 2 nhóm để gộp", "warn")
            return
        if self.busy:
            self.notify("Đợi các thao tác đang chạy xong rồi gộp", "warn")
            return
        dlg = MergeDialog(self, self.selected_gid())
        if not dlg.exec():
            return
        v = dlg.values()
        for gid in v["gids"]:
            self.busy[gid] = "Đang gộp"
        self._render_groups()
        log.info("Dang gop %d nhom thanh '%s' (giu %d proxy)...", len(v["gids"]), v["name"],
                 len(v["keep_ids"]))

        def end():
            for gid in v["gids"]:
                self.busy.pop(gid, None)

        def done(new_gid):
            end()
            self._pending_select = new_gid
            self.refresh(reload_proxies=True)
            self.notify(f"Đã gộp thành {v['name']} ({len(v['keep_ids'])} proxy)")

        def fail(msg):
            end()
            log.error("Gop nhom that bai: %s", msg)
            QMessageBox.warning(self, "Gộp nhóm không thành công", msg)
            self.refresh(reload_proxies=True)

        self.run_bg(self.hub.merge_groups, v["gids"], v["keep_ids"], v["name"], v["base_gid"],
                    on_done=done, on_fail=fail, on_progress=self._on_progress)

    def on_toggle(self):
        g = self.groups.get(self.selected_gid())
        if g is None:
            return
        if g["running"]:
            self.on_disable()
        else:
            self.on_enable()

    def on_enable(self):
        gid = self.selected_gid()
        if gid is None:
            return
        if self.exe_problem:
            QMessageBox.warning(self, "3proxy chưa dùng được", self.exe_problem)
            return
        self._restarts.pop(gid, None)      # bat tay -> watchdog dem lai tu dau
        self._gave_up.discard(gid)
        name = self.groups[gid]["name"]
        self.group_task(gid, "Bật nhóm", "Đang bật", self.hub.enable_group, gid, use_progress=True,
                        success=lambda _r: self.notify(f"Đã bật {name}"))

    def on_disable(self):
        gid = self.selected_gid()
        if gid is None:
            return
        name = self.groups[gid]["name"]
        self.group_task(gid, "Tắt nhóm", "Đang tắt", self.hub.disable_group, gid,
                        success=lambda _r: self.notify(f"Đã tắt {name}"))

    def on_check(self):
        gid = self.selected_gid()
        if gid is None:
            return
        g = self.groups[gid]
        log.info("Check live nhom '%s' (%d proxy)...", g["name"], g["total"])

        def report(r):
            text = f"{r['alive']}/{r['total']} proxy sống"
            if r["mismatch"]:
                text += f", {r['mismatch']} ra sai IP"
            self.notify(text, "ok" if r["alive"] == r["total"] and not r["mismatch"] else "warn")

        self.group_task(gid, "Check live", "Đang check", self._check_with_progress, gid,
                        use_progress=True, success=report)

    def _check_with_progress(self, gid, progress=None):
        return self.hub.check_group(gid, on_result=progress)

    def on_copy(self):
        gid = self.selected_gid()
        if gid is None:
            return
        lines = self.hub.proxy_lines(gid)
        QGuiApplication.clipboard().setText("\n".join(lines))
        fmt = "host:port:user:pass" if self.groups[gid]["username"] else "host:port"
        log.info("Da chep %d proxy (%s) vao clipboard", len(lines), fmt)
        self.notify(f"Đã chép {len(lines)} proxy")

    def on_delete(self):
        gid = self.selected_gid()
        if gid is None:
            return
        g = self.groups[gid]
        r = QMessageBox.question(
            self, "Xóa nhóm vĩnh viễn",
            f"Xóa nhóm {g['name']} ({g['total']} proxy)?\n\n"
            "3proxy của nhóm sẽ dừng, các IPv6 bị gỡ khỏi card mạng và nhóm bị xóa khỏi dữ liệu. "
            "Không thể hoàn tác.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if r == QMessageBox.StandardButton.Yes:
            name = g["name"]
            self.group_task(gid, "Xóa nhóm", "Đang xóa", self.hub.delete_group, gid,
                            success=lambda _r: self.notify(f"Đã xóa {name}"))

    def closeEvent(self, event):
        if self.busy:
            r = QMessageBox.question(self, "Còn thao tác đang chạy",
                                     "Thoát bây giờ có thể để nhóm ở trạng thái dở dang. Vẫn thoát?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self._save_layout()
        running = sum(1 for g in self.groups.values() if g["running"])
        if running:
            log.info("Thoat. %d nhom van chay nen (3proxy doc lap voi cua so).", running)
        event.accept()


# ======================================================================
# Khoi dong
# ======================================================================
def relaunch_as_admin() -> bool:
    """Mo lai chinh tool voi quyen Admin (Windows hien hop thoai UAC)."""
    if settings.is_frozen():
        # ban .exe: mo lai chinh file .exe
        exe = os.path.abspath(sys.argv[0])
        params, cwd = "", os.path.dirname(exe)
    else:
        # chay tu ma nguon: mo lai bang pythonw.exe (khong hien cua so den) + app.py
        exe = sys.executable
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pyw):
            exe = pyw
        script = os.path.abspath(__file__)
        params, cwd = f'"{script}"', os.path.dirname(script)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, cwd, 1)
    return rc > 32


def require_admin() -> bool:
    """Tool BAT BUOC chay bang quyen Administrator.
    True  = dang co quyen Admin -> mo tool.
    False = dong ban nay (da mo lai ban co quyen Admin, hoac nguoi dung chon Thoat)."""
    if os.name != "nt" or settings.dry_run() or ipv6.is_admin():
        return True
    refused = False
    while True:
        box = QMessageBox()
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Cần quyền Administrator")
        if refused:
            box.setText("Windows chưa cấp quyền Administrator cho V6Gate.")
            box.setInformativeText("Có thể bạn đã chọn No ở hộp thoại của Windows. "
                                   "Tool không chạy được nếu thiếu quyền Admin.")
        else:
            box.setText("V6Gate cần quyền Administrator để chạy.")
            box.setInformativeText(
                "Tool phải gán và gỡ địa chỉ IPv6 trên card mạng và cấu hình Windows Firewall, "
                "các việc này chỉ làm được với quyền Admin.\n\n"
                "Bấm \"Mở bằng quyền Admin\", sau đó chọn Yes ở hộp thoại của Windows.")
        ok = box.addButton("Mở bằng quyền Admin", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Thoát", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(ok)
        box.exec()
        if box.clickedButton() != ok:
            log.info("Khong mo tool: nguoi dung chon Thoat (chua co quyen Admin).")
            return False
        if relaunch_as_admin():
            return False          # ban co quyen Admin da mo, dong ban nay
        refused = True            # Windows tu choi (bam No o UAC) -> hoi lai


def main():
    settings.write_default_if_missing()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont("Segoe UI")
    font.setPointSizeF(9)
    app.setFont(font)
    theme = str(QSettings("V6Gate", "V6Gate").value("theme", "light"))
    app.setStyleSheet(qss(THEMES.get(theme, THEMES["light"])))
    bridge = LogBridge()
    setup_logging(bridge)

    def excepthook(t, v, tb):
        msg = "".join(traceback.format_exception(t, v, tb))
        log.error("Loi khong mong doi:\n%s", msg)
        QMessageBox.critical(None, "Lỗi", f"{v}\n\nChi tiết đã ghi vào data/app.log")
    sys.excepthook = excepthook

    app.setWindowIcon(QIcon(make_logo(64, THEMES.get(theme, THEMES["light"]))))
    if not require_admin():
        return

    hub = V6Gate()
    win = MainWindow(hub, bridge)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
