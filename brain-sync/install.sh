#!/bin/sh
set -eu
install -m 755 brain-sync /usr/local/bin/brain-sync
install -m 644 brain-sync.service brain-sync.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now brain-sync.timer
echo "brain-sync installed, daily timer enabled"
