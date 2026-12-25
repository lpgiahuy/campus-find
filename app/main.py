from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.api.v1.health import router as health_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Quản lý vòng đời ứng dụng FastAPI: cấu hình logging khi khởi động và ghi log khi tắt.

    Input:
        app (FastAPI): Ứng dụng FastAPI đang được khởi chạy.
    Output:
        AsyncIterator[None]: Context manager bất đồng bộ; phần trước yield chạy khi startup,
        phần sau yield chạy khi shutdown.
    """
    setup_logging()  # cấu hình logging một lần khi server khởi động, mức debug = True in log rõ hơn
    logger.info(f"Khởi động ứng dụng {settings.APP_NAME} [Môi trường: {settings.APP_ENV}]")
    yield            # server chạy và nhận request trong lúc dừng ở đây
    logger.info(f"Tắt ứng dụng {settings.APP_NAME}...")


app = FastAPI(
    title=settings.APP_NAME,  # tên hiện trên trang tài liệu API
    description="CampusFind — University Lost-and-Found Management REST API",
    version="1.0.0",
    docs_url="/docs", # Swagger UI
    redoc_url="/redoc", # tài liệu dạng ReDoc
    openapi_url="/openapi.json", # bản mô tả API (JSON) tự sinh từ code; /docs và /redoc đọc nó
    lifespan=lifespan, # code chạy lúc khởi động và lúc tắt
)

# CORS: cho phép web ở địa chỉ khác (frontend) gọi API này từ trình duyệt
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,  # những địa chỉ được phép
    allow_credentials=True,  # cho gửi kèm cookie, thông tin đăng nhập
    allow_methods=["*"], # mọi method: GET, POST, PATCH, DELETE...
    allow_headers=["*"], # mọi header, ví dụ Authorization
)

# Đổi exception của ứng dụng thành response lỗi có định dạng thống nhất, khai báo với app: lỗi loại nào thì hàm nào xử lý (chạy 1 lần lúc khởi động)
register_exception_handlers(app)


app.include_router(health_router)  # API kiểm tra server còn sống
# Các API nghiệp vụ, đều nằm dưới tiền tố phiên bản (API_V1_PREFIX)
app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
