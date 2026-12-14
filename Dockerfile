# 自分の PC やサーバーで、上限なしの Web のページとして動かす（開いた人が持ち主として扱われる: 公開しないこと）。
FROM python:3.15-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .
EXPOSE 8000
CMD ["y2conv", "serve", "--host", "0.0.0.0", "--port", "8000"]
