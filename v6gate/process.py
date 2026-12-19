"""Quan ly tien trinh 3proxy. Tuong ung runtime.process_manager cua ProxifyHub.

Moi nhom = 1 tien trinh 3proxy rieng (giong ban goc: data/pids, data/proxy_configs/<nhom>).
3proxy chay thanh tien trinh RIENG (khong nap vao Python), giao tiep qua file .cfg.
Chay 3proxy KHONG can quyen Admin.
"""
import csv
import io
import os
import platform
import struct
import subprocess
import time
from pathlib import Path

from . import settings

_MACHINES = {0x8664: "x64", 0x14C: "x86 (32-bit)", 0xAA64: "ARM64"}


def exe_problem(exe: str) -> str | None:
    """Kiem tra 3proxy.exe co dung kien truc voi may khong. Tra ve mo ta loi hoac None."""
    if settings.dry_run():
        return None
    p = Path(exe)
    if not p.exists():
        return f"Chua co 3proxy.exe tai {p}. Tai 3proxy-x.y.z-x64.zip va chep 3proxy.exe vao day."
    try:
        with open(p, "rb") as f:
            head = f.read(4096)
        pe = struct.unpack_from("<I", head, 0x3C)[0]
        if head[:2] != b"MZ" or head[pe:pe + 4] != b"PE\0\0":
            return f"{p.name} khong phai file chuong trinh Windows hop le."
        machine = struct.unpack_from("<H", head, pe + 4)[0]
    except (OSError, struct.error):
        return f"Khong doc duoc {p}."
    host = platform.machine().upper()  # AMD64 / ARM64 / x86
    ok = {"AMD64": {0x8664, 0x14C}, "ARM64": {0xAA64, 0x8664, 0x14C}, "X86": {0x14C}}.get(host)
    if ok is not None and machine not in ok:
        return (f"3proxy.exe la ban {_MACHINES.get(machine, hex(machine))}, may ban la {host}. "
                "Hay tai ban 3proxy-x.y.z-x64.zip.")
    return None


def _read_pid(pidfile: Path) -> int | None:
    try:
        return int(pidfile.read_text().strip())
    except (OSError, ValueError):
        return None


def running_pids() -> set[int] | None:
    """PID cua moi tien trinh 3proxy.exe dang chay (1 lan goi tasklist cho tat ca nhom)."""
    if settings.dry_run():
        return None
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq 3proxy.exe", "/FO", "CSV", "/NH"],
                       capture_output=True, text=True, errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    pids = set()
    for row in csv.reader(io.StringIO(r.stdout)):
        if len(row) >= 2 and row[0].lower() == "3proxy.exe":
            try:
                pids.add(int(row[1]))
            except ValueError:
                pass
    return pids


def is_running(pidfile: Path, pids: set[int] | None = None) -> bool:
    pid = _read_pid(pidfile)
    if pid is None:
        return False
    if settings.dry_run():
        return True
    pids = running_pids() if pids is None else pids
    return pid in pids


def start(exe: str, cfg_path: Path, pidfile: Path, stderr_path: Path) -> int:
    if is_running(pidfile):
        return _read_pid(pidfile) or 0
    if settings.dry_run():
        pidfile.write_text("0")
        return 0
    problem = exe_problem(exe)
    if problem:
        raise RuntimeError(problem)
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    with open(stderr_path, "ab") as err:
        proc = subprocess.Popen([exe, str(cfg_path)], cwd=str(Path(exe).parent),
                                stdout=err, stderr=err, stdin=subprocess.DEVNULL,
                                creationflags=flags, close_fds=True)
    time.sleep(1.5)
    if proc.poll() is not None:
        tail = ""
        try:
            tail = stderr_path.read_text(errors="replace")[-400:].strip()
        except OSError:
            pass
        raise RuntimeError(f"3proxy thoat ngay (ma {proc.returncode}). {tail}")
    pidfile.write_text(str(proc.pid))
    return proc.pid


def stop(pidfile: Path) -> bool:
    pid = _read_pid(pidfile)
    if pid is None:
        return False
    if not settings.dry_run() and is_running(pidfile):
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        os.remove(pidfile)
    except OSError:
        pass
    return True
