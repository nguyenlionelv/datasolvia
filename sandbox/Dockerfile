FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY ai-service/pyproject.toml ./pyproject.toml
COPY ai-service/src ./src
RUN pip install --no-cache-dir . && useradd --create-home --uid 10001 sandbox
COPY sandbox/entrypoint.py ./entrypoint.py
USER 10001:10001
ENTRYPOINT ["python", "/app/entrypoint.py"]
# SYS-05: worker phải áp network off, read-only mounts, quota và giới hạn tài nguyên.
