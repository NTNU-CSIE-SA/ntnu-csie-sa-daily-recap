# 任務提示（含 systemd 服務封裝）

你是本倉庫 **`ntnu-csie-sa-daily-recap`** 的實作工程師。請完成一個 Discord 機器人（預設暱稱：**NCSA-DR**），每日於 **Asia/Taipei 23:59** 對 allowlist 之頻道的當日訊息進行彙整，並發佈「當日總結」，使用 **Gemini** 產生摘要。
**每完成一個步驟，務必更新 `docs/checklist.md`**（打勾 + UTC+8 時間戳），並以 Conventional Commits 提交。最終需支援 **原生 systemd** 與 **Docker+systemd** 兩種部署模式。

---

## 🔧 輸入（Inputs）

**Secrets / .env**

* `DISCORD_BOT_TOKEN`、`DISCORD_GUILD_ID`、`DISCORD_SUMMARY_CHANNEL_ID`
* `CHANNEL_ALLOWLIST`（逗號分隔，沒有指定則為全部頻道）
* `GEMINI_API_KEY`、`GEMINI_MODEL`（預設 `gemini-1.5-pro` 或 `gemini-1.5-flash`）
* `TZ=Asia/Taipei`；`SUMMARY_TIME=23:59`（可覆寫）
* 可選：`MAX_TOKENS_PER_SUMMARY`、`TEMPERATURE`、`STORE_RETENTION_DAYS`（預設 30）

## 📤 輸出（Outputs）

* Discord 訊息：每日總結（各頻道焦點 + 全域彙總 + 決議/待辦 + 重要連結 + 提及對應人和對應頻道）
* 檔案：

  * `data/daily/YYYY-MM-DD/messages.jsonl`
  * `data/daily/YYYY-MM-DD/summary.md`
  * `logs/app.log`（輪轉）
* 文件：

  * `README.md`、`docs/ARCHITECTURE.md`、`docs/checklist.md`
  * **`docs/SERVICE.md`**（systemd 安裝/升級/移除操作手冊）

## ✅ 驗收準則（DoD）

1. 完整抓取 allowlist 頻道（含 threads/附件/引用），每日定時與指令觸發 recap。
2. 摘要內容結構化、可採取行動，包含 @mention 與去重連結。
3. 錯誤處理、限流、日誌、健康檢查完善。
4. **提供可直接運作的 systemd 服務檔與安裝腳本**（原生 + Docker 版）。
5. `docs/checklist.md` 全部步驟打勾並留存時間戳；CI 綠燈。

---

## 🧭 實作方式（Implementation）

* 語言：Python 3.11+（若倉庫是 Node/TS，結構等價轉換）
* Discord：`discord.py v2+`（啟用 `message_content`），Application Commands `/recap` 斜線指令
* 排程：`APScheduler`（以系統時區觸發管線 `collect → summarize → post`）
* LLM：`google-generativeai`（map-reduce：分片摘要→合併摘要，含重試/降級）
* 儲存：`data/`（可抽象成 `store.py` 以利日後換 S3/GCS）
* 測試：pytest + 假資料（threads/附件/跨語言）
* 格式：ruff/black；提交：Conventional Commits
* 部署：**systemd（原生 venv）** 與 **Docker+systemd** 兩種；皆需支援自動重啟

---

## 🪜 交付步驟（Steps）

> **每步完成後：更新 `docs/checklist.md`、`git commit -m "chore(checklist): mark step <N> done — <摘要>"`**

0. 專案骨架：

* 目錄

  ```
  src/{bot,ingest,llm,store,schedule,utils}/
  data/daily/.gitkeep
  deploy/systemd/
  deploy/scripts/
  docs/{ARCHITECTURE.md,checklist.md,SERVICE.md}
  .env.example
  ```
* `pyproject.toml` 或 `requirements.txt`、`ruff.toml`、`README.md` 初版

1. Bot 啟動與 CI：

* `src/bot/main.py`（intents/logging/!ping）
* GitHub Actions：lint + test

2. 訊息收集（ingest）：

* `src/ingest/fetch.py`：allowlist + threads + 正規化 → `messages.jsonl`

3. 前處理與分段：

* 去重、附件/引用精簡、@mention 正規化、分片控制 token

4. Gemini 摘要（map-reduce）：

* `src/llm/prompt.md` 模板
* `src/llm/gemini.py`：`summarize_chunks` / `summarize_global`

5. Markdown 組版：

* `src/utils/format.py`：輸出 `summary.md`（各頻道/全域/待辦/連結）

6. 排程與指令：

* `src/schedule/daily.py`（APScheduler）
* `/recap` 斜線指令（action: 生成總結/查看設定，date: today/YYYY-MM-DD）

7. 發佈與分段：

* `src/bot/post.py`（長訊息自動分段 + 速率限制 + 重試）

8. 錯誤處理與觀測：

* 統一例外、退避重試、`logs/app.log` 輪轉
* `GET /healthz`（uvicorn 簡易 HTTP）

9. 隱私與合規：

* `CHANNEL_DENYLIST`、`USER_DENYLIST`、保留期清理、刪文標註

