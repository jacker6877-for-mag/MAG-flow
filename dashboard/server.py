"""에이전트 모니터링 대시보드 서버 (읽기 전용, 표준 라이브러리만).

  python dashboard/server.py --setup     # 계정·비밀번호·인증서 만들기 (처음 한 번)
  python dashboard/server.py             # https://<이 PC>:8443
"""
import argparse
import datetime as dt
import getpass
import hashlib
import hmac
import json
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dashboard import data  # noqa: E402

ITER = 200_000
SESSION_S = 12 * 3600
LOCK_S = 15 * 60
MAX_FAILS = 5
REQUEST_S = 30     # 연결 하나가 쓸 수 있는 전체 시간
MAX_CONN = 64      # 동시에 처리하는 연결
MAX_CONN_IP = 8    # 같은 IP의 동시 연결
MAX_IPS = 2        # 동시에 보는 IP 수 (사용자 결정 2026-12-18)
ACTIVE_S = 90      # 이 시간 안에 요청이 있었던 IP를 '보는 중'으로 센다 (화면은 10초마다 새로 읽는다)
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/login": ("login.html", "text/html; charset=utf-8")}
PUBLIC = {"/login", "/style.css"}
LOGIN_MSG = {"1": "이름 또는 비밀번호가 맞지 않습니다.",
             "2": "로그인 시도가 너무 많습니다. 15분 뒤에 다시 시도하세요.",
             "3": "이미 다른 두 곳에서 보고 있습니다. 한 곳을 닫고 잠시 뒤 다시 시도하세요."}


def hash_password(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, ITER)
    return f"pbkdf2${ITER}${salt.hex()}${h.hex()}"


def verify_password(pw, stored):
    try:
        _, it, salt, want = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(got.hex(), want)
    except (ValueError, AttributeError):
        return False


class Auth:
    def __init__(self, user, stored):
        self.user, self.stored = user, stored
        self.sessions, self.fails, self.seen = {}, {}, {}
        self.lock, self.hash_lock = threading.Lock(), threading.Lock()

    def _recent(self, ip, now):
        return [t for t in self.fails.get(ip, []) if now - t < LOCK_S]

    def locked(self, ip, now):
        with self.lock:
            return len(self._recent(ip, now)) >= MAX_FAILS

    def login(self, ip, user, pw, now):
        with self.lock:
            mine = self._recent(ip, now)
            if len(mine) >= MAX_FAILS:  # 잠긴 동안은 해시 계산도 하지 않는다
                return None
            if len(self.fails) > 1000:
                self.fails = {k: v for k, v in self.fails.items() if now - v[-1] < LOCK_S}
            # 해시 계산 전에 먼저 적는다: 한꺼번에 보낸 시도도 모두 세어 잠금을 못 넘게 한다. 성공하면 지운다.
            self.fails[ip] = mine + [now]
        with self.hash_lock:  # 해시 계산은 한 번에 하나 → 로그인 폭주가 CPU를 코어 하나 넘게 쓰지 못한다
            ok = hmac.compare_digest(user.encode(), self.user.encode()) & verify_password(pw, self.stored)
        with self.lock:
            if not ok:
                return None
            self.fails.pop(ip, None)
            self.sessions = {k: v for k, v in self.sessions.items() if v > now}
            token = secrets.token_urlsafe(32)
            self.sessions[token] = now + SESSION_S
            return token

    def check(self, token, now):
        with self.lock:
            return bool(token) and self.sessions.get(token, 0) > now

    def admit(self, ip, now):
        """로그인한 요청이 들어올 때마다 부른다. 최근에 본 IP가 이미 MAX_IPS개면 새 IP는 거절한다."""
        with self.lock:
            self.seen = {k: t for k, t in self.seen.items() if now - t < ACTIVE_S}
            if ip not in self.seen and len(self.seen) >= MAX_IPS:
                return False
            self.seen[ip] = now
            return True

    def logout(self, token, ip=None):
        with self.lock:
            self.sessions.pop(token, None)
            self.seen.pop(ip, None)  # 로그아웃하면 자리를 바로 비운다


class BadRequest(Exception):
    pass


