#!/usr/bin/env python3
"""Minimal health endpoint.

GET /health  -> 200 if the server is healthy, else 503.
GET /install -> (needs the install token) installs/updates the server from /root/brain
                via brain-install; 200 with what changed, or 500 with what went wrong.
"""
import hmac
import json
import os
import re
import shutil
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PORT = int(os.environ.get("HEALTH_PORT", "8080"))
MAX_DISK_PCT = float(os.environ.get("HEALTH_MAX_DISK_PCT", "90"))
MIN_MEM_AVAIL_PCT = float(os.environ.get("HEALTH_MIN_MEM_AVAIL_PCT", "10"))
MAX_LOAD_PER_CPU = float(os.environ.get("HEALTH_MAX_LOAD_PER_CPU", "2.0"))
INSTALL_SOCKET = os.environ.get("INSTALL_SOCKET", "/run/brain-install.sock")
INSTALL_TIMEOUT = float(os.environ.get("INSTALL_TIMEOUT", "1800"))


def check():
    checks = {}

    du = shutil.disk_usage("/")
    disk_pct = du.used / du.total * 100
    checks["disk"] = {"ok": disk_pct < MAX_DISK_PCT, "used_pct": round(disk_pct, 1)}

    mem = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0])
    avail_pct = mem["MemAvailable"] / mem["MemTotal"] * 100
    checks["memory"] = {"ok": avail_pct > MIN_MEM_AVAIL_PCT, "available_pct": round(avail_pct, 1)}

    load1 = os.getloadavg()[0]
    cpus = os.cpu_count() or 1
    checks["load"] = {"ok": load1 < MAX_LOAD_PER_CPU * cpus, "load1": round(load1, 2), "cpus": cpus}

    healthy = all(c["ok"] for c in checks.values())
    return healthy, {"status": "ok" if healthy else "unhealthy", "checks": checks}


def install_token():
    """The secret for /install, handed over by systemd (LoadCredential). None if missing."""
    creds = os.environ.get("CREDENTIALS_DIRECTORY")
    if not creds:
        return None
    try:
        with open(os.path.join(creds, "install-token")) as f:
            return f.read().strip() or None
    except OSError:
        return None


def run_install():
    """Ask the root-owned brain-install service to run; return (http code, body)."""
    raw = b""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(INSTALL_TIMEOUT)
            s.connect(INSTALL_SOCKET)
            while chunk := s.recv(65536):
                raw += chunk
    except OSError as e:
        return 500, {"status": "error", "error": f"Could not run the installer: {e}"}
    try:
        result = json.loads(raw)
    except ValueError:
        text = raw.decode(errors="replace").strip()
        return 500, {"status": "error", "error": "The installer gave no valid result",
                     "output": text[-4000:]}
    return (200 if result.get("status") == "ok" else 500), result


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/health":
            try:
                healthy, body = check()
                self._send(200 if healthy else 503, body)
            except Exception as e:  # a failing check means unhealthy, not a crash
                self._send(503, {"status": "error", "error": str(e)})
        elif url.path == "/install":
            if not self._install_allowed(url):
                self._send(403, {"error": "forbidden"})
                return
            code, body = run_install()
            self._send(code, body)
        else:
            self._send(404, {"error": "not found"})

    def _install_allowed(self, url):
        expected = install_token()
        auth = self.headers.get("Authorization", "")
        given = (auth[7:] if auth.startswith("Bearer ") else None) \
            or self.headers.get("X-Install-Token") \
            or parse_qs(url.query).get("token", [None])[0]
        return bool(expected and given) and hmac.compare_digest(given.encode(), expected.encode())

    def _send(self, code, body):
        data = (json.dumps(body, indent=2) + "\n").encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        # One line per request in the journal (systemd adds the timestamp):
        # <client ip> "<request line>" <status> <size>   (token values hidden)
        msg = re.sub(r"(token=)[^&\s\"]*", r"\1***", fmt % args)
        print(f"{self.client_address[0]} {msg}", file=sys.stderr, flush=True)


# Clients that hang up mid-request (common with internet scanners): not our error.
QUIET_ERRORS = (ConnectionResetError, BrokenPipeError, TimeoutError)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, QUIET_ERRORS):
            print(f"{client_address[0]} connection closed by client ({type(exc).__name__})",
                  file=sys.stderr, flush=True)
            return
        super().handle_error(request, client_address)  # full traceback for real bugs


if __name__ == "__main__":
    Server(("0.0.0.0", PORT), Handler).serve_forever()
