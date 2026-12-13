# Container image for the ConversationRelay voice agent.
#
# The server speaks WebSocket to Twilio and HTTPS to Gemini. It needs no audio
# libraries, so the image stays small. Secrets go in the environment at run
# time; never build them into the image.

FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    HOST=0.0.0.0

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

# Run as a normal user. The app writes bookings to /app unless the host sets
# BOOKINGS_DB_PATH to a mounted volume.
RUN useradd --create-home --uid 10001 agent \
    && chown -R agent:agent /app
USER agent

EXPOSE 8000

# Cloud Run and most hosts set PORT. The shell form reads it; exec keeps
# uvicorn as PID 1 so it receives the stop signal.
CMD ["sh", "-c", "exec uvicorn src.main:app --host \"${HOST:-0.0.0.0}\" --port \"${PORT:-8000}\""]
