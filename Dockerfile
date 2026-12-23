# WordMomo AI 智能陪伴 - Docker 镜像
# 构建：docker build -t wordmomo-ai .
# 运行：docker run -d -p 8501:8501 \
#   -e AI_API_KEY=sk-xxx -e AI_BASE_URL=https://api.deepseek.com -e AI_MODEL=deepseek-chat \
#   -v wordmomo_storage:/app/storage -v wordmomo_music:/app/static/music \
#   --name wordmomo wordmomo-ai

FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STORAGE_DIR=/app/storage \
    MUSIC_DIR=/app/static/music

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /app/storage /app/static/music

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health')" || exit 1

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
