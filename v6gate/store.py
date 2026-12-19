"""Luu tru bang SQLite. Tuong ung database.models cua ProxifyHub (ban goc dung SQLAlchemy).

Moi thao tac mo 1 ket noi ngan -> an toan khi goi tu nhieu luong (giao dien + luong nen).
"""
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS groups (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
        protocol    TEXT NOT NULL DEFAULT 'http',     -- http | socks5
        listen_ip   TEXT NOT NULL DEFAULT '127.0.0.1',
        username    TEXT NOT NULL DEFAULT '',
        password    TEXT NOT NULL DEFAULT '',
        enabled     INTEGER NOT NULL DEFAULT 0,       -- nguoi dung muon nhom nay bat hay tat
        autostart   INTEGER NOT NULL DEFAULT 0,       -- tu bat khi mo tool (neu cong tac chung bat)
        created_at  INTEGER NOT NULL,
        last_error  TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS proxies (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id    INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
        port        INTEGER NOT NULL UNIQUE,
        ipv6        TEXT NOT NULL UNIQUE,
        created_at  INTEGER NOT NULL,
        last_check  INTEGER,
        alive       INTEGER,          -- NULL = chua kiem tra, 1 = song, 0 = chet
        seen_ip     TEXT,
        latency_ms  INTEGER,
        error       TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS ix_proxies_group ON proxies(group_id)",
    "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)",
]


class Store:
    def __init__(self, path: Path):
        self.path = path
        with self._db() as db:
            self._migrate_v1(db)
            for stmt in SCHEMA:
                db.execute(stmt)
            # DB tao truoc khi co tinh nang tu bat -> them cot
            cols = [r[1] for r in db.execute("PRAGMA table_info(groups)")]
            if "autostart" not in cols:
                db.execute("ALTER TABLE groups ADD COLUMN autostart INTEGER NOT NULL DEFAULT 0")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:  # tu commit / rollback
                yield db
        finally:
            db.close()

    @staticmethod
    def _migrate_v1(db) -> None:
        """Ban dong lenh dau tien co bang proxies khong co group_id -> chuyen thanh 1 nhom."""
        cols = [r[1] for r in db.execute("PRAGMA table_info(proxies)")]
        if not cols or "group_id" in cols:
            return
        db.execute("ALTER TABLE proxies RENAME TO proxies_v1")
        for stmt in SCHEMA:
            db.execute(stmt)
        rows = db.execute("SELECT port, ipv6, created_at FROM proxies_v1").fetchall()
        if rows:
            cur = db.execute("INSERT INTO groups(name, created_at) VALUES (?,?)",
                             ("Nhom tu ban dong lenh", int(time.time())))
            db.executemany(
                "INSERT INTO proxies(group_id, port, ipv6, created_at) VALUES (?,?,?,?)",
                [(cur.lastrowid, r["port"], r["ipv6"], r["created_at"]) for r in rows])
        db.execute("DROP TABLE proxies_v1")

    # ---------- meta ----------
    def get_meta(self, key: str) -> str | None:
        with self._db() as db:
            r = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r["value"] if r else None

    def set_meta(self, key: str, value: str) -> None:
        with self._db() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, value))

    # ---------- groups ----------
    def list_groups(self) -> list[dict]:
        with self._db() as db:
            rows = db.execute("""
                SELECT g.*, COUNT(p.id) AS total,
                       COALESCE(SUM(p.alive = 1), 0) AS alive_count,
                       COALESCE(SUM(p.last_check IS NOT NULL), 0) AS checked_count,
                       MIN(p.port) AS port_min, MAX(p.port) AS port_max,
                       MAX(p.last_check) AS last_check
                FROM groups g LEFT JOIN proxies p ON p.group_id = g.id
                GROUP BY g.id ORDER BY g.id""").fetchall()
        return [dict(r) for r in rows]

    def get_group(self, gid: int) -> dict | None:
        with self._db() as db:
            r = db.execute("SELECT * FROM groups WHERE id=?", (gid,)).fetchone()
        return dict(r) if r else None

    def find_group(self, key: str) -> dict | None:
        with self._db() as db:
            r = db.execute("SELECT * FROM groups WHERE CAST(id AS TEXT)=? OR name=?",
                           (key, key)).fetchone()
        return dict(r) if r else None

    def name_exists(self, name: str) -> bool:
        with self._db() as db:
            return db.execute("SELECT 1 FROM groups WHERE name=?", (name,)).fetchone() is not None

    def create_group(self, name, protocol, listen_ip, username, password,
                     rows: list[tuple[int, str]]) -> int:
        now = int(time.time())
        with self._db() as db:
            cur = db.execute(
                "INSERT INTO groups(name, protocol, listen_ip, username, password, created_at) "
                "VALUES (?,?,?,?,?,?)", (name, protocol, listen_ip, username, password, now))
            gid = cur.lastrowid
            db.executemany(
                "INSERT INTO proxies(group_id, port, ipv6, created_at) VALUES (?,?,?,?)",
                [(gid, port, ip, now) for port, ip in rows])
        return gid

    def set_enabled(self, gid: int, enabled: bool, error: str | None = None) -> None:
        with self._db() as db:
            db.execute("UPDATE groups SET enabled=?, last_error=? WHERE id=?",
                       (int(enabled), error, gid))

    def set_autostart(self, gids: set[int]) -> None:
        """Danh dau dung cac nhom trong gids la 'tu bat khi mo tool', bo danh dau cac nhom khac."""
        with self._db() as db:
            db.execute("UPDATE groups SET autostart=0")
            db.executemany("UPDATE groups SET autostart=1 WHERE id=?", [(g,) for g in gids])

    def set_group_autostart(self, gid: int, on: bool) -> None:
        with self._db() as db:
            db.execute("UPDATE groups SET autostart=? WHERE id=?", (int(on), gid))

    def merge_into(self, name, protocol, listen_ip, username, password,
                   keep_ids: list[int], old_gids: list[int]) -> int:
        """Gop nhom trong 1 giao dich: tao nhom moi, chuyen cac proxy duoc giu sang (giu nguyen
        cong + IPv6), xoa cac nhom cu (proxy khong giu bi xoa theo). Loi giua chung -> khong doi gi."""
        now = int(time.time())
        with self._db() as db:
            cur = db.execute(
                "INSERT INTO groups(name, protocol, listen_ip, username, password, created_at) "
                "VALUES (?,?,?,?,?,?)", (name, protocol, listen_ip, username, password, now))
            gid = cur.lastrowid
            db.executemany("UPDATE proxies SET group_id=? WHERE id=?", [(gid, i) for i in keep_ids])
            db.executemany("DELETE FROM groups WHERE id=?", [(g,) for g in old_gids])
        return gid

    def set_error(self, gid: int, error: str | None) -> None:
        with self._db() as db:
            db.execute("UPDATE groups SET last_error=? WHERE id=?", (error, gid))

    def delete_group(self, gid: int) -> None:
        with self._db() as db:
            db.execute("DELETE FROM groups WHERE id=?", (gid,))  # proxies xoa theo (CASCADE)

    # ---------- proxies ----------
    def proxies(self, gid: int) -> list[dict]:
        with self._db() as db:
            return [dict(r) for r in db.execute(
                "SELECT * FROM proxies WHERE group_id=? ORDER BY port", (gid,))]

    def all_ports(self) -> set[int]:
        with self._db() as db:
            return {r[0] for r in db.execute("SELECT port FROM proxies")}

    def all_ipv6(self) -> set[str]:
        with self._db() as db:
            return {r[0] for r in db.execute("SELECT ipv6 FROM proxies")}

    def update_ipv6(self, pid: int, ipv6: str) -> None:
        with self._db() as db:
            db.execute("UPDATE proxies SET ipv6=?, alive=NULL, seen_ip=NULL, latency_ms=NULL, "
                       "last_check=NULL, error=NULL WHERE id=?", (ipv6, pid))

    def reset_checks(self) -> int:
        """Xoa ket qua check live cu (goi khi mo tool, de khong hien ket qua cua phien truoc)."""
        with self._db() as db:
            cur = db.execute("UPDATE proxies SET last_check=NULL, alive=NULL, seen_ip=NULL, "
                             "latency_ms=NULL, error=NULL WHERE last_check IS NOT NULL")
            return cur.rowcount

    def set_check(self, pid: int, alive: bool, seen_ip, ms, error) -> None:
        with self._db() as db:
            db.execute("UPDATE proxies SET last_check=?, alive=?, seen_ip=?, latency_ms=?, error=? "
                       "WHERE id=?", (int(time.time()), int(alive), seen_ip, ms, error, pid))
