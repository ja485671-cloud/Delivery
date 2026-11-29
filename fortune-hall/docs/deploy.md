# 部署與本機執行

整個命理館是**一個服務**：同一個網址同時提供網頁、圖片影片（`/assets/…`）和 API（`/api/…`）。

## 本機執行

```powershell
cd fortune-hall\server
python -m uvicorn app.main:app --port 8000
```

打開 http://localhost:8000 就是完整網站（入口 → 大廳 → 五位老師的房間 → 真實排盤 → AI 解盤 → 盤面＋語音）。
測試時可以直接跳段：`#lobby`、`#room-bazi`（某位老師的房間）、`#reading-tarot`（用示範資料直接看解盤）。

- 設定放 `server/.env`（不進 git）：`AI_PROVIDER=claude`、`CLAUDE_MODEL`、`CLAUDE_EFFORT`（目前 medium：第一句約 75 秒；high 約 150 秒）、`CLAUDE_SCRIPT_EFFORT`。
- 金鑰放 Windows「使用者環境變數」：`ANTHROPIC_API_KEY`（解盤）、`FAL_KEY`（語音）。
- 不想花錢測畫面：`AI_PROVIDER=mock`（假台詞、沒有語音）。

## 解盤流程（逐段串流）

`POST /api/reading/{teacher}/stream`（Server-Sent Events），程式在 `server/app/reading/stream.py`：

1. Claude 串流寫完整命盤分析（`analysis.md` 的寫法）→ 最後當成「完整報告」。
2. 每寫完一段（`##`／`###` 標題為界），另開一個呼叫把這一段整理成幾句台詞（`prompt.md` 的口吻）。
3. 每句台詞一出來就送去合成語音（MiniMax，經由 fal）。

前端拿到第一句和它的語音就開始講，後面邊講邊補。等待期間畫面下方會顯示「老夫正在看：命宮……」。

## 部署到雲端（建議 Render 或 Railway）

repo 根目錄已有 `Dockerfile`，平台連上 GitHub 後選這個 repo 就會自動建置。

1. 在平台建立 Web Service，來源選 GitHub 的 `delivery` repo、分支 `claude/adoring-johnson-rbng8l`，用 Dockerfile 建置。
2. 在平台的環境變數設定：
   - `ANTHROPIC_API_KEY`、`FAL_KEY`（必要）
   - `READING_DAILY_LIMIT`：每個 IP 每天幾次（Dockerfile 預設 3；設 0 = 不限制）
3. 部署完成後打開平台給的網址即可。

注意：

- **費用**：每次解盤約 US$0.5～0.7（Claude）＋語音約 30 句。務必保留 `READING_DAILY_LIMIT`。
- 次數計算放在記憶體，服務重啟就歸零，且只適用「單一執行個體」；之後有會員系統再改成依帳號計算。
- 影片已壓縮成網頁用版本（`content/**/videos/*.mp4`，五位老師加場景共約 40 MB）；原始檔在 `art/video_masters/`（不進 git）。
- 聲音檔在 `content/scenes/audio/` 與各老師的 `audio/`（見 SPEC 的「聲音」一節）。
- 網頁用的圖片是 `.jpg`（960×1440）；原始 `.png` 不會打包進映像檔。

## 目前的部署（2026-11-29）

- Railway 專案 `fortune-hall`（和 n8n 那個專案分開），服務 `fortune-hall`，用 repo 根目錄的 `Dockerfile` 建置。
- 更新網站：在 repo 根目錄（`delivery/`）執行 `railway up --service fortune-hall`（需要先 `railway login`）。
- 環境變數在 Railway 網頁的服務 → Variables 設定：`ANTHROPIC_API_KEY`、`FAL_KEY`（金鑰只放這裡）；`READING_DAILY_LIMIT=3` 已設定。
- Claude 額度用完時，網站會顯示「AI 服務的額度用完了」；到 Claude Console 的 Plans & Billing 儲值即可，不用重新部署。
