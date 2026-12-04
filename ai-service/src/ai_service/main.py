from contextlib import asynccontextmanager
import logging
import re
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from ai_service.api import artifacts, datasets, health, messages, runs, sessions
from ai_service.config import Settings, load_settings
from ai_service.persistence.database import create_database_engine, create_session_factory, initialize_database
from ai_service.persistence.storage import Storage
from ai_service.schemas.common import APIErrorResponse, ToolError
from ai_service.schemas.openapi import include_contract_schemas
from ai_service.service.errors import ServiceError
from ai_service.service.ingestion import IngestionService
from ai_service.service.runs import RunService


def error_response(request: Request, error: ServiceError) -> JSONResponse:
    body = APIErrorResponse(
        request_id=request.state.request_id,
        error=ToolError(code=error.code, message=error.message, retryable=error.retryable),
    )
    return JSONResponse(status_code=error.status, content=body.model_dump(mode="json"))


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Initialize the database and services using
        configured = settings or load_settings()
        engine = create_database_engine(configured)
        try:
            await initialize_database(engine) # db
            app.state.sessions = create_session_factory(engine) # session factory
            app.state.runs = RunService(app.state.sessions) # run service
            app.state.storage = Storage(configured) # storage service
            app.state.ingestion = IngestionService(app.state.sessions, app.state.storage)
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title="Data Analysis AI Service", version="0.0.0", lifespan=lifespan)

    @app.middleware("http")
    async def request_identity(request: Request, call_next):
        supplied = request.headers.get("x-request-id", "")
        request.state.request_id = supplied if re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", supplied) else str(uuid4())
        try:
            response = await call_next(request)
        except Exception as error:
            logging.getLogger(__name__).error(
                "Request failed: %s (%s)", request.state.request_id, type(error).__name__,
            )
            response = error_response(request, ServiceError(500, "INTERNAL_ERROR", "Không thể xử lý yêu cầu."))
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(ServiceError)
    async def service_error(request: Request, error: ServiceError):
        return error_response(request, error)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        return error_response(request, ServiceError(422, "INVALID_REQUEST", "Tham số yêu cầu không hợp lệ."))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        message = "Không tìm thấy tài nguyên." if error.status_code == 404 else "Yêu cầu không hợp lệ."
        return error_response(request, ServiceError(error.status_code, "HTTP_ERROR", message))

    @app.exception_handler(OperationalError)
    async def database_error(request: Request, error: OperationalError):
        return error_response(request, ServiceError(503, "DATABASE_UNAVAILABLE", "Database tạm thời không sẵn sàng.", True))

    # đăng ký router cho các endpoint
    for router in (health.router, sessions.router, datasets.router, runs.router, messages.router, artifacts.router):
        app.include_router(router, prefix="/internal/v1")
    include_contract_schemas(app)
    return app


app = create_app()
