FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
# yt-dlp needs a JavaScript runtime to handle YouTube; deno is the recommended one.
COPY --from=denoland/deno:bin /deno /usr/local/bin/deno
WORKDIR /app
COPY pyproject.toml README.md ./
COPY y2conv ./y2conv
RUN pip install --no-cache-dir .
EXPOSE 8000
CMD ["y2conv", "serve", "--host", "0.0.0.0", "--port", "8000"]
