# Saathi-Rakshak — one image for both the bot and the dashboard.
#
# NOTE: the default AI backend (Claude Code headless, `claude -p`) uses the
# developer's personal login on the HOST machine and is NOT available inside a
# container. In Docker the bot runs on the free local model instead
# (LLM_BACKEND=ollama); see docker-compose.yml and the README.
FROM python:3.11-slim

# System libraries: OCR (tesseract + Hindi), audio (ffmpeg), OpenCV runtime.
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-hin \
        ffmpeg libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first so they cache across code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Reminders and the dashboard use India time by default.
ENV TZ=Asia/Kolkata PYTHONUNBUFFERED=1

# Overridden by docker-compose for the dashboard service.
CMD ["python", "-m", "src.bot.main"]
