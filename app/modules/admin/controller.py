"""Admin Controller: thống kê và tra cứu (chỉ ADMIN)."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.dependencies import get_pagination, get_service, require_admin
from app.modules.admin.schemas import AdminMatchRead, StatsRead
from app.modules.admin.service import AdminService, MatchSort
from app.modules.handovers.schemas import HandoverRead
from app.shared.enums import HandoverMethod, MatchLevel, SortOrder
from app.shared.schemas import (
    ApiResponse,
    PaginatedResponse,
    PaginationParams,
)

router = APIRouter(
    prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)]
)

Service = Annotated[AdminService, Depends(get_service(AdminService))]
Pagination = Annotated[PaginationParams, Depends(get_pagination)]


@router.get("/stats", summary="Thống kê tin mất / tin nhặt / match HIGH / claim / bàn giao")
async def get_stats(service: Service) -> ApiResponse[StatsRead]:
    """API GET /admin/stats: thống kê số lượng tin mất, tin nhặt, claim theo trạng thái,
    số match HIGH và số biên bản bàn giao (chỉ ADMIN).

    \f
    Input:
        service (AdminService): Service thống kê được inject.
    Output:
        ApiResponse[StatsRead]: Envelope chứa các số liệu thống kê.
    """
    return ApiResponse(data=await service.stats())


@router.get("/matches", summary="Danh sách match (lọc theo mức, sắp xếp, phân trang)")
async def list_matches(
    pagination: Pagination,
    service: Service,
    level: MatchLevel | None = None,
    sort: MatchSort = "score",
    order: SortOrder = SortOrder.DESC,
) -> PaginatedResponse[AdminMatchRead]:
    """API GET /admin/matches: danh sách match có lọc theo mức, sắp xếp và phân trang (chỉ ADMIN).

    \f
    Input:
        pagination (PaginationParams): Tham số trang và kích thước trang.
        service (AdminService): Service thống kê được inject.
        level (MatchLevel | None): Lọc theo mức HIGH/MEDIUM/LOW; None để lấy tất cả.
        sort (MatchSort): Cột sắp xếp, "score" hoặc "calculated_at".
        order (SortOrder): Chiều sắp xếp asc/desc.
    Output:
        PaginatedResponse[AdminMatchRead]: Trang danh sách match kèm metadata phân trang.
    """
    return PaginatedResponse(
        data=await service.list_matches(pagination, level, sort, order)
    )


@router.get("/handovers", summary="Danh sách bàn giao (lọc, sắp xếp, phân trang)")
async def list_handovers(
    pagination: Pagination,
    service: Service,
    method: HandoverMethod | None = None,
    verified_by: UUID | None = None,
    order: SortOrder = SortOrder.DESC,
) -> PaginatedResponse[HandoverRead]:
    """API GET /admin/handovers: danh sách biên bản bàn giao có lọc và phân trang (chỉ ADMIN).

    \f
    Input:
        pagination (PaginationParams): Tham số trang và kích thước trang.
        service (AdminService): Service thống kê được inject.
        method (HandoverMethod | None): Lọc theo hình thức bàn giao.
        verified_by (UUID | None): Lọc theo ADMIN đã xác nhận bàn giao.
        order (SortOrder): Chiều sắp xếp theo thời điểm bàn giao.
    Output:
        PaginatedResponse[HandoverRead]: Trang danh sách biên bản bàn giao.
    """
    return PaginatedResponse(
        data=await service.list_handovers(pagination, method, verified_by, order)
    )
