# 服務管理手冊

本文件說明 NCSA-DR 每日總結機器人的安裝、升級、維護和故障排除程序。

## 部署選項

### 1. 原生 systemd 部署（推薦）

適用於直接在主機上運行的環境。

#### 安裝

```bash
# 1. 複製專案到目標機器
git clone <repository-url>
cd ntnu-csie-sa-daily-recap

# 2. 執行安裝腳本
sudo ./deploy/scripts/install-systemd.sh

# 3. 編輯環境變數
sudoedit /etc/ntnu-csie-sa-daily-recap.env

# 4. 重啟服務
sudo systemctl restart ncsa-dr
```

#### 升級

```bash
# 1. 停止服務
sudo systemctl stop ncsa-dr

# 2. 更新程式碼
git pull origin main

# 3. 重新執行安裝腳本
sudo ./deploy/scripts/install-systemd.sh

# 4. 啟動服務
sudo systemctl start ncsa-dr
```

#### 移除

```bash
sudo ./deploy/scripts/uninstall-systemd.sh
```

### 2. Docker + systemd 部署

適用於容器化環境。

#### 安裝

```bash
# 1. 複製專案到目標機器
git clone <repository-url>
cd ntnu-csie-sa-daily-recap

# 2. 執行 Docker 安裝腳本
sudo ./deploy/scripts/install-systemd-docker.sh

# 3. 編輯環境變數
sudoedit /etc/ntnu-csie-sa-daily-recap.env

# 4. 重啟服務
sudo systemctl restart ncsa-dr-docker
```

#### 升級

```bash
# 1. 停止服務
sudo systemctl stop ncsa-dr-docker

# 2. 更新程式碼
git pull origin main

# 3. 重新建構映像
docker compose build

# 4. 重新執行安裝腳本
sudo ./deploy/scripts/install-systemd-docker.sh

# 5. 啟動服務
sudo systemctl start ncsa-dr-docker
```

#### 移除

```bash
sudo ./deploy/scripts/uninstall-systemd-docker.sh
```

## 服務管理

### 基本操作

```bash
# 查看服務狀態
sudo systemctl status ncsa-dr
# 或
sudo systemctl status ncsa-dr-docker

# 啟動服務
sudo systemctl start ncsa-dr

# 停止服務
sudo systemctl stop ncsa-dr

# 重啟服務
sudo systemctl restart ncsa-dr

# 啟用開機自啟
sudo systemctl enable ncsa-dr

# 禁用開機自啟
sudo systemctl disable ncsa-dr
```

### 日誌查看

```bash
# 查看即時日誌
sudo journalctl -u ncsa-dr -f

# 查看最近的日誌
sudo journalctl -u ncsa-dr -n 100

# 查看特定時間的日誌
sudo journalctl -u ncsa-dr --since "2024-12-19 10:00:00"

# 查看應用程式日誌檔案
tail -f /opt/ntnu-csie-sa-daily-recap/logs/app.log
```

### 健康檢查

```bash
# 檢查健康狀態
curl http://localhost:8080/healthz

# 查看基本狀態
curl http://localhost:8080/status

# 查看根端點
curl http://localhost:8080/
```

## 配置管理

### 環境變數

主要配置檔案位於 `/etc/ntnu-csie-sa-daily-recap.env`：

```bash
# Discord 設定
DISCORD_BOT_TOKEN=your_bot_token
DISCORD_GUILD_ID=your_guild_id
DISCORD_SUMMARY_CHANNEL_ID=your_channel_id

# 頻道設定
CHANNEL_ALLOWLIST=general,tech,announcements
CHANNEL_DENYLIST=spam,off-topic

# 使用者設定
USER_DENYLIST=baduser1,baduser2

# Gemini AI 設定
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-1.5-pro
MAX_TOKENS_PER_SUMMARY=4000
TEMPERATURE=0.7

# 排程設定
TZ=Asia/Taipei
SUMMARY_TIME=23:59

# 儲存設定
STORE_RETENTION_DAYS=30

# 健康檢查
HEALTH_CHECK_PORT=8080
```

### 重新載入配置

```bash
# 編輯配置
sudoedit /etc/ntnu-csie-sa-daily-recap.env

# 重啟服務以套用新配置
sudo systemctl restart ncsa-dr
```

## 故障排除

### 常見問題

#### 1. 服務無法啟動

```bash
# 檢查服務狀態
sudo systemctl status ncsa-dr

# 查看詳細錯誤
sudo journalctl -u ncsa-dr -n 50

# 檢查配置
sudo -u ncsa-dr /opt/ntnu-csie-sa-daily-recap/.venv/bin/python -c "from src.utils.config import Config; Config.validate()"
```

