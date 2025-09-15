#!/usr/bin/env bash
set -euo pipefail

APP_DIR=/opt/ntnu-csie-sa-daily-recap
SVC_USER=ncsa-dr
SVC_NAME=ncsa-dr
ENV_FILE=/etc/ntnu-csie-sa-daily-recap.env

# 1) 建立系統使用者與目錄
id -u "$SVC_USER" &>/dev/null || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$SVC_USER"
mkdir -p "$APP_DIR" "$APP_DIR/data" "$APP_DIR/logs"
rsync -a --delete ./ "$APP_DIR"/

# 2) 建立與安裝 venv 依賴
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip wheel
if [ -f "$APP_DIR/pyproject.toml" ]; then
  "$APP_DIR/.venv/bin/pip" install -e "$APP_DIR"[all] || "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"
elif [ -f "$APP_DIR/requirements.txt" ]; then
  "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"
fi

# 3) 安裝環境檔
[ -f "$ENV_FILE" ] || install -m 640 -o root -g "$SVC_USER" "$APP_DIR/deploy/systemd/ncsa-dr.env.example" "$ENV_FILE"

# 4) 權限
chown -R "$SVC_USER":"$SVC_USER" "$APP_DIR"

# 5) 安裝 systemd 服務
install -m 644 "$APP_DIR/deploy/systemd/ncsa-dr.service" /etc/systemd/system/ncsa-dr.service
systemctl daemon-reload
systemctl enable --now ncsa-dr.service
systemctl status ncsa-dr.service --no-pager
echo ">> Edit secrets: sudoedit $ENV_FILE && sudo systemctl restart ncsa-dr"
