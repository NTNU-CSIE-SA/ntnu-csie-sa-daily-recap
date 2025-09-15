#!/usr/bin/env bash
set -euo pipefail
systemctl disable --now ncsa-dr.service || true
rm -f /etc/systemd/system/ncsa-dr.service
systemctl daemon-reload
echo "Service removed. App files remain in /opt/ntnu-csie-sa-daily-recap"
