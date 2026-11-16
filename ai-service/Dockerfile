FROM python:3.12-slim
WORKDIR /app
COPY ai-service/pyproject.toml ./pyproject.toml
COPY ai-service/src ./src
RUN pip install --no-cache-dir .

EXPOSE 8000
CMD ["uvicorn", "ai_service.main:app", "--host", "0.0.0.0", "--port", "8000"]
