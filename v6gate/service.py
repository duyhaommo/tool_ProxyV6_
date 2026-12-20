"""Dieu phoi theo NHOM proxy. Tuong ung services.static_proxy_service + runtime.group_lifecycle.

Vong doi 1 nhom:
  tao      -> luu vao DB (chua dong vao he thong)
  bat      -> (2) gan IPv6 + (1) sinh .cfg -> (3) chay 3proxy rieng cua nhom   [Admin]
  tat      -> dung 3proxy cua nhom + go IPv6 (giu nguyen cong & IPv6 trong DB de bat lai) [Admin]
  xoa      -> tat + xoa khoi DB + xoa thu muc cua nhom (vinh vien)          [Admin]
"""
import ipaddress
import logging
import shutil
import socket
import threading
from collections import defaultdict
from types import SimpleNamespace

from . import cfgwriter, checker, firewall, ipv6, process, settings
from .store import Store

log = logging.getLogger("v6gate")

GROUPS_DIR = settings.DATA / "groups"
# Ten file du lieu: giu "proxyhub.db" cua ban cu; neu may da dung "v6gate.db" thi doc file do
DB = settings.DATA / "proxyhub.db"
if not DB.exists() and (settings.DATA / "v6gate.db").exists():
    DB = settings.DATA / "v6gate.db"
PROTOCOLS = {"http": "HTTP", "socks5": "SOCKS5"}


def _need_admin(action: str) -> None:
    if not ipv6.is_admin():
        raise PermissionError(f"'{action}' can quyen Administrator (gan/go IPv6 tren card mang). "
                              "Hay mo lai tool bang quyen Admin.")


