FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY . /app
CMD ["python", "main.py", "--prompt", "create a 20 second animation of the person in the uploaded image to train for martial arts", "--image", "/app/assets/reference.png", "--duration", "20"]
