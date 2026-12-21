#!/usr/bin/env python3
"""Minimal health endpoint: GET /health -> 200 if the server is healthy, else 503."""
import json
import os
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("HEALTH_PORT", "8080"))
MAX_DISK_PCT = float(os.environ.get("HEALTH_MAX_DISK_PCT", "90"))
MIN_MEM_AVAIL_PCT = float(os.environ.get("HEALTH_MIN_MEM_AVAIL_PCT", "10"))
MAX_LOAD_PER_CPU = float(os.environ.get("HEALTH_MAX_LOAD_PER_CPU", "2.0"))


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


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?", 1)[0] != "/health":
            self._send(404, {"error": "not found"})
            return
        try:
            healthy, body = check()
            self._send(200 if healthy else 503, body)
        except Exception as e:  # a failing check means unhealthy, not a crash
            self._send(503, {"status": "error", "error": str(e)})

    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        # One line per request in the journal (systemd adds the timestamp):
        # <client ip> "<request line>" <status> <size>
        print(f"{self.client_address[0]} {fmt % args}", file=sys.stderr, flush=True)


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
