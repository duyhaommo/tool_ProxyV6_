"""V6Gate - ban dong lenh (de go loi). Giao dien chinh: chay app.py.

  python main.py env                         Card mang, dai /64, quyen Admin, 3proxy.exe
  python main.py groups                      Liet ke nhom
  python main.py show <nhom>                 Liet ke proxy trong nhom
  python main.py create <ten> <so_luong> [--socks] [--lan --user U --password P] [--port N] [--off]
  python main.py on <nhom> | off <nhom> | check <nhom> | delete <nhom>
<nhom> = so ID hoac ten nhom.
"""
import argparse
import logging
import sys

from v6gate import settings
from v6gate.service import PROTOCOLS, V6Gate


def _g(hub: V6Gate, key: str) -> int:
    g = hub.store.find_group(key)
    if not g:
        raise RuntimeError(f"Khong co nhom '{key}'.")
    return g["id"]


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings.write_default_if_missing()
    ap = argparse.ArgumentParser(description="V6Gate (dong lenh) - Claude - Duyhaommo. Giao dien: python app.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("env")
    sub.add_parser("groups")
    for c in ("show", "on", "off", "check", "delete"):
        sub.add_parser(c).add_argument("group")
    c = sub.add_parser("create")
    c.add_argument("name")
    c.add_argument("count", type=int)
    c.add_argument("--socks", action="store_true")
    c.add_argument("--lan", action="store_true")
    c.add_argument("--user", default="")
    c.add_argument("--password", default="")
    c.add_argument("--port", type=int)
    c.add_argument("--off", action="store_true", help="tao nhung chua bat")
    a = ap.parse_args()

    hub = V6Gate()
    try:
        if a.cmd == "env":
            for k, v in hub.environment().items():
                print(f"{k:<14}: {v}")
        elif a.cmd == "groups":
            for g in hub.groups():
                state = "CHAY" if g["running"] else ("LOI" if g["enabled"] else "TAT")
                print(f"#{g['id']:<3} {g['name']:<24} {PROTOCOLS[g['protocol']]:<7} "
                      f"{g['total']:>4} proxy  cong {g['port_min']}-{g['port_max']}  {state:<5} "
                      f"song {g['alive_count']}/{g['checked_count']}  {g['last_error'] or ''}")
        elif a.cmd == "show":
            gid = _g(hub, a.group)
            st = {None: "?", 1: "SONG", 0: "CHET"}
            for p in hub.store.proxies(gid):
                print(f"{p['port']:<7}{p['ipv6']:<42}{st[p['alive']]:<6}{p['latency_ms'] or '':>6} "
                      f"{p['error'] or ''}")
        elif a.cmd == "create":
            gid = hub.create_group(a.name, a.count, "socks5" if a.socks else "http",
                                   "0.0.0.0" if a.lan else "127.0.0.1", a.user, a.password,
                                   a.port, enable=not a.off, progress=print)
            print("\n".join(hub.proxy_lines(gid)))
        elif a.cmd == "on":
            hub.enable_group(_g(hub, a.group), progress=print)
        elif a.cmd == "off":
            hub.disable_group(_g(hub, a.group))
        elif a.cmd == "check":
            r = hub.check_group(_g(hub, a.group))
            print(f"{r['alive']}/{r['total']} song")
        elif a.cmd == "delete":
            hub.delete_group(_g(hub, a.group))
    except (RuntimeError, PermissionError, ValueError, OSError) as e:
        print(f"Loi: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
