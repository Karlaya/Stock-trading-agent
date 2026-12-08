FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Create non-root user for container security
RUN adduser --disabled-password --gecos "" agentuser

COPY pyproject.toml requirements.txt README.md ./
COPY geo_equity_advisor ./geo_equity_advisor
COPY evals ./evals

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -e ".[gcp]" \
    && mkdir -p /app/data \
    && chown -R agentuser:agentuser /app

USER agentuser

EXPOSE 8080

# Launch Google ADK production API server
CMD ["sh", "-c", "adk api_server --host 0.0.0.0 --port ${PORT} --session_service_uri \"${SESSION_DB_URL:-sqlite+aiosqlite:///./data/geo_equity_sessions.db}\" ."]
