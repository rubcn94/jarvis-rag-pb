FROM python:3.11-slim

WORKDIR /app

# System deps: curl for healthcheck, build tools for some Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (layer cache)
COPY requirements.txt requirements_jarvis.txt ./
RUN pip install --no-cache-dir -r requirements_jarvis.txt

# Copy source
COPY api/ ./api/
COPY jarvis/ ./jarvis/
COPY config/ ./config/

# Non-root user for security
RUN useradd -m -u 1000 jarvis && chown -R jarvis:jarvis /app
USER jarvis

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
