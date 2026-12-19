"""Kiem tra proxy song/chet. Tuong ung services.check_live_runner cua ProxifyHub.

Gui 1 request QUA proxy toi trang tra ve IP cong khai, roi so sanh voi IPv6 mong doi.
Ca HTTP proxy (CONNECT) va SOCKS5 (RFC 1928/1929) deu tu noi chuyen bang socket.
"""
import base64
import json
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit


def _host(listen_ip: str) -> str:
    return "127.0.0.1" if listen_ip in ("0.0.0.0", "::") else listen_ip


def _read_head(s: socket.socket) -> tuple[bytes, bytes]:
    """Doc den het phan header HTTP. Tra ve (header, phan body da lo doc)."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = s.recv(4096)
        if not chunk:
            raise ConnectionError("Proxy dong ket noi")
        data += chunk
        if len(data) > 65536:
            raise ConnectionError("Header qua dai")
    head, _, rest = data.partition(b"\r\n\r\n")
    return head, rest


def _status(head: bytes) -> int:
    try:
        return int(head.split(b"\r\n", 1)[0].split()[1])
    except (IndexError, ValueError):
        raise ConnectionError("Phan hoi HTTP khong hop le")


def _get_over(s, target: str, path: str) -> str:
    """Gui GET qua ket noi da thong (sau CONNECT/SOCKS5), tra ve body."""
    s.sendall((f"GET {path} HTTP/1.1\r\nHost: {target}\r\nUser-Agent: V6Gate\r\n"
               "Connection: close\r\n\r\n").encode())
    data = b""
    while True:
        chunk = s.recv(65536)
        if not chunk:
            break
        data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    code = _status(head)
    if code != 200:
        raise ConnectionError(f"HTTP {code}")
    if b"transfer-encoding: chunked" in head.lower():
        body = _dechunk(body)
    return body.decode("utf-8", "replace")


def _http_get(group: dict, port: int, url: str, timeout: float) -> str:
    """Tu noi chuyen voi HTTP proxy (khong dung urllib de khong bi bien moi truong/registry
    proxy cua Windows lam 'bo qua proxy' -> bao song sai)."""
    u = urlsplit(url)
    target, tport = u.hostname, u.port or (443 if u.scheme == "https" else 80)
    path = (u.path or "/") + (f"?{u.query}" if u.query else "")
    user, pwd = group.get("username") or "", group.get("password") or ""
    auth = ""
    if user and pwd:
        token = base64.b64encode(f"{user}:{pwd}".encode()).decode()
        auth = f"Proxy-Authorization: Basic {token}\r\n"
    s = socket.create_connection((_host(group["listen_ip"]), port), timeout=timeout)
    try:
        if u.scheme == "https":
            s.sendall((f"CONNECT {target}:{tport} HTTP/1.1\r\nHost: {target}:{tport}\r\n"
                       f"{auth}\r\n").encode())
            head, _ = _read_head(s)
            code = _status(head)
            if code == 407:
                raise ConnectionError("Proxy bao sai username/password (407)")
            if code != 200:
                raise ConnectionError(f"Proxy tu choi CONNECT (HTTP {code})")
            s = ssl.create_default_context().wrap_socket(s, server_hostname=target)
            return _get_over(s, target, path)
        # URL http:// -> gui GET kem URL day du cho proxy
        hostport = target if tport == 80 else f"{target}:{tport}"
        s.sendall((f"GET {url} HTTP/1.1\r\nHost: {hostport}\r\n{auth}"
                   "User-Agent: V6Gate\r\nConnection: close\r\n\r\n").encode())
        data = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
        head, _, body = data.partition(b"\r\n\r\n")
        code = _status(head)
        if code == 407:
            raise ConnectionError("Proxy bao sai username/password (407)")
        if code != 200:
            raise ConnectionError(f"HTTP {code}")
        if b"transfer-encoding: chunked" in head.lower():
            body = _dechunk(body)
        return body.decode("utf-8", "replace")
    finally:
        s.close()


def _recv_exact(s: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("SOCKS5: proxy dong ket noi")
        buf += chunk
    return buf


def _dechunk(body: bytes) -> bytes:
    out, rest = b"", body
    while rest:
        size_line, _, rest = rest.partition(b"\r\n")
        size = int(size_line.split(b";")[0] or b"0", 16)
        if size == 0:
            break
        out, rest = out + rest[:size], rest[size + 2:]
    return out


def _socks5_get(group: dict, port: int, url: str, timeout: float) -> str:
    u = urlsplit(url)
    target, tport = u.hostname, u.port or (443 if u.scheme == "https" else 80)
    user, pwd = group.get("username") or "", group.get("password") or ""
    s = socket.create_connection((_host(group["listen_ip"]), port), timeout=timeout)
    try:
        methods = b"\x00\x02" if user and pwd else b"\x00"
        s.sendall(b"\x05" + bytes([len(methods)]) + methods)
        method = _recv_exact(s, 2)[1]
        if method == 2:
            ub, pb = user.encode(), pwd.encode()
            s.sendall(b"\x01" + bytes([len(ub)]) + ub + bytes([len(pb)]) + pb)
            if _recv_exact(s, 2)[1] != 0:
                raise ConnectionError("SOCKS5: sai username/password")
        elif method != 0:
            raise ConnectionError("SOCKS5: proxy tu choi phuong thuc xac thuc")
        tb = target.encode()
        s.sendall(b"\x05\x01\x00\x03" + bytes([len(tb)]) + tb + tport.to_bytes(2, "big"))
        rep = _recv_exact(s, 4)
        if rep[1] != 0:
            raise ConnectionError(f"SOCKS5: CONNECT that bai (ma {rep[1]})")
        alen = {1: 4, 4: 16}.get(rep[3]) or _recv_exact(s, 1)[0]
        _recv_exact(s, alen + 2)
        if u.scheme == "https":
            s = ssl.create_default_context().wrap_socket(s, server_hostname=target)
        path = (u.path or "/") + (f"?{u.query}" if u.query else "")
        return _get_over(s, target, path)
    finally:
        s.close()


def check_one(cfg: dict, group: dict, proxy: dict) -> dict:
    t0 = time.perf_counter()
    try:
        getter = _socks5_get if group["protocol"] == "socks5" else _http_get
        body = getter(group, proxy["port"], cfg["check_url"], cfg["check_timeout"])
        ms = int((time.perf_counter() - t0) * 1000)
        try:
            seen = json.loads(body).get("ip", body.strip())
        except ValueError:
            seen = body.strip()
        return {"id": proxy["id"], "port": proxy["port"], "alive": True, "seen_ip": seen,
                "ms": ms, "match": seen == proxy["ipv6"], "error": None}
    except Exception as e:  # mang loi, timeout, proxy tu choi...
        if isinstance(e, (socket.timeout, TimeoutError)):
            msg = (f"Het thoi gian cho ({cfg['check_timeout']}s): proxy nhan ket noi nhung khong "
                   "ra duoc Internet (DNS hoac duong IPv6). Xem log 3proxy cua nhom.")
        elif isinstance(e, ConnectionRefusedError):
            msg = "Cong khong mo: 3proxy cua nhom khong chay hoac khong nghe cong nay."
        else:
            msg = f"{type(e).__name__}: {e}"
        return {"id": proxy["id"], "port": proxy["port"], "alive": False, "seen_ip": None,
                "ms": None, "match": False, "error": msg[:300]}


def check_many(cfg: dict, group: dict, proxies: list[dict], on_result=None) -> list[dict]:
    results = []
    with ThreadPoolExecutor(max_workers=max(1, int(cfg["threads"]))) as pool:
        futs = [pool.submit(check_one, cfg, group, p) for p in proxies]
        for f in as_completed(futs):
            r = f.result()
            results.append(r)
            if on_result:
                on_result(r)
    return sorted(results, key=lambda r: r["port"])