def make_handler(cfg, auth):
    root, repo, ref = Path(cfg["root"]), Path(cfg["repo"]), cfg["ref"]
    secure = "; Secure" if cfg.get("tls", True) else ""
    cache, cache_lock = {}, threading.Lock()

    def cached(key, ttl, fn):
        now = time.time()
        with cache_lock:
            hit = cache.get(key)
            if hit and now - hit[0] < ttl:
                return hit[1]
        val = fn()
        with cache_lock:
            cache[key] = (now, val)
        return val

    def reg():
        return cached("reg", 60, lambda: data.registry(repo, ref))

    def sessions():
        return cached("sessions", 60, lambda: data.session_index(root, Path.home() / ".claude"))

    def api(path, q):
        def arg(k):
            return q.get(k, [""])[0]

        def project():
            p = arg("project")
            if p not in cached("projects", 5, lambda: data.projects(root)):
                raise BadRequest
            return p

        if path == "/api/projects":
            names = cached("projects", 5, lambda: data.projects(root))

            def mtime(p):
                try:
                    return (root / "projects" / p / "98-Bus" / "events.jsonl").stat().st_mtime
                except OSError:
                    return 0
            return {"projects": names, "default": max(names, key=mtime, default=None)}
        if path == "/api/state":
            p = project()
            return cached(("state", p), 5, lambda: data.state(root, p, reg(), sessions()))
        if path == "/api/request":
            p, rid = project(), arg("id")
            if not data.ID_RE.fullmatch(rid):
                raise BadRequest
            return data.request_detail(root, p, rid)
        if path == "/api/artifact":
            p, rid, n = project(), arg("id"), arg("n")
            if not data.ID_RE.fullmatch(rid) or not n.isdecimal() or len(n) > 4:
                raise BadRequest
            return data.artifact(root, p, rid, int(n))
        if path == "/api/agent":
            name = arg("name")
            if name not in data.NAMES:
                raise BadRequest
            return cached(("agent", name), 30, lambda: data.agent_detail(repo, ref, name, reg()))
        if path == "/api/commit":
            sha = arg("h")
            if not data.SHA_RE.fullmatch(sha):
                raise BadRequest
            return cached(("commit", sha), 600, lambda: data.commit_detail(repo, sha))
        if path == "/api/git":
            return cached("git", 30, lambda: data.git_graph(repo))
        if path == "/api/usage":
            return cached("usage", 60, lambda: data.usage(root, Path.home() / ".claude", dt.date.today(), reg()))
        return None

    class Handler(BaseHTTPRequestHandler):
        timeout = 10  # recv 한 번의 시간 제한

        def setup(self):
            super().setup()
            # recv 시간 제한만으로는 1바이트씩 천천히 보내는 연결을 못 끊는다 → 연결 전체에 시간 제한
            self.killer = threading.Timer(REQUEST_S, self.kill)
            self.killer.daemon = True
            self.killer.start()

        def kill(self):
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        def finish(self):
            self.killer.cancel()
            try:
                super().finish()
            except OSError:
                pass
        server_version, sys_version = "dashboard", ""

        def log_message(self, *a):
            pass

        def send(self, code, body=b"", ctype="text/plain; charset=utf-8", headers=()):
            self.send_response(code)
            hs = {"Content-Type": ctype, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                  "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
                  "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}
            hs.update(headers)
            for k, v in hs.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def token(self):
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "sid":
                    return v
            return None

        def do_GET(self):
            u = urlsplit(self.path)
            path, q = u.path, parse_qs(u.query)
            if path not in PUBLIC and not auth.check(self.token(), time.time()):
                if path.startswith("/api/"):
                    return self.send(401, b"login required")
                return self.send(302, headers=[("Location", "/login")])
            if path not in PUBLIC and not auth.admit(self.client_address[0], time.time()):
                log(f"too-many-ips {self.client_address[0]}")
                if path.startswith("/api/"):
                    return self.send(429, b"too many viewers")
                return self.send(302, headers=[("Location", "/login?e=3")])
            if path in STATIC:
                name, ctype = STATIC[path]
                body = (HERE / "static" / name).read_bytes()
                if path == "/login":
                    msg = LOGIN_MSG.get(q.get("e", [""])[0], "")
                    body = body.replace(b"<!--MSG-->", msg.encode("utf-8"))
                return self.send(200, body, ctype)
            try:
                out = api(path, q)
            except BadRequest:
                return self.send(400, b"bad request")
            except Exception as e:  # 데이터 한 곳이 깨져도 서버는 계속 돈다
                log(f"error {path} {type(e).__name__}: {e}")
                return self.send(500, b"error")
            if out is None:
                return self.send(404, b"not found")
            if isinstance(out, tuple):  # 산출물 파일. 에이전트가 만든 것이라 스크립트·외부 요청을 막아서 보낸다
                body, ctype = out
                csp = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"
                return self.send(200, body, ctype, {
                    "X-Frame-Options": "SAMEORIGIN",
                    "Content-Security-Policy": csp if ctype == "application/pdf" else "sandbox; " + csp})
            body = json.dumps(out, ensure_ascii=False).encode("utf-8")
            etag = '"' + hashlib.sha1(body).hexdigest()[:16] + '"'
            if self.headers.get("If-None-Match") == etag:
                return self.send(304, headers=[("ETag", etag), ("Cache-Control", "private, no-cache")])
            self.send(200, body, "application/json; charset=utf-8", [("ETag", etag), ("Cache-Control", "private, no-cache")])

        do_HEAD = do_GET

        def do_POST(self):
            path = urlsplit(self.path).path
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                return self.send(403, b"forbidden")
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if not 0 <= n <= 4096:
                return self.send(413, b"too large")
            form = parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
            if path == "/login":
                ip, now = self.client_address[0], time.time()
                if auth.locked(ip, now):
                    log(f"locked {ip}")
                    return self.send(303, headers=[("Location", "/login?e=2")])
                tok = auth.login(ip, form.get("user", [""])[0], form.get("password", [""])[0], now)
                if not tok:
                    log(f"login-fail {ip}")
                    return self.send(303, headers=[("Location", "/login?e=1")])
                log(f"login-ok {ip}")
                return self.send(303, headers=[("Location", "/"), ("Set-Cookie",
                                 f"sid={tok}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_S}{secure}")])
            if path == "/logout":
                auth.logout(self.token(), self.client_address[0])
                return self.send(303, headers=[("Location", "/login"), ("Set-Cookie",
                                 f"sid=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0{secure}")])
            self.send(404, b"not found")

    return Handler


_log_lock = threading.Lock()


def log(msg):
    path = HERE / "access.log"
    with _log_lock:
        try:
            if path.stat().st_size > 1_000_000:  # 로그인 시도로 디스크를 채우지 못하게 1MB에서 한 번 돌린다
                path.replace(HERE / "access.log.1")
        except OSError:
            pass
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {msg}\n")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *a):
        super().__init__(*a)
        self.conns, self.conn_lock = {}, threading.Lock()

    def handle_error(self, request, client_address):
        pass  # 끊긴 연결·TLS 실패는 흔하다. 기록하지 않는다.

    def process_request(self, request, client_address):
        ip = client_address[0]
        with self.conn_lock:
            full = sum(self.conns.values()) >= MAX_CONN or self.conns.get(ip, 0) >= MAX_CONN_IP
            if not full:
                self.conns[ip] = self.conns.get(ip, 0) + 1
        if full:  # 스레드를 만들지 않고 바로 끊는다
            return self.shutdown_request(request)
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self.conn_lock:
                n = self.conns.get(client_address[0], 1) - 1
                if n > 0:
                    self.conns[client_address[0]] = n
                else:
                    self.conns.pop(client_address[0], None)


def find_openssl():
    for c in ("openssl", r"C:\Program Files\Git\usr\bin\openssl.exe", r"C:\Program Files\Git\mingw64\bin\openssl.exe"):
        p = shutil.which(c)
        if p:
            return p
    return None


def setup(cfg_path, host):
    cfg = json.loads(cfg_path.read_text("utf-8")) if cfg_path.exists() else {}
    user = input(f"사용자 이름 [{cfg.get('user', 'admin')}]: ").strip() or cfg.get("user", "admin")
    while True:
        pw = getpass.getpass("비밀번호 (12자 이상): ")
        if len(pw) < 12:
            print("12자 이상으로 정하세요.")
        elif pw != getpass.getpass("한 번 더: "):
            print("두 입력이 다릅니다.")
        else:
            break
    cfg.update({"user": user, "password": hash_password(pw)})
    cfg.setdefault("port", 8443)
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf-8")
    print(f"저장: {cfg_path}")
    make_cert(host)


def make_cert(host):
    cert, key = HERE / "cert.pem", HERE / "key.pem"
    if cert.exists():
        return
    exe = find_openssl()
    if not exe:
        sys.exit("openssl을 찾지 못했습니다. Git for Windows를 설치하거나 cert.pem·key.pem을 dashboard/에 직접 두세요.")
    subprocess.run([exe, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650",
                    "-keyout", str(key), "-out", str(cert), "-subj", f"/CN={host}",
                    "-addext", f"subjectAltName=DNS:{host}"], check=True)
    print(f"인증서: {cert}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=HERE / "config.local.json")
    ap.add_argument("--setup", action="store_true", help="계정·비밀번호·인증서 만들기")
    ap.add_argument("--host", default="jacker1418.iptime.org", help="인증서에 넣을 주소 (--setup)")
    ap.add_argument("--no-tls", action="store_true", help="시험용: 127.0.0.1에만 HTTP로 연다")
    a = ap.parse_args()
    if a.setup:
        return setup(a.config, a.host)
    if not a.config.exists():
        sys.exit("설정이 없습니다. 먼저: python dashboard/server.py --setup")
    cfg = json.loads(a.config.read_text("utf-8"))
    repo = HERE.parent
    common = data.git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    cfg.setdefault("root", str(Path(common).parent) if common else str(repo))
    cfg.setdefault("ref", "origin/master")
    cfg.update(repo=str(repo), tls=not a.no_tls)
    port = int(cfg.get("port", 8443))
    httpd = Server(("127.0.0.1" if a.no_tls else "0.0.0.0", port),
                   make_handler(cfg, Auth(cfg["user"], cfg["password"])))
    if not a.no_tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(HERE / "cert.pem", HERE / "key.pem")
        # 악수를 accept()에서 하면 느린 접속 하나가 전체를 멈춘다 → 처리 스레드의 첫 읽기에서 하게 둔다.
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True, do_handshake_on_connect=False)
    print(f"대시보드: {'http' if a.no_tls else 'https'}://localhost:{port}  (데이터 {cfg['root']}, 기준 {cfg['ref']})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
