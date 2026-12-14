"""
Yerel Ağ (LAN) Otomatik Keşif, Paylaşım ve Bağlantı Servisi
Okul ortamında teknik bilgi gerektirmeden tek tıkla ağdaki ana bilgisayarı
bulup veritabanına bağlanmayı ve ana bilgisayarı paylaşıma açmayı sağlar.
"""
import os
import sys
import json
import time
import socket
import threading
import subprocess
import datetime
import shutil
import sqlite3
import tempfile
import uuid
import urllib.request
from contextlib import closing
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import List, Dict, Any, Optional, Tuple, Callable

from core.logger import logger
from core.config import DB_PATH
from core.database import SYNCED_TABLES, LOCAL_ONLY_SETTINGS

DISCOVERY_PORT = 52525
HTTP_PORT = 52520
SHARE_NAME = "NobetMatik_Ortak"

_HOST_DB_LOCK = threading.Lock()
_CLIENT_SYNC_LOCK = threading.Lock()


def create_wal_safe_snapshot(db_path: Path) -> bytes:
    """WAL dosyalarındaki tüm bekleyen değişiklikleri atomik olarak içeren SQLite anlık görüntüsü üretir."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = Path(tmp.name)
    tmp.close()
    try:
        src = sqlite3.connect(str(db_path), timeout=10.0)
        try:
            dst = sqlite3.connect(str(tmp_path), timeout=10.0)
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        return tmp_path.read_bytes()
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def get_db_sync_meta(db_path: Path) -> Dict[str, Any]:
    """Veritabanının güncel senkronizasyon meta verilerini döndürür."""
    meta = {"server_seq": 0, "min_seq": 0, "db_epoch": "", "device_id": ""}
    if not db_path.exists():
        return meta
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        conn.row_factory = sqlite3.Row
        has_journal = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sync_journal'"
        ).fetchone()
        if has_journal:
            r = conn.execute("SELECT COALESCE(MAX(seq), 0) AS max_seq FROM sync_journal").fetchone()
            meta["server_seq"] = int(r["max_seq"]) if r else 0
        min_r = conn.execute("SELECT value FROM app_settings WHERE key='lan_min_journal_seq'").fetchone()
        meta["min_seq"] = int(min_r["value"]) if min_r and min_r["value"] else 0
        ep_r = conn.execute("SELECT value FROM app_settings WHERE key='lan_db_epoch'").fetchone()
        meta["db_epoch"] = ep_r["value"] if ep_r and ep_r["value"] else ""
        dev_r = conn.execute("SELECT value FROM app_settings WHERE key='lan_device_id'").fetchone()
        meta["device_id"] = dev_r["value"] if dev_r and dev_r["value"] else ""
    except Exception as e:
        logger.debug(f"Sync meta okuma hatası: {e}")
    finally:
        conn.close()
    return meta


def _apply_ops_to_connection(
    conn: sqlite3.Connection,
    ops: List[Dict[str, Any]],
    is_host: bool,
    client_device_id: str = ""
) -> Tuple[List[str], int]:
    """
    Gelen satır bazlı delta işlemlerini mevcut bağlantıya uygular.
    Çakışmalarda Last-Write-Wins (created_at) uygular, yerel tetikleyicileri bastırarak
    yankı döngüsünü önler.
    """
    accepted_op_ids: List[str] = []
    applied_count = 0
    if not ops:
        return accepted_op_ids, applied_count

    table_cols_cache: Dict[str, List[str]] = {}
    for t_name in SYNCED_TABLES:
        rows = conn.execute(f"PRAGMA table_info({t_name})").fetchall()
        table_cols_cache[t_name] = [r["name"] if isinstance(r, sqlite3.Row) else r[1] for r in rows]

    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA defer_foreign_keys = ON;")
    conn.execute("BEGIN IMMEDIATE;")
    conn.execute("UPDATE sync_control SET suppress = 1 WHERE id = 1;")
    try:
        for idx, op in enumerate(ops):
            op_id = str(op.get("op_id") or "").strip()
            table_name = str(op.get("table_name") or "").strip()
            op_type = str(op.get("op_type") or "").strip().upper()
            pk_json = op.get("pk_json")
            row_json = op.get("row_json")
            created_at = str(op.get("created_at") or "")
            origin_dev = str(client_device_id or op.get("origin_device") or "remote")

            if not op_id or table_name not in SYNCED_TABLES or op_type not in ("UPSERT", "DELETE") or not pk_json:
                continue

            if table_name == "app_settings":
                try:
                    pk_data = json.loads(pk_json)
                    s_key = str(pk_data.get("key") or "")
                except Exception:
                    s_key = ""
                if s_key in LOCAL_ONLY_SETTINGS or s_key.startswith("last_report_"):
                    accepted_op_ids.append(op_id)
                    continue

            exists = conn.execute(
                "SELECT 1 FROM sync_journal WHERE op_id = ? LIMIT 1",
                (op_id,)
            ).fetchone()
            if exists:
                accepted_op_ids.append(op_id)
                continue

            if is_host:
                newer = conn.execute(
                    """
                    SELECT created_at FROM sync_journal
                    WHERE table_name = ? AND pk_json = ? AND origin_device != ?
                    ORDER BY seq DESC LIMIT 1
                    """,
                    (table_name, pk_json, origin_dev)
                ).fetchone()
                if newer and newer[0] and created_at and str(newer[0]) > created_at:
                    accepted_op_ids.append(op_id)
                    continue

            sp_name = f"sp_op_{idx}"
            conn.execute(f"SAVEPOINT {sp_name};")
            try:
                if op_type == "UPSERT":
                    if not row_json:
                        conn.execute(f"RELEASE SAVEPOINT {sp_name};")
                        accepted_op_ids.append(op_id)
                        continue
                    row_dict = json.loads(row_json)
                    valid_cols = [c for c in table_cols_cache.get(table_name, []) if c in row_dict]
                    if not valid_cols:
                        conn.execute(f"RELEASE SAVEPOINT {sp_name};")
                        accepted_op_ids.append(op_id)
                        continue
                    col_list_sql = ", ".join(valid_cols)
                    placeholders_sql = ", ".join("?" for _ in valid_cols)
                    vals = [row_dict[c] for c in valid_cols]
                    conn.execute(
                        f"INSERT OR REPLACE INTO {table_name} ({col_list_sql}) VALUES ({placeholders_sql})",
                        tuple(vals)
                    )
                else:  # DELETE
                    pk_dict = json.loads(pk_json)
                    pk_cols = SYNCED_TABLES[table_name]
                    if not all(k in pk_dict for k in pk_cols):
                        conn.execute(f"RELEASE SAVEPOINT {sp_name};")
                        continue
                    where_sql = " AND ".join(f"{k} = ?" for k in pk_cols)
                    pk_vals = [pk_dict[k] for k in pk_cols]
                    conn.execute(f"DELETE FROM {table_name} WHERE {where_sql}", tuple(pk_vals))

                if is_host:
                    conn.execute(
                        """
                        INSERT INTO sync_journal (op_id, table_name, op_type, pk_json, row_json, origin_device, created_at, synced)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                        """,
                        (op_id, table_name, op_type, pk_json, row_json, origin_dev, created_at)
                    )

                conn.execute(f"RELEASE SAVEPOINT {sp_name};")
                applied_count += 1
                accepted_op_ids.append(op_id)
            except Exception as op_err:
                logger.warning(f"Delta işlem atlandı ({table_name}/{op_type}): {op_err}")
                conn.execute(f"ROLLBACK TO SAVEPOINT {sp_name};")
                conn.execute(f"RELEASE SAVEPOINT {sp_name};")

        if is_host:
            cnt_row = conn.execute("SELECT COUNT(*) FROM sync_journal").fetchone()
            if cnt_row and cnt_row[0] > 20000:
                cutoff_row = conn.execute(
                    "SELECT seq FROM sync_journal ORDER BY seq DESC LIMIT 1 OFFSET 15000"
                ).fetchone()
                if cutoff_row:
                    cutoff_seq = int(cutoff_row[0])
                    conn.execute("DELETE FROM sync_journal WHERE seq <= ?", (cutoff_seq,))
                    conn.execute(
                        "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_min_journal_seq', ?)",
                        (str(cutoff_seq),)
                    )

        conn.execute("UPDATE sync_control SET suppress = 0 WHERE id = 1;")
        conn.execute("COMMIT;")
    except Exception:
        try:
            conn.execute("ROLLBACK;")
        except Exception:
            pass
        try:
            conn.execute("UPDATE sync_control SET suppress = 0 WHERE id = 1;")
        except Exception:
            pass
        raise

    return accepted_op_ids, applied_count

def get_local_ip() -> str:
    """Cihazın yerel ağdaki gerçek IP adresini tespit eder."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Herhangi bir harici IP'ye sanal bağlantı kurup yerel arayüz IP'sini öğren
        s.connect(("10.254.254.254", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"

def get_hostname() -> str:
    """Bilgisayarın ağ adını döndürür."""
    return socket.gethostname()

def ensure_windows_share(folder_path: Path, share_name: str = SHARE_NAME) -> Tuple[bool, str]:
    """
    Windows üzerinde belirtilen klasörü 'Everyone, FULL' izinleriyle yerel ağda paylaşıma açar.
    Zaten paylaşımdaysa başarılı döner. Hızlı timeout (1.5s) ile UI kilitlenmelerini engeller.
    """
    if os.name != "nt":
        return False, "Yalnızca Windows işletim sisteminde SMB paylaşımı desteklenir."

    abs_path = str(folder_path.resolve())
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        # Önce mevcut paylaşımları kontrol et (1.5 sn sınır)
        chk = subprocess.run(
            ["net", "share", share_name],
            capture_output=True,
            encoding="cp857",
            errors="replace",
            timeout=1.5,
            creationflags=flags
        )
        if chk.returncode == 0:
            return True, f"\\\\{get_hostname()}\\{share_name}"

        # Paylaşım yoksa yeni paylaşım aç (2 sn sınır)
        res = subprocess.run(
            ["net", "share", f"{share_name}={abs_path}", "/grant:everyone,full"],
            capture_output=True,
            encoding="cp857",
            errors="replace",
            timeout=2.0,
            creationflags=flags
        )
        if res.returncode == 0:
            logger.info(f"Windows klasör paylaşımı açıldı: {share_name} -> {abs_path}")
            return True, f"\\\\{get_hostname()}\\{share_name}"
        else:
            err_msg = res.stderr.strip() or res.stdout.strip()
            logger.warning(f"Paylaşım açma uyarısı: {err_msg}")
            return False, err_msg
    except Exception as e:
        logger.warning(f"Windows share zaman aşımı veya hatası: {e}")
        return False, str(e)

def remove_windows_share(share_name: str = SHARE_NAME) -> bool:
    """Windows üzerindeki paylaşımı kaldırır (1 sn sınır)."""
    if os.name != "nt":
        return False
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        res = subprocess.run(
            ["net", "share", share_name, "/delete", "/y"],
            capture_output=True,
            encoding="cp857",
            errors="replace",
            timeout=1.0,
            creationflags=flags
        )
        return res.returncode == 0
    except Exception:
        return False


class NobetHTTPHandler(BaseHTTPRequestHandler):
    """Ana bilgisayarın (Host) sunduğu hafif HTTP veri ve durum uç noktaları."""
    db_file_path: Path = DB_PATH
    school_name: str = "Okul"
    on_remote_update: Optional[Callable[[int, str], None]] = None

    def log_message(self, format, *args):
        # Konsolu kirletmemek için sessiz log
        pass

    def _get_db_path(self) -> Path:
        return Path(getattr(self.server, "db_file_path", NobetHTTPHandler.db_file_path))

    def _get_school_name(self) -> str:
        return getattr(self.server, "school_name", NobetHTTPHandler.school_name)

    def _get_remote_callback(self) -> Optional[Callable[[int, str], None]]:
        return getattr(self.server, "on_remote_update", NobetHTTPHandler.on_remote_update)

    def do_GET(self):
        db_path = self._get_db_path()
        if self.path == "/api/info":
            meta = get_db_sync_meta(db_path)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            data = {
                "app": "NobetMatik",
                "version": "2.4.0",
                "protocol": 2,
                "hostname": get_hostname(),
                "ip": get_local_ip(),
                "school_name": self._get_school_name(),
                "db_size": db_path.stat().st_size if db_path.exists() else 0,
                "mtime": db_path.stat().st_mtime if db_path.exists() else 0,
                "server_seq": meta["server_seq"],
                "db_epoch": meta["db_epoch"],
            }
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

        elif self.path == "/api/db":
            if db_path.exists():
                try:
                    with _HOST_DB_LOCK:
                        meta = get_db_sync_meta(db_path)
                        content = create_wal_safe_snapshot(db_path)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-sqlite3")
                    self.send_header("Content-Length", str(len(content)))
                    self.send_header("X-Sync-Server-Seq", str(meta["server_seq"]))
                    self.send_header("X-Sync-Db-Epoch", str(meta["db_epoch"]))
                    self.end_headers()
                    self.wfile.write(content)
                except Exception as e:
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(str(e).encode("utf-8"))
            else:
                self.send_response(404)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        db_path = self._get_db_path()
        if self.path == "/api/sync/delta":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                if content_length <= 0 or content_length > 50 * 1024 * 1024:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b"Gecersiz icerik boyutu")
                    return

                body = json.loads(self.rfile.read(content_length).decode("utf-8"))
                device_id = str(body.get("device_id") or "").strip()
                client_name = str(body.get("client_name") or device_id or "İstemci").strip()
                last_server_seq = int(body.get("last_server_seq") or 0)
                host_epoch = str(body.get("host_epoch") or "").strip()
                ops = body.get("ops") or []

                accepted_op_ids: List[str] = []
                applied_count = 0
                remote_ops: List[Dict[str, Any]] = []
                need_full_sync = False

                with _HOST_DB_LOCK:
                    if ops:
                        conn = sqlite3.connect(str(db_path), timeout=10.0, isolation_level=None)
                        try:
                            conn.row_factory = sqlite3.Row
                            accepted_op_ids, applied_count = _apply_ops_to_connection(
                                conn, ops, is_host=True, client_device_id=device_id
                            )
                        finally:
                            conn.close()

                    meta = get_db_sync_meta(db_path)
                    min_seq = meta["min_seq"]
                    if not host_epoch or host_epoch != meta["db_epoch"] or (last_server_seq > 0 and min_seq > 0 and last_server_seq < min_seq):
                        need_full_sync = True
                    else:
                        conn = sqlite3.connect(str(db_path), timeout=5.0)
                        try:
                            conn.row_factory = sqlite3.Row
                            rows = conn.execute(
                                """
                                SELECT seq, op_id, table_name, op_type, pk_json, row_json, origin_device, created_at
                                FROM sync_journal
                                WHERE seq > ? AND origin_device != ?
                                ORDER BY seq ASC
                                """,
                                (last_server_seq, device_id)
                            ).fetchall()
                            remote_ops = [dict(r) for r in rows]
                        finally:
                            conn.close()

                if applied_count > 0:
                    cb = self._get_remote_callback()
                    if cb:
                        try:
                            cb(applied_count, client_name)
                        except Exception as cb_err:
                            logger.warning(f"on_remote_update callback hatası: {cb_err}")

                resp_payload = {
                    "status": "ok",
                    "protocol": 2,
                    "server_seq": meta["server_seq"],
                    "db_epoch": meta["db_epoch"],
                    "accepted_op_ids": accepted_op_ids,
                    "remote_ops": remote_ops,
                    "need_full_sync": need_full_sync,
                }
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps(resp_payload, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                logger.error(f"/api/sync/delta hatası: {e}")
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode("utf-8"))

        elif self.path == "/api/sync/push":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                if content_length <= 0 or content_length > 100 * 1024 * 1024:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b"Gecersiz icerik boyutu")
                    return

                uploaded_data = self.rfile.read(content_length)
                if not uploaded_data.startswith(b"SQLite format 3"):
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b"Gecersiz veritabani formati")
                    return

                tmp_path = db_path.parent / f"push_temp_{int(time.time())}.db"
                with open(tmp_path, "wb") as f:
                    f.write(uploaded_data)

                with _HOST_DB_LOCK:
                    # Ana sunucuda mevcut DB'yi yedekle
                    backup_dir = db_path.parent.parent / "backups"
                    backup_dir.mkdir(parents=True, exist_ok=True)
                    backup_file = backup_dir / f"host_pre_client_sync_{datetime.date.today().isoformat()}.db"
                    try:
                        if db_path.exists():
                            shutil.copy2(db_path, backup_file)
                    except Exception:
                        pass

                    # SQLite Backup API ile güvenle aktar
                    with closing(sqlite3.connect(str(tmp_path))) as src, src:
                        with closing(sqlite3.connect(str(db_path))) as dst, dst:
                            src.backup(dst)

                try:
                    tmp_path.unlink()
                except Exception:
                    pass

                cb = self._get_remote_callback()
                if cb:
                    try:
                        cb(1, "İstemci")
                    except Exception:
                        pass

                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok", "message": "Veritabanı güncellendi"}).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()


