FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY ai-service/pyproject.toml ./pyproject.toml
COPY ai-service/src ./src
RUN pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 sandbox \
    && useradd --no-create-home --uid 10002 executor
COPY sandbox/entrypoint.py ./entrypoint.py
COPY sandbox/chromium.sh /usr/local/bin/sandbox-chromium
RUN chmod 755 /usr/local/bin/sandbox-chromium
ENV BROWSER_PATH=/usr/local/bin/sandbox-chromium
USER 10001:10001
ENTRYPOINT ["python", "/app/entrypoint.py"]
