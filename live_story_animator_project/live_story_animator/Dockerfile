FROM python:3.11-slim

# System deps: ffmpeg + fontconfig for drawtext
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg fontconfig && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

# Expose web UI port
EXPOSE 7860

# Default: start the web UI
CMD ["python", "app.py"]
