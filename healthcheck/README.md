# healthcheck

Minimal HTTP service, Python standard library only. Port: `HEALTH_PORT` (default 8080).

## GET /health

Returns `200` when the server is healthy, otherwise `503`, with a JSON body showing each check:

| Check  | Healthy when                          | Env var                    | Default |
|--------|---------------------------------------|----------------------------|---------|
| disk   | `/` usage below limit (%)             | `HEALTH_MAX_DISK_PCT`      | 90      |
| memory | available memory above limit (%)      | `HEALTH_MIN_MEM_AVAIL_PCT` | 10      |
| load   | 1-min load below limit × CPU count    | `HEALTH_MAX_LOAD_PER_CPU`  | 2.0     |
| services | every own component installed fine and its systemd units work | | |

`services` lists each component that `brain-install` manages (see `brain-install/README.md`), with its version, install time and the state of each of its units (the `.service`, `.timer`, `.socket` files in its folder):

- a timer or socket works when it is active;
- a service started by a timer or socket works when its last run succeeded;
- any other service works when it is running.

So a stopped or failed service, or a failed install, makes `/health` answer `503`.

```json
"services": {
  "ok": true,
  "components": {
    "brain-sync": {
      "ok": true, "version": "f0a9b8d60b14", "installed_at": "2026-12-21T08:55:02+00:00",
      "units": {
        "brain-sync.service": {"ok": true, "state": "inactive (dead)", "last_run": "success"},
        "brain-sync.timer": {"ok": true, "state": "active (waiting)"}
      }
    }
  }
}
```

## GET /install

Installs or updates the server from `/root/brain` with `brain-install` (see `brain-install/README.md`): syncs with GitHub, then installs new components and updates changed ones.

Needs the install token, kept in `/etc/healthcheck/install-token` on the server (made on first install):

```sh
curl -H "Authorization: Bearer <token>" http://<server>:8080/install
curl "http://<server>:8080/install?token=<token>"
```

- `200`: all went fine. The JSON lists `installed`, `updated` and `unchanged` components, with each install script's output.
- `500`: something failed. `error` says what; `failed` and `sync` hold the output.
- `403`: missing or wrong token.

The call waits until the install is done (at most 30 minutes, `INSTALL_TIMEOUT`).

The service runs as the unprivileged system user `healthcheck` (made by `install.sh`); the install itself runs as root in `brain-install`, which this service starts through `/run/brain-install.sock`. To change the token, edit the file and restart the service.

## Logging

Logs go to the systemd journal (`journalctl -u healthcheck -f`), one line per request with the client IP (token values are hidden):

```
203.0.113.7 "GET /health HTTP/1.1" 200 -
203.0.113.7 "GET /install?token=*** HTTP/1.1" 200 -
203.0.113.7 connection closed by client (ConnectionResetError)
```

Clients that hang up mid-request (reset, broken pipe, timeout), common with internet scanners, get the one-line note above instead of a traceback. Any other error is still logged with a full traceback.

## Install

```sh
sh install.sh
curl -i http://localhost:8080/health
```

systemd restarts the service if it crashes (`Restart=always`) and starts it at boot (`enabled`).