#### 2. Discord 連線問題

```bash
# 檢查網路連線
ping discord.com

# 檢查防火牆設定
sudo ufw status

# 檢查代理設定
echo $HTTP_PROXY
echo $HTTPS_PROXY
```

#### 3. Gemini API 問題

```bash
# 檢查 API 金鑰
grep GEMINI_API_KEY /etc/ntnu-csie-sa-daily-recap.env

# 測試 API 連線
curl -H "Authorization: Bearer $GEMINI_API_KEY" https://generativelanguage.googleapis.com/v1beta/models
```

#### 4. 權限問題

```bash
# 檢查檔案權限
ls -la /opt/ntnu-csie-sa-daily-recap/

# 修正權限
sudo chown -R ncsa-dr:ncsa-dr /opt/ntnu-csie-sa-daily-recap/
sudo chmod -R 755 /opt/ntnu-csie-sa-daily-recap/
```

### 日誌分析

#### 錯誤日誌範例

```bash
# 查看錯誤日誌
sudo journalctl -u ncsa-dr --priority=err

# 查看警告日誌
sudo journalctl -u ncsa-dr --priority=warn

# 搜尋特定錯誤
sudo journalctl -u ncsa-dr | grep -i "error\|exception\|failed"
```

#### 效能監控

```bash
# 查看資源使用情況
sudo systemctl show ncsa-dr --property=MemoryCurrent,CPUUsageNSec

# 查看磁碟使用情況
du -sh /opt/ntnu-csie-sa-daily-recap/data/
du -sh /opt/ntnu-csie-sa-daily-recap/logs/
```

## 維護程序

### 定期維護

#### 每日檢查

```bash
# 檢查服務狀態
sudo systemctl is-active ncsa-dr

# 檢查健康狀態
curl -s http://localhost:8080/healthz | jq .

# 檢查日誌大小
du -sh /opt/ntnu-csie-sa-daily-recap/logs/
```

#### 每週維護

```bash
# 清理舊日誌
sudo journalctl --vacuum-time=7d

# 檢查磁碟空間
df -h

# 更新系統套件
sudo apt update && sudo apt upgrade -y
```

#### 每月維護

```bash
# 檢查資料保留
ls -la /opt/ntnu-csie-sa-daily-recap/data/daily/

# 備份重要資料
tar -czf backup-$(date +%Y%m%d).tar.gz /opt/ntnu-csie-sa-daily-recap/data/

# 檢查服務配置
sudo systemd-analyze verify ncsa-dr.service
```

### 備份與還原

#### 備份

```bash
# 建立備份目錄
mkdir -p /backup/ncsa-dr

# 備份資料
tar -czf /backup/ncsa-dr/data-$(date +%Y%m%d).tar.gz /opt/ntnu-csie-sa-daily-recap/data/

# 備份配置
cp /etc/ntnu-csie-sa-daily-recap.env /backup/ncsa-dr/config-$(date +%Y%m%d).env
```

#### 還原

```bash
# 停止服務
sudo systemctl stop ncsa-dr

# 還原資料
tar -xzf /backup/ncsa-dr/data-YYYYMMDD.tar.gz -C /

# 還原配置
sudo cp /backup/ncsa-dr/config-YYYYMMDD.env /etc/ntnu-csie-sa-daily-recap.env

# 啟動服務
sudo systemctl start ncsa-dr
```

## 監控與警報

### 基本監控

```bash
# 設定 cron 工作檢查服務狀態
echo "*/5 * * * * systemctl is-active ncsa-dr || systemctl restart ncsa-dr" | sudo crontab -
```

### 進階監控

建議使用 Prometheus + Grafana 進行進階監控：

1. 設定 Prometheus 抓取健康檢查端點
2. 建立 Grafana 儀表板
3. 設定警報規則

### 警報設定

```bash
# 檢查服務狀態並發送警報
#!/bin/bash
if ! systemctl is-active ncsa-dr > /dev/null; then
    echo "NCSA-DR service is down!" | mail -s "Service Alert" admin@example.com
    systemctl restart ncsa-dr
fi
```

## 安全考量

### 檔案系統安全

- 服務以非 root 使用者執行
- 使用 systemd 安全設定限制檔案系統存取
- 定期檢查檔案權限

### 網路安全

- 健康檢查端點僅監聽本地介面
- 使用防火牆限制存取
- 定期更新依賴套件

### 資料安全

- 敏感資料加密儲存
- 定期備份重要資料
- 實施資料保留政策

## 聯絡資訊

如有問題，請聯絡：

- 專案維護者：NCSA-DR Team
- 文件版本：1.0
- 最後更新：2024-12-19