10. 測試與假資料：

* fixtures（小/中/大）、單元測試、LLM mock

**11) 封裝為 systemd 服務（原生 venv）**：

* 產出檔案：

  * `deploy/systemd/ncsa-dr.service`
  * `deploy/systemd/ncsa-dr.env.example`
  * `deploy/scripts/install-systemd.sh`
  * `deploy/scripts/uninstall-systemd.sh`
* **`deploy/systemd/ncsa-dr.service` 內容：**

  ```ini
  [Unit]
  Description=NCSA-DR Daily Recap Bot (native)
  After=network-online.target
  Wants=network-online.target

  [Service]
  Type=simple
  User=ncsa-dr
  Group=ncsa-dr
  WorkingDirectory=/opt/ntnu-csie-sa-daily-recap
  Environment=PYTHONUNBUFFERED=1
  Environment=TZ=Asia/Taipei
  EnvironmentFile=-/etc/ntnu-csie-sa-daily-recap.env
  ExecStart=/opt/ntnu-csie-sa-daily-recap/.venv/bin/python -m src.bot.main
  Restart=on-failure
  RestartSec=5s
  # Hardening（保留網路、限制檔案系統寫入範圍）
  NoNewPrivileges=true
  ProtectSystem=strict
  ProtectHome=true
  PrivateTmp=true
  PrivateDevices=true
  ProtectControlGroups=true
  ProtectKernelTunables=true
  ProtectKernelModules=true
  LockPersonality=true
  MemoryDenyWriteExecute=true
  RestrictRealtime=true
  RestrictNamespaces=true
  SystemCallFilter=@system-service
  RestrictAddressFamilies=AF_INET AF_INET6
  ReadWritePaths=/opt/ntnu-csie-sa-daily-recap/data /opt/ntnu-csie-sa-daily-recap/logs

  [Install]
  WantedBy=multi-user.target
  ```
* **`deploy/systemd/ncsa-dr.env.example`：**

  ```dotenv
  DISCORD_BOT_TOKEN=
  DISCORD_GUILD_ID=
  DISCORD_SUMMARY_CHANNEL_ID=
  CHANNEL_ALLOWLIST=
  GEMINI_API_KEY=
  GEMINI_MODEL=gemini-1.5-pro
  SUMMARY_TIME=23:59
  TZ=Asia/Taipei
  STORE_RETENTION_DAYS=30
  ```
* **`deploy/scripts/install-systemd.sh`：**

  ```bash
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
  ```
* **`deploy/scripts/uninstall-systemd.sh`：**

  ```bash
  #!/usr/bin/env bash
  set -euo pipefail
  systemctl disable --now ncsa-dr.service || true
  rm -f /etc/systemd/system/ncsa-dr.service
  systemctl daemon-reload
  echo "Service removed. App files remain in /opt/ntnu-csie-sa-daily-recap"
  ```

**12) Docker 與 Docker+systemd（可選）**：

* `Dockerfile`（非 root 執行、設定 TZ、掛載 `data/`、`logs/`）
* `docker-compose.yml`（重啟策略 `unless-stopped`，環境來自 `.env`）
* **`deploy/systemd/ncsa-dr-docker.service`：**

  ```ini
  [Unit]
  Description=NCSA-DR Daily Recap Bot (docker compose)
  After=network-online.target docker.service
  Wants=network-online.target docker.service

  [Service]
  Type=simple
  WorkingDirectory=/opt/ntnu-csie-sa-daily-recap
  ExecStart=/usr/bin/docker compose up
  ExecStop=/usr/bin/docker compose down
  Restart=always
  RestartSec=5s

  [Install]
  WantedBy=multi-user.target
  ```
* 文件 `docs/SERVICE.md`：同時覆蓋 **原生 venv** 與 **Docker+systemd** 的安裝/升級/回滾/查看日誌（`journalctl -u ncsa-dr -f`）與健檢流程（`curl localhost:8080/healthz` 若有開）。

13. 文件完善與交接：

* 完善 `README.md`、`docs/ARCHITECTURE.md`、`docs/SERVICE.md`
* `docs/checklist.md` 全部勾選完成（含完成時間）

---

## 🧩 Gemini 摘要提示詞模板（`src/llm/prompt.md`）

（同前一版；保持各頻道 Top3–5、全域彙總、待辦、連結，中文優先，技術名詞可原文）

---

## 📝 提交與自動更新要求

* 完成每步 → 更新 `docs/checklist.md`（打勾 + 時間戳，UTC+8）→ Conventional Commit
* CI（lint/test/build）必須綠燈；部署型變更開 PR 描述影響面

---

### 備註與建議

* 原生與 Docker 兩路徑僅需擇一啟用；皆保留以利不同機器環境。
* `ncsa-dr.service` 已用 **檔案系統加固**；如日後需寫入其他路徑，請同步調整 `ReadWritePaths=`。
* 若要「外部排程」替代 APScheduler，可另提供 `ncsa-dr@.timer` + CLI，但此任務先以內建排程為主。

— 完 —
