# 交接說明（給接手的 AI 助手，2026-11-29）

請先完整讀完這份文件，再讀 `docs/SPEC.md`、`docs/deploy.md`。**和使用者溝通一律用台灣繁體中文。**

## 專案是什麼

命理館：互動式算命網站。入口推門 → 大廳選五位老師（紫微、八字、奇門、塔羅、姻緣）→ 老師房間（影片、開場白、對話問資料）→ 真實排盤 → Claude 逐段解盤（語音＋字幕＋盤面點亮）→ 完整報告。

- 後端：`fortune-hall/server`（FastAPI），同時提供網頁 `web/`、素材 `/assets`（= `content/`）、API `/api`。
- 前端：`web/index.html`、`web/app.js`（流程、聲音）、`web/chart3d.js`（紫微 3D 盤）、`web/boards.js`（八字、奇門、塔羅、姻緣盤面）。
- 解盤：`server/app/reading/stream.py`（先批命 `content/teachers/<id>/analysis.md`，再逐段講盤 `prompt.md`，邊寫邊合成語音）。
- 美術與聲音腳本：`art/make_videos.py`、`art/make_sounds.py`、`art/make_tarot.py`、`art/voice_samples.py`。
- 測試：`cd fortune-hall/server && python -m pytest -q`（46 個，全過）。

## 已上線

- Railway 專案 `fortune-hall`（和使用者的 n8n 專案分開），服務 `fortune-hall`。
  網址：https://fortune-hall-production.up.railway.app
- 更新：在 repo 根目錄（`delivery/`）執行 `railway up --service fortune-hall --ci`（Railway CLI 已裝在 `%APPDATA%\npm\railway.cmd`，已登入）。
- 示範頁（Claude 的 Artifact，示範資料）：https://claude.ai/artifact/ATFG14TCLTotcEcANAERMT —— 這是 Claude 專用的，Codex 不需要管。

## 還沒做完的事（依順序）

前提：**使用者要先儲值兩邊額度**——Claude Console（解盤）與 fal.ai（語音、影片）。兩邊都在 2026-11-29 用完了。

1. **在 Railway 設定金鑰**：服務 → Variables 加 `ANTHROPIC_API_KEY`、`FAL_KEY`。這一步請使用者自己在網頁上填，不要代填金鑰。
2. **塔羅老師換了聲音，開場白影片要重做**
   - `content/teachers/tarot/persona.yaml` 的 `tts.voice_id` 已改成「低沉絲絨」（MiniMax 聲音設計做的自訂聲音，使用者選定）。
   - 重做：`python fortune-hall/art/make_videos.py tarot.T2 --force`（約 US$0.25，產生 `art/video_candidates/tarot/T2_v2.mp4`）。
   - 壓縮後覆蓋 `content/teachers/tarot/videos/greeting.mp4`（保留聲音）：
     `ffmpeg -i art/video_candidates/tarot/T2_v2.mp4 -c:v libx264 -preset slow -crf 23 -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 128k content/teachers/tarot/videos/greeting.mp4`
   - 先抽幾格畫面檢查嘴型與人物沒有變形，再請使用者看。
3. **塔羅示範解盤的語音**（`web/demo/tarot.json` 的 `audio`）還是舊聲音。只有發佈示範頁時才用得到，可以晚點做或不做。
4. **重新部署**：`railway up --service fortune-hall --ci`，部署後檢查 `/api/health` 與首頁。
5. 做完後用網站實際跑一次塔羅（約 US$0.5 的 Claude 費用，先問使用者）。

## 使用者的偏好與規則（很重要）

- 回覆用台灣繁體中文；問問題也用中文。
- 花錢的動作（AI 影片、圖片、語音、解盤）先說預估費用；推送 GitHub、刪除東西前先問。
- 金鑰只放 Windows「使用者環境變數」或 Railway Variables，絕不寫進檔案或貼到對話。
- 影片：不要出現人的手；門一律往內開；走進房間要走對自己的那扇門（八字、塔羅、姻緣用 `content/scenes/door_<id>.png` 當起始畫面）。
- 解盤寫法：先下總論、術語第一次出現就解釋、判斷具體、不要「禮物／舞台／主角」這類包裝詞、不要提客人沒說過的事、「命理是參考」只在最後說一次。
- 盤面風格：桌上的命盤紙、直書。

## 已知的待改進（不急）

- 奇門、八字、姻緣第一句要 110–160 秒（知識庫較大）；可精簡 `persona.yaml` 的 `reading.knowledge`。
- 塔羅牌面是 AI 圖，偶爾數量和傳統牌意不完全一致；被內容審查擋過的兩張（惡魔、寶劍十）已改成象徵性畫面。
- 次數上限放在記憶體，Railway 只能跑單一執行個體。
