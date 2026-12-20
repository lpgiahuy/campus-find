from fastapi import APIRouter

from app.modules.admin.controller import router as admin_router
from app.modules.auth.controller import router as auth_router
from app.modules.catalog.controller import categories_router, locations_router
from app.modules.claims.controller import router as claims_router
from app.modules.handovers.controller import router as handovers_router
from app.modules.matching.controller import notifications_router
from app.modules.matching.controller import router as matching_router
from app.modules.reports.controller import found_reports_router, lost_reports_router
from app.modules.users.controller import router as users_router
from app.shared.schemas import ApiErrorResponse

# Một mục "4XX" thay cho mẫu 422 mặc định của FastAPI, vốn khác với lỗi app thật sự trả về.
api_v1_router = APIRouter(
    responses={
        "4XX": {
            "model": ApiErrorResponse,
            "description": (
                "Lỗi: 400 sai quy tắc nghiệp vụ, 401 chưa đăng nhập, 403 không có quyền, "
                "404 không tồn tại, 409 xung đột / sai trạng thái, 422 dữ liệu không hợp lệ"
            ),
        }
    }
)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(categories_router)
api_v1_router.include_router(locations_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(lost_reports_router)
api_v1_router.include_router(found_reports_router)
api_v1_router.include_router(matching_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(claims_router)
api_v1_router.include_router(handovers_router)
api_v1_router.include_router(admin_router)
