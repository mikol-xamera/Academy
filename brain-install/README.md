# brain-install

Installs and updates the server from this repo. Triggered by `GET /install` on the healthcheck service (see `healthcheck/README.md`), or by hand: `brain-install` as root.

Each run:

1. Syncs `/root/brain` with GitHub (`brain-sync`). If that fails, nothing is installed.
2. Finds the components: every top-level folder with an `install.sh`, in alphabetical order.
3. Runs a component's `install.sh` (as root, from inside its folder) only if it was never installed, or its folder changed in git since its last successful install. Unchanged components are skipped.
4. Prints the result as JSON: `installed`, `updated`, `unchanged`, `failed`, plus each script's output. `status` is `ok`, or `error` with an `error` message.

A failed component is retried on the next run; the others still run. Only one run at a time.

## Adding a component

Make a folder with an `install.sh` that installs it, commit and push, then call `/install`. The script:

- runs with `sh`, as root, with the component's folder as working directory;
- must exit non-zero on failure (start it with `set -eu`);
- should be safe to run again over an existing install;
- has 15 minutes (`BRAIN_INSTALL_TIMEOUT`).

A service that answers `/install` itself (healthcheck) must restart with a delay, as `healthcheck/install.sh` does, or the caller loses its answer.

## Files

- `brain-install`: the installer, to `/usr/local/bin`.
- `brain-install.socket`, `brain-install@.service`: systemd runs the installer as root when someone connects to `/run/brain-install.sock`. This is how the unprivileged healthcheck service starts it.
- State: `/var/lib/brain-install/<component>` holds the git tree id last installed. Delete a file to force that component to reinstall.

Logs: `journalctl -t brain-install`.

## First install

```sh
cd /root/brain/brain-install && sh install.sh
brain-install
```
