FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BOT_WORK_DIR=/app/.bot-work

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py .
COPY music_bot ./music_bot

RUN useradd --create-home botuser && chown -R botuser:botuser /app
USER botuser

CMD ["python", "bot.py"]

