FROM python:3.11-slim

WORKDIR /app

# System dependencies for Playwright chromium + psycopg2
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    curl \
    libpq-dev \
    gcc \
    # Playwright/Chromium dependencies
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libxkbcommon0 \
    libx11-6 \
    libxcomposite1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libasound2 \
    libatspi2.0-0 \
    fonts-liberation \
    fonts-unifont \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install the Chromium browser binary only. --with-deps is intentionally not
# used: it shells out to apt-get with a package list Playwright hardcodes per
# release, which drifts out of sync with the base image's package names over
# time (e.g. Debian renamed ttf-unifont -> fonts-unifont) and breaks the
# build. The OS-level shared libraries Chromium actually needs at runtime are
# already installed explicitly above.
RUN playwright install chromium

# Create non-root user
RUN useradd -m -u 1000 appuser && \
    mkdir -p /outputs && \
    chown -R appuser:appuser /app /outputs

# Copy application code
COPY --chown=appuser:appuser . .

USER appuser

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV LOG_LEVEL=INFO
ENV PLAYWRIGHT_BROWSERS_PATH=/home/appuser/.cache/ms-playwright

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]