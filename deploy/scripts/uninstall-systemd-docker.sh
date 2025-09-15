#!/usr/bin/env bash
set -euo pipefail

APP_DIR=/opt/ntnu-csie-sa-daily-recap
SVC_NAME=ncsa-dr-docker

# 1) 停止並移除 systemd 服務
systemctl disable --now ncsa-dr-docker.service || true
rm -f /etc/systemd/system/ncsa-dr-docker.service
systemctl daemon-reload

# 2) 停止並移除 Docker 容器
cd "$APP_DIR" || exit 1
docker compose down || true

# 3) 清理 Docker 映像（可選）
read -p "Do you want to remove Docker images? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    docker rmi ncsa-dr-bot || true
    docker system prune -f
fi

echo "Docker service removed. App files remain in $APP_DIR"
