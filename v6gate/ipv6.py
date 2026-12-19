"""Tang mang: tim dai IPv6, sinh dia chi ngau nhien, gan/go dia chi tren card mang.

Tuong ung module runtime.network_manager cua ProxifyHub.
Gan/go dia chi = thay doi cau hinh he thong -> CAN quyen Administrator.
"""
import ctypes
import ipaddress
import json
import logging
import random
import subprocess
import time

from . import settings

log = logging.getLogger("v6gate")

# Che do dry-run: gia lap tap dia chi dang gan tren card mang
_SIM_PRESENT: set[str] = set()


def is_admin() -> bool:
    if settings.dry_run():
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _ps(script: str) -> str:
    """Chay mot doan PowerShell, tra ve stdout."""
    r = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode != 0:
        detail = (r.stderr.strip() or r.stdout.strip() or "khong co thong bao chi tiet")[:500]
        first = script.strip().splitlines()[0][:80] if script.strip() else ""
        raise RuntimeError(f"PowerShell loi (ma {r.returncode}) khi chay '{first}': {detail}")
    return r.stdout


def _q(s: str) -> str:
    """Bao chuoi trong dau nhay don cua PowerShell."""
    return "'" + s.replace("'", "''") + "'"


def detect_global() -> list[dict]:
    """Liet ke IPv6 cong khai (global) do router cap qua Router Advertisement."""
    if settings.dry_run():
        return [{"interface": "Ethernet", "address": "2001:db8:abcd:12::10", "prefix_length": 64}]
    out = _ps(
        "Get-NetIPAddress -AddressFamily IPv6 -ErrorAction SilentlyContinue | "
        "Where-Object { $_.PrefixOrigin -eq 'RouterAdvertisement' } | "
        "Select-Object InterfaceAlias,IPAddress,PrefixLength | ConvertTo-Json -Compress"
    ).strip()
    if not out:
        return []
    rows = json.loads(out)
    rows = rows if isinstance(rows, list) else [rows]
    res = []
    for r in rows:
        ip = ipaddress.ip_address(r["IPAddress"])
        if ip.is_global:
            res.append({"interface": r["InterfaceAlias"], "address": str(ip),
                        "prefix_length": int(r["PrefixLength"])})
    return res


def resolve_network(cfg: dict) -> tuple[str, ipaddress.IPv6Network]:
    """Tra ve (ten card, dai /64) - uu tien gia tri trong settings."""
    iface, prefix = cfg.get("interface"), cfg.get("prefix")
    if iface and prefix:
        return iface, ipaddress.IPv6Network(prefix, strict=False)
    found = detect_global()
    if iface:
        found = [f for f in found if f["interface"] == iface]
    if not found:
        raise RuntimeError("Khong tim thay IPv6 cong khai tren card mang. Kiem tra 'ipconfig' "
                           "hoac dat 'interface' va 'prefix' trong settings.json.")
    f = found[0]
    net = ipaddress.IPv6Network(prefix or f"{f['address']}/64", strict=False)
    return iface or f["interface"], net


def random_address(net: ipaddress.IPv6Network, exclude: set[str]) -> str:
    """Giu nguyen 64 bit dau (cua nha mang), random 64 bit sau (phan minh tu chon)."""
    host_bits = 128 - net.prefixlen
    while True:
        suffix = random.getrandbits(host_bits)
        if suffix < 2:  # tranh dia chi mang (::0) va ::1 thuong danh cho router
            continue
        addr = str(net.network_address + suffix)
        if addr not in exclude:
            return addr


def present_addresses(interface: str) -> set[str]:
    if settings.dry_run():
        return set(_SIM_PRESENT)
    out = _ps(
        f"Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias {_q(interface)} "
        "-ErrorAction SilentlyContinue | Select-Object -ExpandProperty IPAddress\nexit 0"
    )
    res = set()
    for x in out.split():
        try:
            res.add(str(ipaddress.ip_address(x.strip().split("%")[0])))
        except ValueError:
            pass
    return res


