#!/bin/sh
set -eu
install -m 755 brain-install /usr/local/bin/brain-install
install -m 644 brain-install.socket brain-install@.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now brain-install.socket
echo "brain-install installed, listening on /run/brain-install.sock"
