"""Sinh file cau hinh 3proxy cho 1 nhom. Tuong ung utils.static_config_writer cua ProxifyHub.

Moi proxy = 1 dong:  proxy|socks -6 -n -a -p<cong> -i<IP nhan> -e<IPv6 di ra>
"""
import ipaddress
import os
from pathlib import Path

BAD_CRED_CHARS = set(': "#\t\'\\')


def validate_credentials(user: str, pwd: str) -> None:
    for s in (user, pwd):
        if any(ch in BAD_CRED_CHARS or ord(ch) > 126 for ch in s):
            raise ValueError("Username/password chi dung chu khong dau, so va ky hieu thong thuong "
                             "(khong dung dau ':', dau cach, dau nhay, '#', '\\').")


DEFAULT_DNS = ["8.8.8.8", "1.1.1.1"]


def dns_servers(dns: list[str]) -> list[str]:
    """Chi giu DNS IPv4. 'nserver 2001:4860::8888' bi 3proxy doc nham phan sau dau ':' la cong
    -> moi request deu loi 100 (khong phan giai duoc ten mien). Ban settings.json cu co DNS IPv6."""
    ok = []
    for d in dns or []:
        try:
            if ipaddress.ip_address(d.strip()).version == 4:
                ok.append(d.strip())
        except ValueError:
            pass
    return ok or DEFAULT_DNS


def _p(path: Path) -> str:
    # 3proxy doc duong dan co dau cach neu nam trong "..."; dung / cho an toan tren Windows
    return '"' + str(path).replace("\\", "/") + '"'


def render(group: dict, proxies: list[dict], dns: list[str], log_path: Path) -> str:
    listen = group["listen_ip"]
    user, pwd = group.get("username") or "", group.get("password") or ""
    validate_credentials(user, pwd)
    service = {"http": "proxy", "socks5": "socks"}[group["protocol"]]

    # Chi ghi ID (khong ghi ten nhom): ten co the co dau tieng Viet, file cfg giu thuan ASCII
    out = [f"# Nhom #{group['id']} - sinh tu dong boi V6Gate, dung sua tay"]
    out += [f"nserver {d}" for d in dns_servers(dns)]
    out += ["nscache 65536", f"log {_p(log_path)} D", "rotate 3", ""]

    if user and pwd:
        out += [f"users {user}:CL:{pwd}", "auth strong", f"allow {user}"]
    elif ipaddress.ip_address(listen).is_loopback:
        out += ["auth iponly", "allow * 127.0.0.1"]
    else:
        raise ValueError("Nhom mo ra mang LAN thi bat buoc co username/password "
                         "(tranh tao open proxy ai cung dung duoc).")

    for p in sorted(proxies, key=lambda x: x["port"]):
        # -6: phan giai ten mien sang IPv6 | -n: tat NTLM | -a: an danh (khong lo header proxy)
        out.append(f"{service} -6 -n -a -p{p['port']} -i{listen} -e{p['ipv6']}")
    out.append("")
    return "\n".join(out)


def write_atomic(path: Path, text: str) -> None:
    """Ghi ra file tam roi doi ten: khong bao gio de lai file ghi do dang."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="ascii", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)
