"""Handover Controller."""
from typing import Annotated

from fastapi import APIRouter, Body, Depends, status

from app.core.dependencies import get_service, require_admin
from app.db.models import User
from app.modules.handovers.schemas import HandoverCreate, HandoverRead
from app.modules.handovers.service import HandoverService
from app.shared import examples
from app.shared.schemas import ApiResponse

router = APIRouter(prefix="/handovers", tags=["Handovers"])


@router.post(
    "",
    response_model=ApiResponse[HandoverRead],
    status_code=status.HTTP_201_CREATED,
    summary="Lập biên bản bàn giao (ADMIN): claim APPROVED → COMPLETED, tin nhặt → RETURNED",
)
async def create_handover(
    data: Annotated[HandoverCreate, Body(examples=[examples.HANDOVER])],
    admin: Annotated[User, Depends(require_admin)],
    service: Annotated[HandoverService, Depends(get_service(HandoverService))],
):
    """API POST /handovers: ADMIN lập biên bản bàn giao cho claim đã duyệt.

    Claim chuyển APPROVED -> COMPLETED, tin nhặt -> RETURNED, tin mất (nếu còn mở) -> RESOLVED.
    Các claim khác còn hiệu lực của cùng tin nhặt hoặc tin mất bị hủy (CANCELLED).

    - `IN_PERSON`: cả hai bên phải gọi `/claims/{id}/handover/confirm` trước, nếu không trả 409.
    - `ADMIN_ASSISTED`: ADMIN chứng kiến trực tiếp nên không cần xác nhận.

    \f
    Input:
        data (HandoverCreate): ID claim, hình thức bàn giao và ghi chú.
        admin (User): ADMIN đang thao tác.
        service (HandoverService): Service bàn giao được inject.
    Output:
        ApiResponse[HandoverRead]: Biên bản bàn giao vừa tạo (HTTP 201).
    """
    return ApiResponse(message="Bàn giao thành công", data=await service.create(data, admin))
