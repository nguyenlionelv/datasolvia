from fastapi import FastAPI
from ai_service.api.health import router
from ai_service.schemas.openapi import include_contract_schemas
app = FastAPI(title="Data Analysis AI Service", version="0.0.0")
app.include_router(router, prefix="/internal/v1")
include_contract_schemas(app)
# TODO: đăng ký routes nghiệp vụ sau khi có xử lý thật.
