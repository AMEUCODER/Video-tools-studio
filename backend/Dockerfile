FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg fontconfig libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY DesktopApp ./DesktopApp
COPY backend ./backend
COPY SKILL.example.md ./SKILL.example.md

RUN mkdir -p /usr/share/fonts/truetype/tajawal \
    && cp DesktopApp/assets/fonts/Tajawal-ExtraBold.ttf /usr/share/fonts/truetype/tajawal/ \
    && fc-cache -f -v

RUN pip install --no-cache-dir -r backend/requirements.txt

WORKDIR /app/backend
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