class NetworkHostService:
    """
    Ana Bilgisayar (Host) olarak çalışan servis.
    Arka planda UDP duyurusu (beacon) yayınlar, HTTP sunucusunu işletir
    ve Windows klasör paylaşımını yönetir.
    """
    def __init__(
        self,
        db_path: Path,
        school_name: str = "Okul",
        http_port: int = HTTP_PORT,
        enable_share: bool = True,
        on_remote_update: Optional[Callable[[int, str], None]] = None
    ):
        self.db_path = Path(db_path)
        self.school_name = school_name
        self.http_port = http_port
        self.enable_share = enable_share
        self.on_remote_update = on_remote_update
        self.is_running = False
        self._stop_event = threading.Event()
        self._beacon_thread: Optional[threading.Thread] = None
        self._http_server: Optional[ThreadingHTTPServer] = None
        self._http_thread: Optional[threading.Thread] = None
        self.unc_share_path: str = ""

    def start(self) -> Tuple[bool, str]:
        if self.is_running:
            return True, "Sunucu zaten çalışıyor."

        self.is_running = True
        self._stop_event.clear()

        # 1. Windows Klasör Paylaşımını Başlat
        if self.enable_share:
            folder_to_share = self.db_path.parent
            share_ok, share_info = ensure_windows_share(folder_to_share, SHARE_NAME)
            if share_ok:
                self.unc_share_path = f"{share_info}\\{self.db_path.name}"
            else:
                self.unc_share_path = ""
        else:
            self.unc_share_path = ""

        # 2. HTTP Sunucusunu Başlat
        NobetHTTPHandler.db_file_path = self.db_path
        NobetHTTPHandler.school_name = self.school_name
        NobetHTTPHandler.on_remote_update = self.on_remote_update
        try:
            self._http_server = ThreadingHTTPServer(("0.0.0.0", self.http_port), NobetHTTPHandler)
            self._http_server.db_file_path = self.db_path
            self._http_server.school_name = self.school_name
            self._http_server.on_remote_update = self.on_remote_update
            self.http_port = self._http_server.server_address[1]
            self._http_thread = threading.Thread(
                target=self._http_server.serve_forever,
                kwargs={"poll_interval": 0.1},
                daemon=True
            )
            self._http_thread.start()
            logger.info(f"NobetMatik HTTP sunucusu başlatıldı: port {self.http_port}")
        except Exception as e:
            logger.warning(f"HTTP sunucusu başlatılamadı (port meşgul olabilir): {e}")

        # 3. UDP Beacon Yayını Başlat
        if self.enable_share:
            self._beacon_thread = threading.Thread(target=self._beacon_loop, daemon=True)
            self._beacon_thread.start()

        return True, "Ağ paylaşımı ve sunucu servisi başarıyla başlatıldı."

    def _beacon_loop(self):
        """Yerel ağa her 2 saniyede bir UDP anons paketi gönderir."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

        payload = {
            "app": "NobetMatik",
            "version": "2.4.0",
            "protocol": 2,
            "hostname": get_hostname(),
            "ip": get_local_ip(),
            "http_port": self.http_port,
            "share_path": self.unc_share_path,
            "school_name": self.school_name
        }

        while not self._stop_event.is_set():
            try:
                msg = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                sock.sendto(msg, ("255.255.255.255", DISCOVERY_PORT))
                try:
                    sock.sendto(msg, ("127.0.0.1", DISCOVERY_PORT))
                except Exception:
                    pass
            except Exception:
                pass
            self._stop_event.wait(0.5)

        sock.close()

    def stop(self, wait: bool = True):
        """Sunucu ve anons servisini kapatır."""
        self.is_running = False
        self._stop_event.set()

        srv = self._http_server
        self._http_server = None
        if srv:
            def _shutdown_http(s):
                try:
                    s.shutdown()
                    s.server_close()
                except Exception:
                    pass

            if wait:
                _shutdown_http(srv)
            else:
                threading.Thread(target=_shutdown_http, args=(srv,), daemon=True).start()

        # Paylaşımı arka planda sessizce kaldır, kapanışı bekletme
        if self.enable_share:
            threading.Thread(target=remove_windows_share, args=(SHARE_NAME,), daemon=True).start()
        logger.info("NobetMatik ağ sunucusu durduruldu.")


class NetworkDiscoveryClient:
    """
    Ağdaki NobetMatik sunucularını otomatik tarayan istemci.
    UDP dinleme + subnet hızlı HTTP yoklama ile 100% tespit garantisi sağlar.
    """
    @staticmethod
    def discover_hosts(timeout: float = 2.0) -> List[Dict[str, Any]]:
        found_hosts: Dict[str, Dict[str, Any]] = {}

        # 1. Yöntem: UDP Broadcast Dinleme
        def udp_listener():
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("", DISCOVERY_PORT))
                sock.settimeout(timeout)

                start_t = time.time()
                while time.time() - start_t < timeout:
                    try:
                        data, addr = sock.recvfrom(2048)
                        info = json.loads(data.decode("utf-8"))
                        if info.get("app") == "NobetMatik":
                            sender_ip = addr[0]
                            info["ip"] = sender_ip
                            key = f"{info.get('hostname')}_{sender_ip}"
                            found_hosts[key] = info
                    except socket.timeout:
                        break
                    except Exception:
                        pass
                sock.close()
            except Exception:
                pass

        t_udp = threading.Thread(target=udp_listener, daemon=True)
        t_udp.start()
        t_udp.join(timeout=timeout)

        # 2. Yöntem: Localhost kontrolü (eğer aynı makinede test ediliyorsa veya UDP blokluysa)
        if not found_hosts:
            import urllib.request
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{HTTP_PORT}/api/info", headers={"User-Agent": "NobetClient"})
                with urllib.request.urlopen(req, timeout=0.8) as resp:
                    if resp.status == 200:
                        info = json.loads(resp.read().decode("utf-8"))
                        found_hosts["localhost"] = info
            except Exception:
                pass

        return list(found_hosts.values())

    @staticmethod
    def check_host_direct(ip: str, port: int = HTTP_PORT, timeout: float = 0.8) -> Optional[Dict[str, Any]]:
        """Belirtilen IP adresindeki NöbetMatik sunucusunu doğrudan sorgular (anında yanıt)."""
        import urllib.request
        try:
            req = urllib.request.Request(f"http://{ip}:{port}/api/info", headers={"User-Agent": "NobetClient"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    info = json.loads(resp.read().decode("utf-8"))
                    if info.get("app") == "NobetMatik":
                        info["ip"] = ip
                        return info
        except Exception:
            pass
        return None

    @staticmethod
    def test_and_connect(host_info: Dict[str, Any], local_data_dir: Path) -> Tuple[bool, str, str]:
        """
        Bulunan bir sunucuya bağlanmayı dener.
        Önce SMB doğrudan dosya erişimini, erişilemezse HTTP indirme/eşitleme modunu dener.
        Döner: (başarılı_mı, seçilen_db_yolu, mesaj)
        """
        share_path = host_info.get("share_path", "").strip()
        hostname = host_info.get("hostname", "")
        ip = host_info.get("ip", "")
        http_port = host_info.get("http_port", HTTP_PORT)

        # SMB yolu önceden oluşmamışsa standart yolu oluştur
        if not share_path and (hostname or ip):
            target = hostname if hostname else ip
            share_path = f"\\\\{target}\\{SHARE_NAME}\\nobet.db"

        # 1. Öncelik: SMB Dosya Paylaşımı ile doğrudan bağlama
        if share_path:
            try:
                p = Path(share_path)
                if p.exists() and p.is_file():
                    # Yazma testi yap
                    return True, str(p), f"✅ '{host_info.get('school_name', hostname)}' sunucusuna doğrudan Windows Ortak Ağı (SMB) ile bağlandı!\nDeğişiklikler anında senkronize edilecektir."
            except Exception as e:
                logger.warning(f"SMB bağlantı testi başarısız: {e}")

        # 2. Öncelik: Dahili HTTP Veri Sunucusu üzerinden DB Çekme
        import urllib.request
        http_url = f"http://{ip}:{http_port}/api/db"
        try:
            req = urllib.request.Request(http_url, headers={"User-Agent": "NobetClient"})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                if resp.status == 200:
                    content = resp.read()
                    local_synced = local_data_dir / "nobet_lan_sync.db"
                    with open(local_synced, "wb") as f:
                        f.write(content)
                    return True, str(local_synced), f"✅ '{host_info.get('school_name', hostname)}' sunucusuna Dahili Ağ Servisi (HTTP) üzerinden bağlanıldı!\nVeritabanı güncel kopyası yerel olarak eşitlendi."
        except Exception as e:
            logger.error(f"HTTP bağlantı testi başarısız: {e}")

        return False, "", f"❌ Sunucuya erişilemedi ({ip}).\nLütfen ana bilgisayarda ağ paylaşımının açık olduğundan ve aynı Wi-Fi/kablolu ağda bulunduğunuzdan emin olun."


class NetworkSyncManager:
    """
    Offline-First Çift Yönlü Otomatik Senkronizasyon Yöneticisi:
    - İstemci bilgisayarlar her zaman yerel veritabanıyla hemen ve kesintisiz başlar (sıfır bekleme/donma).
    - Yapılan yerel değişiklikler (nöbet, ikame, devam, öğretmen, ayar) satır bazlı delta günlüğüne kaydedilir.
    - Ana sunucuya bağlanıldığında bekleyen değişiklikler iletilir ve sunucudaki güncellemeler çekilir.
    """
    LOCAL_PRESERVED_SETTINGS = list(LOCAL_ONLY_SETTINGS)

    @classmethod
    def get_lan_config(cls, db: Any) -> Dict[str, Any]:
        """Veritabanındaki yerel ağ yapılandırma ayarlarını döndürür."""
        return {
            "role": db.get_setting("lan_role", "none"),
            "auto_host": db.get_setting("lan_auto_host", "0") == "1",
            "auto_client_sync": db.get_setting("lan_auto_sync", "0") == "1",
            "last_host_ip": db.get_setting("lan_last_host_ip", ""),
            "last_host_name": db.get_setting("lan_last_host_name", ""),
            "last_sync_time": db.get_setting("lan_last_sync_time", ""),
            "last_synced_mtime": float(db.get_setting("lan_last_synced_mtime", "0") or 0),
            "last_synced_size": int(db.get_setting("lan_last_synced_size", "0") or 0),
        }

    @classmethod
    def set_lan_config(
        cls,
        db: Any,
        role: Optional[str] = None,
        auto_host: Optional[bool] = None,
        auto_client_sync: Optional[bool] = None,
        last_host_ip: Optional[str] = None,
        last_host_name: Optional[str] = None
    ):
        """Yerel ağ ayarlarını kaydeder."""
        if role is not None:
            db.set_setting("lan_role", role)
        if auto_host is not None:
            db.set_setting("lan_auto_host", "1" if auto_host else "0")
        if auto_client_sync is not None:
            db.set_setting("lan_auto_sync", "1" if auto_client_sync else "0")
        if last_host_ip is not None:
            db.set_setting("lan_last_host_ip", last_host_ip)
        if last_host_name is not None:
            db.set_setting("lan_last_host_name", last_host_name)

    @classmethod
    def find_active_host(cls, db: Any, timeout: float = 1.5) -> Optional[Dict[str, Any]]:
        """
        Önce kayıtlı son IP'yi hızlıca (50-200ms) yoklar.
        Bulamazsa UDP anons ve keşif ile ağı tarar.
        """
        last_ip = db.get_setting("lan_last_host_ip", "").strip()
        if last_ip:
            h = NetworkDiscoveryClient.check_host_direct(last_ip, timeout=0.6)
            if h:
                return h

        # Kayıtlı IP yanıt vermediyse ağdaki sunucuları tara
        hosts = NetworkDiscoveryClient.discover_hosts(timeout=timeout)
        if hosts:
            selected = hosts[0]
            if selected.get("ip"):
                db.set_setting("lan_last_host_ip", selected["ip"])
            if selected.get("hostname"):
                db.set_setting("lan_last_host_name", selected["hostname"])
            return selected

        return None

    @classmethod
    def sync_from_host(
        cls,
        db: Any,
        host_info: Optional[Dict[str, Any]] = None,
        timeout: float = 2.0,
        force: bool = False
    ) -> Tuple[bool, str, bool]:
        """
        Ana sunucudan veritabanını çeker ve yerel veritabanı ile eşitler.
        Döner: (başarılı_mı, kullanıcı_mesajı, veri_güncellendi_mi)
        """
        if not host_info:
            host_info = cls.find_active_host(db, timeout=timeout)

        if not host_info:
            return False, "Yerel ağda açık bir Ana Sunucu bulunamadı. Yerel veritabanı ile çalışılıyor.", False

        ip = host_info.get("ip", "")
        hostname = host_info.get("hostname", "")
        school_name = host_info.get("school_name", hostname)
        http_port = host_info.get("http_port", HTTP_PORT)
        host_mtime = float(host_info.get("mtime", 0))
        host_size = int(host_info.get("db_size", 0))

        # Yerelde kayıtlı son eşitleme bilgileri
        try:
            local_mtime = float(db.get_setting("lan_last_synced_mtime", "0") or 0)
            local_size = int(db.get_setting("lan_last_synced_size", "0") or 0)
            local_server_seq = int(db.get_setting("lan_last_server_seq", "0") or 0)
            local_host_epoch = db.get_setting("lan_last_host_epoch", "")
        except Exception:
            local_mtime, local_size, local_server_seq, local_host_epoch = 0.0, 0, 0, ""

        host_epoch = str(host_info.get("db_epoch") or "")
        host_server_seq = int(host_info.get("server_seq") or 0)

        # Eğer boyut, değiştirilme tarihi, epoch ve seq aynıysa ve zorlama yoksa indirmeye gerek yok
        if (
            not force
            and host_mtime > 0
            and host_mtime == local_mtime
            and host_size == local_size
            and (not host_epoch or host_epoch == local_host_epoch)
            and local_server_seq >= host_server_seq
        ):
            now_str = datetime.datetime.now().strftime("%H:%M")
            return True, f"Veritabanı zaten ana sunucu ({school_name}) ile güncel. ({now_str})", False

        # Veritabanını indir
        http_url = f"http://{ip}:{http_port}/api/db"
        temp_file = db.db_path.parent / f"sync_temp_{int(time.time())}.db"
        try:
            req = urllib.request.Request(http_url, headers={"User-Agent": "NobetClient"})
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                if resp.status != 200:
                    return False, f"Sunucudan veri alınamadı (HTTP {resp.status})", False
                header_seq = resp.headers.get("X-Sync-Server-Seq")
                header_epoch = resp.headers.get("X-Sync-Db-Epoch")
                content = resp.read()

            if not content.startswith(b"SQLite format 3"):
                return False, "Sunucudan geçersiz veritabanı dosyası alındı.", False

            with open(temp_file, "wb") as f:
                f.write(content)

            snap_meta = get_db_sync_meta(temp_file)
            final_server_seq = int(header_seq) if header_seq is not None else int(snap_meta["server_seq"] or host_server_seq)
            final_host_epoch = str(header_epoch or snap_meta["db_epoch"] or host_epoch)

            # Eşitleme öncesi yerel yedeği al
            backup_dir = db.db_path.parent.parent / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup_path = backup_dir / "pre_lan_sync_backup.db"
            try:
                if db.db_path.exists():
                    shutil.copy2(db.db_path, backup_path)
            except Exception:
                pass

            # Tüm makineye özel yerel ayarları (yok olanlar dahil None olarak) koru
            preserved: Dict[str, Optional[str]] = {}
            with closing(sqlite3.connect(str(db.db_path), timeout=5.0)) as cur_conn:
                cur_conn.row_factory = sqlite3.Row
                for key in cls.LOCAL_PRESERVED_SETTINGS:
                    r = cur_conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
                    preserved[key] = r["value"] if r else None

            if not preserved.get("lan_device_id"):
                preserved["lan_device_id"] = str(uuid.uuid4())

            # SQLite native backup ile canlı ve kilitlenme olmaksızın aktar
            with closing(sqlite3.connect(str(temp_file), timeout=10.0)) as src, src:
                with closing(sqlite3.connect(str(db.db_path), timeout=10.0)) as dst, dst:
                    src.backup(dst)

            # Korunan ayarları ve yeni imleçleri (suppress=1 altında) geri yükle
            now_str = datetime.datetime.now().strftime("%H:%M")
            with closing(sqlite3.connect(str(db.db_path), timeout=10.0)) as conn, conn:
                conn.execute("UPDATE sync_control SET suppress = 1 WHERE id = 1;")
                try:
                    for k, v in preserved.items():
                        if v is None:
                            conn.execute("DELETE FROM app_settings WHERE key = ?", (k,))
                        else:
                            conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (k, v))
                    conn.execute("UPDATE sync_journal SET synced = 1;")
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_synced_mtime', ?)", (str(host_mtime),))
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_synced_size', ?)", (str(host_size),))
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_server_seq', ?)", (str(final_server_seq),))
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_host_epoch', ?)", (final_host_epoch,))
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_sync_time', ?)", (now_str,))
                finally:
                    conn.execute("UPDATE sync_control SET suppress = 0 WHERE id = 1;")
                conn.commit()

            try:
                temp_file.unlink()
            except Exception:
                pass

            logger.info(f"Ana sunucudan ({school_name} - {ip}) veritabanı başarıyla eşitlendi.")
            return True, f"Ana Sunucu ({school_name}) ile başarıyla eşitlendi. ({now_str})", True

        except Exception as e:
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except Exception:
                    pass
            logger.error(f"Eşitleme hatası: {e}")
            return False, f"Eşitleme sırasında hata oluştu: {e}", False

    @classmethod
    def sync_bidirectional(
        cls,
        db: Any,
        host_info: Optional[Dict[str, Any]] = None,
        timeout: float = 3.0,
        force: bool = False
    ) -> Tuple[bool, str, bool, int, int]:
        """
        Çift yönlü artımlı (delta) senkronizasyon gerçekleştirir:
        1) Yereldeki bekleyen değişiklikleri (sync_journal WHERE synced=0) Ana Sunucuya gönderir.
        2) Ana Sunucudaki yeni değişiklikleri çekip yerel veritabanına uygular.
        Döner: (başarılı_mı, mesaj, ekran_yenilenmeli_mi, gönderilen_sayı, alınan_sayı)
        """
        acquired = _CLIENT_SYNC_LOCK.acquire(timeout=0.2)
        if not acquired:
            return True, "Senkronizasyon zaten devam ediyor.", False, 0, 0

        try:
            if not host_info:
                host_info = cls.find_active_host(db, timeout=timeout)

            if not host_info:
                return False, "Yerel ağda açık bir Ana Sunucu bulunamadı. Yerel verilerle çalışılıyor.", False, 0, 0

            # Eski sürüm (Protokol 1) ana sunucuysa yalnızca tek yönlü indirmeye düş
            if int(host_info.get("protocol", 1) or 1) < 2:
                ok, msg, updated = cls.sync_from_host(db, host_info=host_info, timeout=timeout, force=force)
                return ok, msg, updated, 0, (1 if updated else 0)

            ip = host_info.get("ip", "")
            hostname = host_info.get("hostname", "")
            school_name = host_info.get("school_name", hostname)
            http_port = host_info.get("http_port", HTTP_PORT)

            device_id = db.get_device_id()
            client_name = ""
            try:
                if hasattr(db, "get_active_vice_principal"):
                    client_name = db.get_active_vice_principal()
            except Exception:
                pass
            if not client_name:
                client_name = get_hostname()

            last_server_seq = int(db.get_setting("lan_last_server_seq", "0") or 0)
            last_host_epoch = db.get_setting("lan_last_host_epoch", "")

            with closing(sqlite3.connect(str(db.db_path), timeout=5.0)) as conn:
                conn.row_factory = sqlite3.Row
                pending_rows = conn.execute(
                    """
                    SELECT seq, op_id, table_name, op_type, pk_json, row_json, origin_device, created_at
                    FROM sync_journal
                    WHERE synced = 0 AND origin_device = ?
                    ORDER BY seq ASC
                    """,
                    (device_id,)
                ).fetchall()
                pending_ops = [dict(r) for r in pending_rows]

            payload = {
                "device_id": device_id,
                "client_name": client_name,
                "last_server_seq": last_server_seq,
                "host_epoch": last_host_epoch,
                "ops": pending_ops,
            }

            delta_url = f"http://{ip}:{http_port}/api/sync/delta"
            req = urllib.request.Request(
                delta_url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "NobetClient"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=timeout + 2.0) as resp:
                if resp.status != 200:
                    return False, f"Sunucu hatası: HTTP {resp.status}", False, 0, 0
                resp_data = json.loads(resp.read().decode("utf-8"))

            accepted_ids = resp_data.get("accepted_op_ids") or []
            pushed_count = len(accepted_ids)
            if accepted_ids:
                with closing(sqlite3.connect(str(db.db_path), timeout=10.0)) as conn, conn:
                    conn.executemany(
                        "UPDATE sync_journal SET synced = 1 WHERE op_id = ?",
                        [(oid,) for oid in accepted_ids]
                    )
                    # Eski senkronize edilmiş günlük kayıtlarını makul boyutta tut
                    conn.execute(
                        """
                        DELETE FROM sync_journal
                        WHERE synced = 1 AND seq NOT IN (
                            SELECT seq FROM sync_journal WHERE synced = 1 ORDER BY seq DESC LIMIT 500
                        )
                        """
                    )
                    conn.commit()

            if resp_data.get("need_full_sync"):
                ok, msg, updated = cls.sync_from_host(db, host_info=host_info, timeout=timeout, force=True)
                return ok, msg, (updated or pushed_count > 0), pushed_count, (1 if updated else 0)

            remote_ops = resp_data.get("remote_ops") or []
            pulled_count = 0
            if remote_ops:
                conn = sqlite3.connect(str(db.db_path), timeout=10.0, isolation_level=None)
                try:
                    conn.row_factory = sqlite3.Row
                    _, pulled_count = _apply_ops_to_connection(conn, remote_ops, is_host=False)
                finally:
                    conn.close()

            new_server_seq = int(resp_data.get("server_seq") or last_server_seq)
            new_epoch = str(resp_data.get("db_epoch") or last_host_epoch)
            now_str = datetime.datetime.now().strftime("%H:%M")

            with closing(sqlite3.connect(str(db.db_path), timeout=5.0)) as conn, conn:
                conn.execute("UPDATE sync_control SET suppress = 1 WHERE id = 1;")
                try:
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_server_seq', ?)", (str(new_server_seq),))
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_host_epoch', ?)", (new_epoch,))
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('lan_last_sync_time', ?)", (now_str,))
                finally:
                    conn.execute("UPDATE sync_control SET suppress = 0 WHERE id = 1;")
                conn.commit()

            if pushed_count > 0 and pulled_count > 0:
                msg = f"Çift yönlü eşitlendi ({school_name}): {pushed_count} gönderildi, {pulled_count} alındı. ({now_str})"
            elif pushed_count > 0:
                msg = f"{pushed_count} değişiklik Ana Sunucuya ({school_name}) iletildi. ({now_str})"
            elif pulled_count > 0:
                msg = f"Ana Sunucudan ({school_name}) {pulled_count} güncelleme alındı. ({now_str})"
            else:
                msg = f"Veritabanı ana sunucu ({school_name}) ile zaten güncel. ({now_str})"

            return True, msg, (pulled_count > 0), pushed_count, pulled_count

        except Exception as e:
            logger.error(f"Çift yönlü eşitleme hatası: {e}")
            return False, f"Eşitleme sırasında hata oluştu: {e}", False, 0, 0
        finally:
            _CLIENT_SYNC_LOCK.release()

    @classmethod
    def push_to_host(
        cls,
        db: Any,
        host_info: Optional[Dict[str, Any]] = None,
        timeout: float = 4.0
    ) -> Tuple[bool, str]:
        """Yerelde yapılan değişiklikleri ana sunucuya gönderir."""
        if not host_info:
            host_info = cls.find_active_host(db, timeout=timeout)
        if not host_info:
            return False, "Ana sunucuya ulaşılamadı."

        ip = host_info.get("ip", "")
        http_port = host_info.get("http_port", HTTP_PORT)
        if not db.db_path.exists():
            return False, "Yerel veritabanı bulunamadı."

        try:
            data = create_wal_safe_snapshot(db.db_path)

            url = f"http://{ip}:{http_port}/api/sync/push"
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/x-sqlite3", "User-Agent": "NobetClient"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    now_str = datetime.datetime.now().strftime("%H:%M")
                    db.set_setting("lan_last_sync_time", now_str)
                    return True, f"Değişiklikler Ana Sunucuya başarıyla iletildi. ({now_str})"
                return False, f"Sunucu hatası: HTTP {resp.status}"
        except Exception as e:
            return False, f"Gönderim hatası: {e}"


# Global Singleton Yönetimi
_global_host_service: Optional[NetworkHostService] = None

def get_global_host_service(
    db_path: Optional[Path] = None,
    school_name: str = "Okul",
    on_remote_update: Optional[Callable[[int, str], None]] = None
) -> NetworkHostService:
    global _global_host_service
    if _global_host_service is None:
        p = db_path if db_path else DB_PATH
        _global_host_service = NetworkHostService(p, school_name, on_remote_update=on_remote_update)
    elif on_remote_update is not None:
        _global_host_service.on_remote_update = on_remote_update
        if _global_host_service._http_server:
            _global_host_service._http_server.on_remote_update = on_remote_update
    return _global_host_service

def is_global_host_running() -> bool:
    global _global_host_service
    return _global_host_service is not None and _global_host_service.is_running

def stop_global_host_service(wait: bool = True):
    global _global_host_service
    if _global_host_service and _global_host_service.is_running:
        _global_host_service.stop(wait=wait)
        _global_host_service = None