def duplicate_addresses(interface: str, addrs: list[str], wait: bool = False) -> set[str]:
    """Dia chi nao trong addrs bi Windows danh dau 'Duplicate' (DAD: may khac trong mang
    dang dung dia chi do). wait=True: doi DAD chay xong (~1s) sau khi vua gan."""
    if not addrs or settings.dry_run():
        return set()
    if wait:
        time.sleep(1.5)
    out = _ps(
        f"Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias {_q(interface)} "
        "-ErrorAction SilentlyContinue | Where-Object { $_.AddressState -eq 'Duplicate' } | "
        "Select-Object -ExpandProperty IPAddress\nexit 0"
    )
    dup = set()
    for x in out.split():
        try:
            dup.add(str(ipaddress.ip_address(x.strip().split("%")[0])))
        except ValueError:
            pass
    return dup & set(addrs)


def _add_chunk(interface: str, addrs: list[str], prefix_len: int) -> list[str]:
    if settings.dry_run():
        _SIM_PRESENT.update(addrs)
        return []
    lines = [f"$fail=@(); $a={_q(interface)}"]
    for ip in addrs:
        lines.append(
            f"try {{ New-NetIPAddress -InterfaceAlias $a -IPAddress {_q(ip)} -PrefixLength {prefix_len} "
            f"-SkipAsSource $true -PolicyStore ActiveStore -ErrorAction Stop | Out-Null }} "
            f"catch {{ $fail += {_q(ip)} }}"
        )
    lines.append("$fail -join ','")
    out = _ps("\n".join(lines)).strip()
    return [x for x in out.split(",") if x]


def add_addresses(interface: str, addrs: list[str], prefix_len: int = 64,
                  progress=None, chunk: int = 50) -> list[str]:
    """Gan dia chi theo tung lo 50 cai. Tra ve danh sach dia chi gan loi.

    -SkipAsSource: Windows KHONG dung cac dia chi nay cho luu luong binh thuong cua may,
                   chi chuong trinh nao bind dung dia chi (3proxy) moi dung.
    -PolicyStore ActiveStore: chi ton tai den khi khoi dong lai may (an toan, tu sach).
    """
    failed: list[str] = []
    for i in range(0, len(addrs), chunk):
        failed += _add_chunk(interface, addrs[i:i + chunk], prefix_len)
        if progress and len(addrs) > chunk:
            progress(f"Da gan {min(i + chunk, len(addrs))}/{len(addrs)} IPv6")
    return failed


def remove_addresses(addrs: list[str]) -> set[str]:
    """Go cac IPv6 khoi card mang. Dia chi KHONG con tren card (vd da go khi Tat nhom, hoac
    da mat sau khi khoi dong lai may) duoc bo qua, khong tinh la loi.
    Tra ve tap dia chi van con tren card sau khi go (binh thuong la rong)."""
    if not addrs:
        return set()
    if settings.dry_run():
        _SIM_PRESENT.difference_update(addrs)
        return set()
    for i in range(0, len(addrs), 100):
        lines = ["$ErrorActionPreference = 'SilentlyContinue'"]
        lines += [f"Remove-NetIPAddress -IPAddress {_q(ip)} -Confirm:$false"
                  for ip in addrs[i:i + 100]]
        # Truoc day: dia chi cuoi khong ton tai -> PowerShell tra ma thoat 1 (du da im loi)
        # -> tool tuong la loi va dung luon viec Xoa nhom. Ket thuc bang exit 0 de tranh.
        lines.append("exit 0")
        _ps("\n".join(lines))
    return leftover_addresses(addrs)


def leftover_addresses(addrs: list[str]) -> set[str]:
    """Nhung dia chi trong addrs van con tren bat ky card mang nao."""
    if not addrs:
        return set()
    if settings.dry_run():
        return set(addrs) & _SIM_PRESENT
    out = _ps("$ErrorActionPreference = 'SilentlyContinue'\n"
              "Get-NetIPAddress -AddressFamily IPv6 | Select-Object -ExpandProperty IPAddress\n"
              "exit 0")
    present = set()
    for x in out.split():
        try:
            present.add(str(ipaddress.ip_address(x.strip().split("%")[0])))
        except ValueError:
            pass
    return present & set(addrs)
