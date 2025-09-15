#!/usr/bin/env bash
set -euo pipefail

APP_DIR=/opt/ntnu-csie-sa-daily-recap
SVC_NAME=ncsa-dr-docker
ENV_FILE=/etc/ntnu-csie-sa-daily-recap.env

# 1) 檢查 Docker 是否安裝
if ! command -v docker &> /dev/null; then
    echo "Error: Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "Error: Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# 2) 建立目錄並複製檔案
mkdir -p "$APP_DIR"
rsync -a --delete ./ "$APP_DIR"/

# 3) 安裝環境檔
[ -f "$ENV_FILE" ] || install -m 644 "$APP_DIR/.env.example" "$ENV_FILE"

# 4) 建立 .env 檔案（從系統環境檔）
cp "$ENV_FILE" "$APP_DIR/.env"

# 5) 建立必要目錄
mkdir -p "$APP_DIR/data" "$APP_DIR/logs"

# 6) 安裝 systemd 服務
install -m 644 "$APP_DIR/deploy/systemd/ncsa-dr-docker.service" /etc/systemd/system/ncsa-dr-docker.service
systemctl daemon-reload
systemctl enable --now ncsa-dr-docker.service
systemctl status ncsa-dr-docker.service --no-pager
echo ">> Edit secrets: sudoedit $ENV_FILE && sudo systemctl restart ncsa-dr-docker"