def lan_ipv4() -> str:
    """IPv4 LAN cua may (khong gui goi tin nao, chi hoi bang dinh tuyen)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class ProxyHub:
    def __init__(self):
        self.cfg = settings.load()
        GROUPS_DIR.mkdir(parents=True, exist_ok=True)
        self.store = Store(DB)
        # RLock: cung 1 luong co the vao lai (startup_groups giu khoa roi goi enable_group)
        self._locks = defaultdict(threading.RLock)
        self._lan = lan_ipv4()
        self._fw_done = False

    def _remove_ips(self, addrs) -> None:
        """Go IPv6 kieu 'co gang het suc': go khong duoc cung KHONG lam hong viec Tat/Xoa nhom
        (IPv6 gan bang ActiveStore se tu mat khi khoi dong lai may)."""
        addrs = list(addrs)
        if not addrs:
            return
        try:
            left = ipv6.remove_addresses(addrs)
            if left:
                log.warning("Con %d IPv6 chua go duoc khoi card mang (se tu mat khi khoi dong lai may)",
                            len(left))
        except Exception as e:
            log.warning("Khong go duoc IPv6: %s (se tu mat khi khoi dong lai may)", e)

    def _ensure_firewall(self) -> None:
        """Mo Windows Firewall cho 3proxy (chi may trong cung mang LAN). Lam 1 lan moi phien."""
        if self._fw_done:
            return
        try:
            removed = firewall.allow_lan(self.cfg["proxy_exe"])
            self._fw_done = True
            log.info("Windows Firewall: cho phep may trong mang LAN ket noi 3proxy%s",
                     f" (da go {removed} luat CHAN cu)" if removed else "")
        except Exception as e:
            log.warning("Khong cau hinh duoc Windows Firewall cho 3proxy: %s. May khac trong mang "
                        "co the khong ket noi duoc nhom LAN.", e)

    # ---------- tien ich ----------
    @staticmethod
    def paths(gid: int) -> SimpleNamespace:
        d = GROUPS_DIR / str(gid)
        d.mkdir(parents=True, exist_ok=True)
        return SimpleNamespace(dir=d, cfg=d / "3proxy.cfg", pid=d / "3proxy.pid",
                               log=d / "3proxy.log", err=d / "3proxy.stderr.log")

    def network(self) -> tuple[str, ipaddress.IPv6Network]:
        """Luon do lai (nha mang co the doi dai /64 khi modem khoi dong lai)."""
        iface, net = ipv6.resolve_network(self.cfg)
        self.store.set_meta("interface", iface)
        self.store.set_meta("prefix", str(net))
        return iface, net

    def _port_free(self, listen_ip: str, port: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((listen_ip, port))
                return True
            except OSError:
                return False

    def _group(self, gid: int) -> dict:
        g = self.store.get_group(gid)
        if not g:
            raise RuntimeError(f"Khong tim thay nhom #{gid}.")
        return g

    def host_for(self, group: dict) -> str:
        return self._lan if group["listen_ip"] == "0.0.0.0" else group["listen_ip"]

    def proxy_lines(self, gid: int) -> list[str]:
        """Danh sach proxy de sao chep: host:port hoac host:port:user:pass."""
        g = self._group(gid)
        host, auth = self.host_for(g), ""
        if g["username"] and g["password"]:
            auth = f":{g['username']}:{g['password']}"
        return [f"{host}:{p['port']}{auth}" for p in self.store.proxies(gid)]

    # ---------- thong tin ----------
    def environment(self) -> dict:
        info = {"admin": ipv6.is_admin(), "dry_run": settings.dry_run(),
                "exe_problem": process.exe_problem(self.cfg["proxy_exe"]),
                "interface": None, "prefix": None, "network_error": None}
        try:
            info["interface"], net = self.network()
            info["prefix"] = str(net)
        except Exception as e:
            info["network_error"] = str(e)
        return info

    def groups(self) -> list[dict]:
        pids = process.running_pids()
        res = []
        for g in self.store.list_groups():
            g["running"] = process.is_running(self.paths(g["id"]).pid, pids)
            g["host"] = self.host_for(g)
            res.append(g)
        return res

    def suggest_port(self) -> int:
        used = self.store.all_ports()
        return max(used) + 1 if used else int(self.cfg["start_port"])

    # ---------- tao ----------
    def create_group(self, name: str, count: int, protocol: str = "http",
                     listen_ip: str = "127.0.0.1", username: str = "", password: str = "",
                     start_port: int | None = None, enable: bool = True, progress=None) -> int:
        name = (name or "").strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("Ten nhom phai dai 1-60 ky tu.")
        if self.store.name_exists(name):
            raise ValueError(f"Da co nhom ten '{name}'.")
        if not 1 <= int(count) <= 1000:
            raise ValueError("So luong proxy phai tu 1 den 1000.")
        if protocol not in PROTOCOLS:
            raise ValueError("Giao thuc phai la http hoac socks5.")
        ip = ipaddress.ip_address(listen_ip)
        if ip.version != 4:
            raise ValueError("Dia chi nhan ket noi phai la IPv4 (127.0.0.1 hoac 0.0.0.0).")
        username, password = (username or "").strip(), (password or "").strip()
        if bool(username) != bool(password):
            raise ValueError("Nhap ca username lan password, hoac de trong ca hai.")
        cfgwriter.validate_credentials(username, password)
        if not ip.is_loopback and not username:
            raise ValueError("Mo cho mang LAN thi bat buoc dat username/password.")

        _, net = self.network()
        used_ports, used_ips = self.store.all_ports(), self.store.all_ipv6()
        port = int(start_port or self.suggest_port())
        rows = []
        while len(rows) < count:
            if port > 65535:
                raise RuntimeError("Khong du cong trong (vuot 65535). Chon cong bat dau nho hon.")
            if port not in used_ports and self._port_free(listen_ip, port):
                addr = ipv6.random_address(net, used_ips)
                used_ips.add(addr)
                rows.append((port, addr))
            port += 1

        gid = self.store.create_group(name, protocol, listen_ip, username, password, rows)
        log.info("Tao nhom '%s' (#%d): %d proxy %s, cong %d-%d", name, gid, len(rows),
                 PROTOCOLS[protocol], rows[0][0], rows[-1][0])
        if enable:
            self.enable_group(gid, progress)
        return gid

    # ---------- bat / tat ----------
    def enable_group(self, gid: int, progress=None) -> None:
        _need_admin("Bat nhom")
        with self._locks[gid]:
            g = self._group(gid)
            p = self.paths(gid)
            if process.is_running(p.pid):
                self.store.set_enabled(gid, True)
                return
            problem = process.exe_problem(self.cfg["proxy_exe"])
            if problem:
                self.store.set_error(gid, problem)
                raise RuntimeError(problem)

            iface, net = self.network()
            proxies = self.store.proxies(gid)
            # Nha mang doi dai /64 -> sinh lai IPv6 trong dai moi, giu nguyen cong
            stale = [x for x in proxies if ipaddress.ip_address(x["ipv6"]) not in net]
            if stale:
                used = self.store.all_ipv6()
                for x in stale:
                    new = ipv6.random_address(net, used)
                    used.add(new)
                    self.store.update_ipv6(x["id"], new)
                log.warning("Nhom '%s': dai IPv6 da doi sang %s, sinh lai %d dia chi",
                            g["name"], net, len(stale))
                proxies = self.store.proxies(gid)

            present = ipv6.present_addresses(iface)
            missing = [x["ipv6"] for x in proxies if x["ipv6"] not in present]
            added: list[str] = []
            if missing:
                if progress:
                    progress(f"Dang gan {len(missing)} IPv6 cho '{g['name']}'...")
                failed = set(ipv6.add_addresses(iface, missing, net.prefixlen, progress))
                added = [a for a in missing if a not in failed]
                if failed:
                    self._remove_ips(added)
                    msg = f"Gan that bai {len(failed)}/{len(missing)} IPv6 tren card '{iface}'."
                    self.store.set_error(gid, msg)
                    raise RuntimeError(msg)

            # IPv6 trung voi may khac trong cung mang (Windows danh dau 'Duplicate' qua DAD),
            # vd chep ca thu muc data tu may nay sang may kia -> sinh dia chi moi, giu nguyen cong
            dups = ipv6.duplicate_addresses(iface, [x["ipv6"] for x in proxies], wait=bool(added))
            if dups:
                log.warning("Nhom '%s': %d IPv6 bi trung voi may khac trong mang -> sinh dia chi moi",
                            g["name"], len(dups))
                self._remove_ips(sorted(dups))
                added = [a for a in added if a not in dups]
                used = self.store.all_ipv6()
                fresh = []
                for x in proxies:
                    if x["ipv6"] in dups:
                        new = ipv6.random_address(net, used)
                        used.add(new)
                        self.store.update_ipv6(x["id"], new)
                        fresh.append(new)
                failed = set(ipv6.add_addresses(iface, fresh, net.prefixlen, progress))
                added += [a for a in fresh if a not in failed]
                still = ipv6.duplicate_addresses(iface, fresh, wait=True)
                if failed or still:
                    self._remove_ips(added)
                    msg = (f"{len(failed) + len(still)} IPv6 van khong dung duoc sau khi sinh lai "
                           "(trung dia chi hoac gan that bai).")
                    self.store.set_error(gid, msg)
                    raise RuntimeError(msg)
                proxies = self.store.proxies(gid)

            # Nhom mo cho mang LAN -> cho phep may khac trong mang ket noi qua Windows Firewall
            if not ipaddress.ip_address(g["listen_ip"]).is_loopback:
                self._ensure_firewall()
            try:
                cfgwriter.write_atomic(p.cfg, cfgwriter.render(g, proxies, self.cfg["dns"], p.log))
                pid = process.start(self.cfg["proxy_exe"], p.cfg, p.pid, p.err)
            except Exception as e:
                self._remove_ips(added)
                self.store.set_enabled(gid, False, str(e))
                raise
            self.store.set_enabled(gid, True, None)
            log.info("Bat nhom '%s': 3proxy PID %s, %d proxy", g["name"], pid, len(proxies))

    def disable_group(self, gid: int) -> None:
        _need_admin("Tat nhom")
        with self._locks[gid]:
            g = self._group(gid)
            process.stop(self.paths(gid).pid)
            self._remove_ips([x["ipv6"] for x in self.store.proxies(gid)])
            self.store.set_enabled(gid, False, None)
            log.info("Tat nhom '%s' (da dung 3proxy, go IPv6; cong va IPv6 van luu de bat lai)",
                     g["name"])

    def delete_group(self, gid: int) -> None:
        _need_admin("Xoa nhom")
        with self._locks[gid]:
            g = self._group(gid)
            process.stop(self.paths(gid).pid)
            self._remove_ips([x["ipv6"] for x in self.store.proxies(gid)])
            self.store.delete_group(gid)
            shutil.rmtree(GROUPS_DIR / str(gid), ignore_errors=True)
            log.info("Xoa vinh vien nhom '%s'", g["name"])
        self._locks.pop(gid, None)

    # ---------- gop nhom ----------
    @staticmethod
    def parse_ports(text: str) -> set[int]:
        """Lay so cong tu danh sach proxy dan vao, moi dong 1 proxy. Nhan cac dang:
        host:port | host:port:user:pass | user:pass@host:port | http://..., socks5://..."""
        ports = set()
        for line in (text or "").splitlines():
            s = line.strip()
            if not s:
                continue
            if "://" in s:
                s = s.split("://", 1)[1]
            if "@" in s:
                s = s.rsplit("@", 1)[1]
            s = s.split("/", 1)[0]
            parts = s.split(":")
            cand = parts[1] if len(parts) >= 2 else parts[0]
            if cand.isdigit() and 1 <= int(cand) <= 65535:
                ports.add(int(cand))
        return ports

    def merge_check(self, gids: list[int], base_gid: int) -> list[str]:
        """Nhom nao khac kieu (giao thuc / ai duoc dung / user-pass) voi nhom lay cau hinh ->
        proxy cua nhom do se doi cach ket noi sau khi gop. Tra ve danh sach canh bao."""
        base = self._group(base_gid)
        warn = []
        for gid in gids:
            if gid == base_gid:
                continue
            g = self._group(gid)
            diffs = []
            if g["protocol"] != base["protocol"]:
                diffs.append(f"giao thuc {PROTOCOLS[g['protocol']]} -> {PROTOCOLS[base['protocol']]}")
            if g["listen_ip"] != base["listen_ip"]:
                diffs.append("ai duoc dung")
            if (g["username"], g["password"]) != (base["username"], base["password"]):
                diffs.append("username/password")
            if diffs:
                warn.append(f"{g['name']}: doi {', '.join(diffs)}")
        return warn

    def merge_groups(self, gids: list[int], keep_ids: list[int], name: str, base_gid: int,
                     progress=None) -> int:
        """Gop >= 2 nhom thanh 1 nhom moi chi gom cac proxy duoc giu.
        Proxy duoc giu GIU NGUYEN cong + IPv6 -> profile trong GPM/FPlus khong phai nhap lai."""
        _need_admin("Gop nhom")
        gids = sorted({int(g) for g in gids})
        if len(gids) < 2:
            raise ValueError("Chon it nhat 2 nhom de gop.")
        if base_gid not in gids:
            raise ValueError("Nhom lay cau hinh phai nam trong cac nhom duoc gop.")
        name = (name or "").strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("Ten nhom moi phai dai 1-60 ky tu.")
        other = {g["name"].lower() for g in self.store.list_groups() if g["id"] not in gids}
        if name.lower() in other:
            raise ValueError(f"Da co nhom ten '{name}'.")

        locks = [self._locks[g] for g in gids]          # khoa theo thu tu id -> khong ket khoa
        for lk in locks:
            lk.acquire()
        try:
            groups = [self._group(g) for g in gids]
            base = next(g for g in groups if g["id"] == base_gid)
            all_px = [p for g in gids for p in self.store.proxies(g)]
            keep = {int(i) for i in keep_ids} & {p["id"] for p in all_px}
            if not keep:
                raise ValueError("Chua chon proxy nao de giu lai.")
            drop = [p for p in all_px if p["id"] not in keep]
            was_running = any(process.is_running(self.paths(g).pid) for g in gids)
            autostart = any(g["autostart"] for g in groups)

            if progress:
                progress(f"Dang gop {len(gids)} nhom: giu {len(keep)} proxy, xoa {len(drop)} proxy...")
            for g in gids:
                process.stop(self.paths(g).pid)
            self._remove_ips([p["ipv6"] for p in drop])
            new_gid = self.store.merge_into(name, base["protocol"], base["listen_ip"],
                                            base["username"], base["password"],
                                            sorted(keep), gids)
            if autostart:
                self.store.set_group_autostart(new_gid, True)
            for g in gids:
                shutil.rmtree(GROUPS_DIR / str(g), ignore_errors=True)
        finally:
            for lk in locks:
                lk.release()
        for g in gids:
            self._locks.pop(g, None)
        log.info("Gop %s thanh '%s': giu %d proxy (giu nguyen cong + IPv6), xoa %d proxy",
                 ", ".join(f"'{g['name']}'" for g in groups), name, len(keep), len(drop))
        if was_running:
            self.enable_group(new_gid, progress)
        return new_gid

    def _cfg_outdated(self, gid: int) -> bool:
        """File cfg dang chay khac voi cfg ma phien ban code hien tai se sinh ra?"""
        p = self.paths(gid)
        try:
            current = p.cfg.read_text(encoding="ascii")
        except (OSError, UnicodeDecodeError):
            return True
        g = self._group(gid)
        return current != cfgwriter.render(g, self.store.proxies(gid), self.cfg["dns"], p.log)

    # ---------- cai dat chung ----------
    def autostart_enabled(self) -> bool:
        return self.store.get_meta("autostart_enabled") == "1"

    def general_settings(self) -> dict:
        return {"autostart_enabled": self.autostart_enabled(),
                "groups": [{"id": g["id"], "name": g["name"], "total": g["total"],
                            "protocol": g["protocol"], "autostart": bool(g["autostart"])}
                           for g in self.store.list_groups()],
                "check_timeout": int(self.cfg["check_timeout"]),
                "threads": int(self.cfg["threads"])}

    def save_general(self, autostart_enabled: bool, autostart_ids, check_timeout: int,
                     threads: int) -> None:
        check_timeout = max(3, min(120, int(check_timeout)))
        threads = max(1, min(200, int(threads)))
        self.store.set_meta("autostart_enabled", "1" if autostart_enabled else "0")
        self.store.set_autostart({int(g) for g in autostart_ids})
        settings.save_values({"check_timeout": check_timeout, "threads": threads})
        self.cfg["check_timeout"], self.cfg["threads"] = check_timeout, threads
        names = [g["name"] for g in self.store.list_groups() if g["autostart"]]
        log.info("Luu cai dat: tu bat khi mo tool %s%s; check live cho %ss, %d luong",
                 "BAT" if autostart_enabled else "TAT",
                 f" ({', '.join(names)})" if autostart_enabled and names else "",
                 check_timeout, threads)

    # ---------- khi mo tool ----------
    def startup_groups(self, progress=None) -> list[tuple[str, str, str | None]]:
        """Chay 1 lan khi mo tool. Tra ve [(ten nhom, hanh dong, loi)].
        - Nhom dang chay san (dong tool nhung khong tat nhom): de nguyen; neu cfg da cu thi
          khoi dong lai de ap dung ban moi.
        - Nhom dang bat nhung 3proxy da chet ma may CHUA khoi dong lai: bat lai ngay.
        - Nhom khong chay (sau khi khoi dong lai may): chi bat neu cong tac 'tu bat' dang bat VA nhom duoc chon;
          con lai dua ve trang thai Tat (khong tu bat nhom nao ngoai danh sach)."""
        auto_on = self.autostart_enabled()
        admin = ipv6.is_admin()
        problem = process.exe_problem(self.cfg["proxy_exe"])
        res = []
        for snap in self.groups():
            gid, name = snap["id"], snap["name"]
            # Giu khoa cua nhom va doc lai trang thai moi nhat: neu nguoi dung vua bam Bat/Tat
            # trong luc tool dang khoi dong thi khong lam nguoc lai (truoc day gay mat IPv6).
            with self._locks[gid]:
                g = self.store.get_group(gid)
                if not g:
                    continue
                g["running"] = process.is_running(self.paths(gid).pid)
                res.extend(self._startup_one(g, auto_on, admin, problem, progress))
        return res

    def _startup_one(self, g, auto_on, admin, problem, progress) -> list:
        """Xu ly 1 nhom khi mo tool (goi khi dang giu khoa cua nhom)."""
        gid, name = g["id"], g["name"]
        try:
            if g["running"]:
                if admin and not problem and self._cfg_outdated(gid):
                    log.info("Cau hinh 3proxy cua nhom '%s' da cu -> khoi dong lai de ap dung", name)
                    process.stop(self.paths(gid).pid)
                    self.enable_group(gid, progress)
                    return [(name, "restarted", None)]
                if not g["enabled"]:
                    self.store.set_enabled(gid, True)   # dang chay that -> dong bo trang thai
                return []
            if g["enabled"] and process.started_since_boot(self.paths(gid).pid):
                # Nhom van dang 'bat' va may CHUA khoi dong lai, nhung 3proxy khong con chay
                # (bi tat ngoai y muon, vd chet theo cua so tool) -> bat lai ngay, giu nguyen
                # cong + IPv6. Truoc day nhom bi dua ve Tat -> trinh duyet dang dung bao loi proxy.
                if not admin:
                    raise PermissionError("can quyen Admin de bat lai nhom")
                if problem:
                    raise RuntimeError(problem)
                log.warning("3proxy cua nhom '%s' da dung ngoai y muon (may chua khoi dong lai) "
                            "-> bat lai voi cong va IPv6 cu", name)
                self.enable_group(gid, progress)
                return [(name, "restarted", None)]
            if auto_on and g["autostart"]:
                if not admin:
                    raise PermissionError("can quyen Admin de tu bat nhom")
                if problem:
                    raise RuntimeError(problem)
                self.enable_group(gid, progress)
                return [(name, "started", None)]
            if g["enabled"]:
                # Lan truoc dang bat nhung nay 3proxy khong chay (vd da khoi dong lai may)
                # va nhom khong nam trong danh sach tu bat -> de o trang thai Tat.
                if admin:
                    self._remove_ips([x["ipv6"] for x in self.store.proxies(gid)])
                self.store.set_enabled(gid, False, None)
                return [(name, "off", None)]
            return []
        except Exception as e:
            self.store.set_enabled(gid, False, str(e))
            return [(name, "failed", str(e))]

    # ---------- kiem tra ----------
    def check_group(self, gid: int, on_result=None) -> dict:
        g = self._group(gid)
        if not process.is_running(self.paths(gid).pid):
            raise RuntimeError(f"Nhom '{g['name']}' dang tat. Bat nhom truoc roi moi check live.")
        proxies = self.store.proxies(gid)

        def save(r):
            self.store.set_check(r["id"], r["alive"], r["seen_ip"], r["ms"], r["error"])
            if on_result:
                on_result(r)

        results = checker.check_many(self.cfg, g, proxies, save)
        alive = sum(r["alive"] for r in results)
        mismatch = sum(r["alive"] and not r["match"] for r in results)
        log.info("Check live '%s': %d/%d song%s", g["name"], alive, len(results),
                 f", {mismatch} proxy ra sai IP" if mismatch else "")
        return {"alive": alive, "total": len(results), "mismatch": mismatch}
