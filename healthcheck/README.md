# healthcheck

Minimal HTTP health endpoint, Python standard library only.

`GET /health` returns `200` when the server is healthy, otherwise `503`, with a JSON body showing each check:

| Check  | Healthy when                          | Env var                    | Default |
|--------|---------------------------------------|----------------------------|---------|
| disk   | `/` usage below limit (%)             | `HEALTH_MAX_DISK_PCT`      | 90      |
| memory | available memory above limit (%)      | `HEALTH_MIN_MEM_AVAIL_PCT` | 10      |
| load   | 1-min load below limit × CPU count    | `HEALTH_MAX_LOAD_PER_CPU`  | 2.0     |

Port: `HEALTH_PORT` (default 8080).

## Install

```sh
mkdir -p /opt/healthcheck
cp health.py /opt/healthcheck/ && chmod 755 /opt/healthcheck/health.py
cp healthcheck.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now healthcheck
curl -i http://localhost:8080/health
```

systemd restarts the service if it crashes (`Restart=always`) and starts it at boot (`enabled`).
