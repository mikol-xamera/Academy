#!/bin/sh
set -eu
# Look only in /etc/passwd: while the old DynamicUser unit ran, "healthcheck" also resolved
# as a temporary dynamic user, which would hide that the real one is missing.
getent -s files passwd healthcheck >/dev/null || useradd --system --no-create-home --home-dir /nonexistent \
    --shell /usr/sbin/nologin healthcheck
install -d -m 755 /opt/healthcheck
install -m 755 health.py /opt/healthcheck/health.py

# Secret for GET /install, made once and kept across updates.
install -d -m 700 /etc/healthcheck
if [ ! -s /etc/healthcheck/install-token ]; then
    (umask 077; python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > /etc/healthcheck/install-token)
    echo "Generated a new install token in /etc/healthcheck/install-token"
fi

install -m 644 healthcheck.service /etc/systemd/system/healthcheck.service
systemctl daemon-reload
systemctl enable healthcheck.service
# Restart a few seconds later, so a GET /install that triggered this still gets its answer.
systemd-run --quiet --collect --on-active=3 /bin/systemctl restart healthcheck.service
echo "healthcheck installed, restart in 3s"
