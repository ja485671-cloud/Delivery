# 命理館：一個服務同時提供網頁、圖片影片與 API（部署到 Render / Railway / Cloud Run 等）
# 金鑰（ANTHROPIC_API_KEY、FAL_KEY）在部署平台的環境變數設定，不放進映像檔。
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY fortune-hall/server/requirements.txt fortune-hall/server/requirements.txt
RUN pip install --no-cache-dir -r fortune-hall/server/requirements.txt
COPY .claude/skills .claude/skills
COPY fortune-hall/content fortune-hall/content
COPY fortune-hall/web fortune-hall/web
COPY fortune-hall/server fortune-hall/server
WORKDIR /app/fortune-hall/server
# 預設：Claude 解盤、每個 IP 每天 3 次（平台上可改）
ENV AI_PROVIDER=claude CLAUDE_MODEL=claude-opus-5-5 CLAUDE_EFFORT=medium CLAUDE_SCRIPT_EFFORT=low \
    READING_DAILY_LIMIT=3
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
