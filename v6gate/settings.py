"""Cau hinh chung: gia tri mac dinh + ghi de bang settings.json o thu muc goc du an.

Cac thong so rieng tung nhom (giao thuc, cong, user/pass...) luu trong database.
"""
import json
import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """True khi dang chay ban .exe da build (Nuitka gan __compiled__, PyInstaller gan sys.frozen)."""
    return "__compiled__" in globals() or bool(getattr(sys, "frozen", False))


# Thu muc goc: chay tu ma nguon -> thu muc du an; ban .exe -> thu muc chua file .exe.
# data/, settings.json, bin/3proxy.exe luon nam canh tool, khong bao gio o thu muc tam.
ROOT = Path(sys.argv[0]).resolve().parent if is_frozen() else Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SETTINGS_FILE = ROOT / "settings.json"

DEFAULTS = {
    # Duong dan toi 3proxy.exe ban x64 (github.com/3proxy/3proxy/releases -> 3proxy-x.y.z-x64.zip)
    "proxy_exe": "bin/3proxy.exe",
    # Ten card mang (vd "Ethernet"). null = tu do tim card co IPv6 cong khai
    "interface": None,
    # Dai /64 co dinh. null = tu suy ra moi lan bat nhom (nen de null vi nha mang co the doi dai)
    "prefix": None,
    "start_port": 20000,
    # DNS server phai la IPv4: cu phap 3proxy 'nserver <ip>[:port]' hieu sai dia chi IPv6
    # (dau ':'). DNS IPv4 van tra ve ban ghi IPv6 (AAAA) binh thuong.
    "dns": ["8.8.8.8", "1.1.1.1"],
    "check_url": "https://api64.ipify.org?format=json",
    "check_timeout": 15,
    "threads": 20,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if SETTINGS_FILE.exists():
        with open(SETTINGS_FILE, encoding="utf-8-sig") as f:
            user = json.load(f)
        cfg.update({k: v for k, v in user.items() if k in DEFAULTS})
    exe = Path(cfg["proxy_exe"])
    cfg["proxy_exe"] = str(exe if exe.is_absolute() else ROOT / exe)
    DATA.mkdir(exist_ok=True)
    return cfg


def write_default_if_missing() -> bool:
    if SETTINGS_FILE.exists():
        return False
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(DEFAULTS, f, indent=2, ensure_ascii=False)
    return True


def save_values(values: dict) -> None:
    """Ghi de mot so khoa vao settings.json, giu nguyen cac khoa khac."""
    data = {}
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
    data.update(values)
    tmp = SETTINGS_FILE.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, SETTINGS_FILE)


def dry_run() -> bool:
    """Che do chay thu: khong dong vao he thong, chi gia lap. Tu bat khi khong phai Windows."""
    return os.name != "nt" or os.environ.get("V6GATE_DRY_RUN") == "1"
