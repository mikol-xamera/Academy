# brain-sync

Keeps `/root/brain` checked out from this repo (`main`) and in sync with GitHub.

- If `/root/brain` is missing, it clones the repo there.
- Otherwise it fetches and:
  - logs `In sync with origin/main at <commit>` if nothing changed,
  - fast-forwards if GitHub is ahead,
  - exits with `ERROR` and changes nothing if there are local changes or the branches have diverged.

Runs daily (randomized up to 15 min past midnight), 2 minutes after boot, and catches up on missed runs (`Persistent=true`).
Uses root's SSH key (`/root/.ssh/id_ed25519`) to reach GitHub.

## Install

```sh
install -m 755 brain-sync /usr/local/bin/brain-sync
cp brain-sync.service brain-sync.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now brain-sync.timer
systemctl start brain-sync        # sync now
journalctl -u brain-sync          # see results
```
