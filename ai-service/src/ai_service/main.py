from fastapi import FastAPI
from ai_service.api.health import router
app = FastAPI(title="Data Analysis AI Service", version="0.0.0")
app.include_router(router, prefix="/internal/v1")
# TODO: đăng ký routes nghiệp vụ sau khi có xử lý thật.
