"""Claims Controller."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.core.dependencies import (
    get_current_user,
    get_pagination,
    get_service,
    require_admin,
)
from app.db.models import User
from app.modules.claims.schemas import (
    ClaimApprove,
    ClaimCreate,
    ClaimPrivate,
    ClaimPublic,
    ClaimReject,
    ClaimScope,
    EvidenceCreate,
    HandoverDispute,
)
from app.modules.claims.service import ClaimService
from app.shared import examples
from app.shared.enums import ClaimStatus, SortOrder
from app.shared.schemas import (
    ApiResponse,
    PaginatedData,
    PaginatedResponse,
    PaginationParams,
)
from app.shared.utils import calculate_total_pages

router = APIRouter(prefix="/claims", tags=["Claims"])

Service = Annotated[ClaimService, Depends(get_service(ClaimService))]
CurrentUser = Annotated[User, Depends(get_current_user)]
Admin = Annotated[User, Depends(require_admin)]
# Finder thấy dạng Public (không có reason / bằng chứng); claimant / ADMIN thấy Private.
ReadSchema = ClaimPrivate | ClaimPublic


@router.post(
    "",
    response_model=ApiResponse[ClaimPrivate],
    status_code=status.HTTP_201_CREATED,
    summary="Gửi yêu cầu nhận đồ (kèm bằng chứng)",
)
async def create_claim(data: Annotated[ClaimCreate, Body(examples=[examples.CLAIM_CREATE])], user: CurrentUser, service: Service):
    """API POST /claims: gửi yêu cầu nhận đồ cho một tin nhặt được, kèm bằng chứng.

    \f
    Input:
        data (ClaimCreate): ID tin nhặt, ID tin mất (tùy chọn), lý do và danh sách bằng chứng.
        user (User): Người gửi yêu cầu.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate]: Yêu cầu vừa tạo (HTTP 201).
    """
    return ApiResponse(
        message="Gửi yêu cầu nhận đồ thành công", data=await service.create(data, user)
    )


@router.get(
    "",
    response_model=PaginatedResponse[ReadSchema],
    summary="Danh sách yêu cầu: mine = tôi gửi, received = trên tin nhặt của tôi, all = ADMIN",
)
async def list_claims(
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    user: CurrentUser,
    service: Service,
    scope: Annotated[ClaimScope, Query()] = ClaimScope.MINE,
    claim_status: Annotated[ClaimStatus | None, Query(alias="status")] = None,
    order: Annotated[SortOrder, Query(description="Sắp xếp theo ngày tạo")] = SortOrder.DESC,
):
    """API GET /claims: danh sách yêu cầu theo phạm vi, lọc trạng thái, phân trang.

    Phạm vi: mine = do tôi gửi, received = trên tin nhặt của tôi, all = toàn bộ (chỉ ADMIN).

    \f
    Input:
        pagination (PaginationParams): Tham số phân trang.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
        scope (ClaimScope): Phạm vi danh sách.
        claim_status (ClaimStatus | None): Lọc theo trạng thái (query "status").
        order (SortOrder): Chiều sắp xếp theo ngày tạo.
    Output:
        PaginatedResponse[ClaimPrivate | ClaimPublic]: Trang danh sách; finder thấy dạng Public.
    """
    items, total = await service.list(
        user, scope, claim_status, pagination.offset, pagination.page_size, order
    )
    return PaginatedResponse(
        data=PaginatedData(
            items=items,
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=calculate_total_pages(total, pagination.page_size),
        )
    )


@router.get(
    "/{id}",
    response_model=ApiResponse[ReadSchema],
    summary="Chi tiết yêu cầu (claimant / finder / ADMIN)",
)
async def get_claim(id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})], user: CurrentUser, service: Service):
    """API GET /claims/{id}: xem chi tiết yêu cầu (người gửi, người nhặt hoặc ADMIN).

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate | ClaimPublic]: Chi tiết yêu cầu theo quyền của người xem.
    """
    return ApiResponse(data=await service.get(id, user))


@router.post(
    "/{id}/evidence",
    response_model=ApiResponse[ClaimPrivate],
    status_code=status.HTTP_201_CREATED,
    summary="Thêm bằng chứng (claimant, khi PENDING / UNDER_REVIEW)",
)
async def add_evidence(id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})], data: Annotated[EvidenceCreate, Body(examples=[examples.EVIDENCE])], user: CurrentUser, service: Service):
    """API POST /claims/{id}/evidence: người gửi bổ sung bằng chứng khi claim còn PENDING/UNDER_REVIEW.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        data (EvidenceCreate): Nội dung bằng chứng và link file (tùy chọn).
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate]: Yêu cầu sau khi thêm bằng chứng (HTTP 201).
    """
    return ApiResponse(
        message="Thêm bằng chứng thành công",
        data=await service.add_evidence(id, data, user),
    )


@router.post(
    "/{id}/withdraw",
    response_model=ApiResponse[ClaimPrivate],
    summary="Rút yêu cầu (claimant, khi PENDING / UNDER_REVIEW)",
)
async def withdraw_claim(id: Annotated[UUID, Path(json_schema_extra={"example": examples.WITHDRAWN_CLAIM_ID})], user: CurrentUser, service: Service):
    """API POST /claims/{id}/withdraw: người gửi rút yêu cầu khi còn PENDING/UNDER_REVIEW.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate]: Yêu cầu ở trạng thái WITHDRAWN.
    """
    return ApiResponse(message="Đã rút yêu cầu", data=await service.withdraw(id, user))


@router.post(
    "/{id}/consent",
    response_model=ApiResponse[ReadSchema],
    summary="Đồng ý chia sẻ liên hệ (claimant hoặc finder, khi APPROVED); đủ hai bên mới hiện số",
)
async def consent_claim(id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})], user: CurrentUser, service: Service):
    """API POST /claims/{id}/consent: một bên đồng ý chia sẻ liên hệ; đủ hai bên mới hiện số.

    Chỉ dùng được khi claim đã APPROVED và hồ sơ của người gọi đã có số điện thoại.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate | ClaimPublic]: Yêu cầu sau khi ghi nhận đồng ý.
    """
    return ApiResponse(
        message="Đã ghi nhận đồng ý chia sẻ liên hệ",
        data=await service.consent(id, user),
    )


@router.post(
    "/{id}/approve",
    response_model=ApiResponse[ClaimPrivate],
    summary="Duyệt yêu cầu (ADMIN, khi PENDING / UNDER_REVIEW)",
)
async def approve_claim(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})], admin: Admin, service: Service, data: Annotated[ClaimApprove | None, Body(examples=[examples.APPROVE])] = None
):
    """API POST /claims/{id}/approve: ADMIN duyệt yêu cầu đang PENDING/UNDER_REVIEW.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        admin (User): ADMIN đang thao tác.
        service (ClaimService): Service claim được inject.
        data (ClaimApprove | None): Ghi chú duyệt (tùy chọn, có thể bỏ body).
    Output:
        ApiResponse[ClaimPrivate]: Yêu cầu ở trạng thái APPROVED.
    """
    result = await service.approve(id, data or ClaimApprove(), admin)
    return ApiResponse(message="Đã duyệt yêu cầu", data=result)


@router.post(
    "/{id}/reject",
    response_model=ApiResponse[ClaimPrivate],
    summary="Từ chối yêu cầu (ADMIN, khi PENDING / UNDER_REVIEW / APPROVED; bắt buộc review_note)",
)
async def reject_claim(id: Annotated[UUID, Path(json_schema_extra={"example": examples.REJECTED_CLAIM_ID})], data: Annotated[ClaimReject, Body(examples=[examples.REJECT])], admin: Admin, service: Service):
    """API POST /claims/{id}/reject: ADMIN từ chối yêu cầu, bắt buộc ghi lý do.

    Từ chối được cả yêu cầu đã APPROVED, ví dụ khi hẹn trả đồ không thành.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        data (ClaimReject): Lý do từ chối (review_note).
        admin (User): ADMIN đang thao tác.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate]: Yêu cầu ở trạng thái REJECTED.
    """
    return ApiResponse(message="Đã từ chối yêu cầu", data=await service.reject(id, data, admin))


@router.post(
    "/{id}/consent/decline",
    response_model=ApiResponse[ReadSchema],
    summary="Từ chối / thu hồi đồng ý chia sẻ liên hệ (khi APPROVED và số chưa được chia sẻ)",
)
async def decline_consent(id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})], user: CurrentUser, service: Service):
    """API POST /claims/{id}/consent/decline: từ chối/thu hồi đồng ý chia sẻ liên hệ
    (chỉ khi claim APPROVED và số chưa được chia sẻ).

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate | ClaimPublic]: Yêu cầu sau khi ghi nhận không đồng ý.
    """
    return ApiResponse(
        message="Đã ghi nhận không chia sẻ liên hệ",
        data=await service.decline_consent(id, user),
    )


@router.post(
    "/{id}/handover/confirm",
    response_model=ApiResponse[ReadSchema],
    summary="Xác nhận đã gặp và giao / nhận đúng đồ (claimant hoặc finder, khi APPROVED)",
)
async def confirm_handover(id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})], user: CurrentUser, service: Service):
    """API POST /claims/{id}/handover/confirm: một bên xác nhận đã gặp và giao/nhận đúng đồ.

    Đủ cả hai bên thì ADMIN mới lập được biên bản IN_PERSON.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate | ClaimPublic]: Yêu cầu sau khi ghi nhận xác nhận.
    """
    return ApiResponse(
        message="Đã ghi nhận xác nhận giao nhận",
        data=await service.confirm_handover(id, user),
    )


@router.post(
    "/{id}/handover/revoke",
    response_model=ApiResponse[ReadSchema],
    summary="Rút xác nhận giao nhận của mình (khi APPROVED, trước khi lập biên bản)",
)
async def revoke_handover(id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})], user: CurrentUser, service: Service):
    """API POST /claims/{id}/handover/revoke: rút xác nhận giao nhận của mình trước khi lập biên bản.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate | ClaimPublic]: Yêu cầu sau khi rút xác nhận.
    """
    return ApiResponse(
        message="Đã rút xác nhận giao nhận",
        data=await service.revoke_handover(id, user),
    )


@router.post(
    "/{id}/handover/dispute",
    response_model=ApiResponse[ReadSchema],
    summary="Báo gặp nhưng không khớp: hủy yêu cầu, tin nhặt / tin mất vẫn mở",
)
async def dispute_handover(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.DISPUTED_CLAIM_ID})], data: Annotated[HandoverDispute, Body(examples=[examples.DISPUTE])], user: CurrentUser, service: Service
):
    """API POST /claims/{id}/handover/dispute: báo đã gặp nhưng đồ không khớp; claim bị hủy,
    tin nhặt và tin mất vẫn mở.

    \f
    Input:
        id (UUID): ID yêu cầu nhận đồ.
        data (HandoverDispute): Lý do không khớp.
        user (User): Người dùng đang đăng nhập.
        service (ClaimService): Service claim được inject.
    Output:
        ApiResponse[ClaimPrivate | ClaimPublic]: Yêu cầu ở trạng thái CANCELLED.
    """
    return ApiResponse(
        message="Đã hủy yêu cầu do giao nhận không khớp",
        data=await service.dispute_handover(id, data, user),
    )
