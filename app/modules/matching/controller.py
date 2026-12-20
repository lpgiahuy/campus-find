"""Matching Controller."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, status

from app.core.dependencies import get_current_user, get_service
from app.db.models import User
from app.modules.matching.engine.fuzzy import detailed_fuzzy_match
from app.modules.matching.engine.scorer import calculate_match_score
from app.modules.matching.repository import Side
from app.modules.matching.schemas import (
    FuzzyCheckRequest,
    FuzzySimilarityResult,
    MatchRead,
    MatchScoreRequest,
    MatchScoreResult,
    NotificationRead,
)
from app.modules.matching.service import MatchingService
from app.shared import examples
from app.shared.schemas import ApiResponse

router = APIRouter(prefix="/matching", tags=["Matching"])
notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])

Service = Annotated[MatchingService, Depends(get_service(MatchingService))]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "/similarity",
    response_model=ApiResponse[FuzzySimilarityResult],
    summary="Kiểm tra độ tương đồng mờ giữa hai chuỗi (Fuzzy String Matching)",
    description=(
        "So khớp mờ chuỗi ký tự kết hợp Levenshtein và Token Similarity, "
        "tự động bỏ dấu tiếng Việt. Chỉ thay từ đồng nghĩa khi gửi `alias_type` "
        "là `item` (tên đồ) hoặc `color` (màu)."
    ),
)
def check_similarity(
    payload: Annotated[FuzzyCheckRequest, Body(examples=[examples.SIMILARITY])],
) -> ApiResponse[FuzzySimilarityResult]:
    """API POST /matching/similarity: thử nghiệm độ tương đồng mờ giữa hai chuỗi văn bản.

    \f
    Input:
        payload (FuzzyCheckRequest): Hai chuỗi cần so và bảng alias ("item"/"color"/null).
    Output:
        ApiResponse[FuzzySimilarityResult]: Điểm tổng hợp, hai chuỗi đã chuẩn hóa và chi tiết chỉ số.
    """
    result = detailed_fuzzy_match(
        text_a=payload.text_a,
        text_b=payload.text_b,
        alias_table=payload.alias_type,
    )
    return ApiResponse(
        success=True,
        message="Tính toán độ tương đồng thành công",
        data=result,
    )


@router.post(
    "/score",
    response_model=ApiResponse[MatchScoreResult],
    summary="Tính điểm tương đồng có trọng số giữa hai tin (Weighted Matching Score)",
    description=(
        "Tính toán điểm tương đồng trên thang 0–100 kết hợp 5 tiêu chí: "
        "Tên (35%), Danh mục (25%), Màu sắc (15%), Địa điểm (15%), Thời gian (10%). "
        "Trả về chi tiết điểm thành phần (breakdown), lý do giải trình (reasons), "
        "và phân loại ngưỡng HIGH (≥80), MEDIUM (60–79), LOW (<60). "
        "Điểm tên dưới 50 thì luôn là LOW."
    ),
)
def calculate_score(
    payload: Annotated[MatchScoreRequest, Body(examples=[examples.SCORE])],
) -> ApiResponse[MatchScoreResult]:
    """API POST /matching/score: tính điểm tương đồng có trọng số giữa tin mất và tin nhặt.

    \f
    Input:
        payload (MatchScoreRequest): Thông tin hai món đồ (tên, danh mục, màu, địa điểm, thời gian).
    Output:
        ApiResponse[MatchScoreResult]: Tổng điểm, mức độ khớp, lý do và điểm thành phần.
    """
    result = calculate_match_score(lost=payload.lost, found=payload.found)
    return ApiResponse(
        success=True,
        message="Tính toán điểm tương đồng thành công",
        data=result,
    )


@router.post(
    "/{side}/{report_id}/recalculate",
    response_model=ApiResponse[list[MatchRead]],
    summary="Tính lại match cho một tin (chủ tin hoặc ADMIN, tin còn OPEN)",
    description=(
        "`side`: `lost` (tin mất) hoặc `found` (tin nhặt). Lọc ứng viên, chấm điểm, "
        "lưu các cặp MEDIUM/HIGH và xóa cặp không còn đạt. Match HIGH được đánh dấu "
        "thông báo cho cả hai bên. Đăng hoặc sửa tin đã tự chạy bước này."
    ),
)
async def recalculate_matches(
    side: Annotated[Side, Path(json_schema_extra={"example": "lost"})],
    report_id: Annotated[UUID, Path(json_schema_extra={"example": examples.LOST_ID})],
    user: CurrentUser, service: Service
):
    """API POST /matching/{side}/{report_id}/recalculate: tính lại match cho một tin còn OPEN
    (chủ tin hoặc ADMIN).

    \f
    Input:
        side (Side): Phía của tin, "lost" hoặc "found".
        report_id (UUID): ID tin nguồn.
        user (User): Người dùng đang đăng nhập.
        service (MatchingService): Service ghép cặp được inject.
    Output:
        ApiResponse[list[MatchRead]]: Danh sách match MEDIUM/HIGH sau khi tính lại.
    """
    return ApiResponse(
        message="Tính lại match thành công",
        data=await service.recalculate(side, report_id, user),
    )


@router.get(
    "/{side}/{report_id}",
    response_model=ApiResponse[list[MatchRead]],
    summary="Danh sách match đã lưu của một tin (chủ tin hoặc ADMIN)",
    description=(
        "Chỉ hiện match có tin bên kia còn OPEN, điểm giảm dần. Chủ tin xem → "
        "các match HIGH đã thông báo được đánh dấu đã xem (có `notified_at` mà "
        "`seen_at` = null nghĩa là mới)."
    ),
)
async def list_matches(
    side: Annotated[Side, Path(json_schema_extra={"example": "lost"})],
    report_id: Annotated[UUID, Path(json_schema_extra={"example": examples.LOST_ID})],
    user: CurrentUser, service: Service
):
    """API GET /matching/{side}/{report_id}: danh sách match đã lưu của một tin (chủ tin hoặc ADMIN).

    \f
    Input:
        side (Side): Phía của tin, "lost" hoặc "found".
        report_id (UUID): ID tin nguồn.
        user (User): Người dùng đang đăng nhập.
        service (MatchingService): Service ghép cặp được inject.
    Output:
        ApiResponse[list[MatchRead]]: Match có tin bên kia còn OPEN, điểm giảm dần.
    """
    return ApiResponse(data=await service.list(side, report_id, user))


@notifications_router.get(
    "/unread",
    response_model=ApiResponse[list[NotificationRead]],
    summary="Thông báo match HIGH (≥80) chưa đọc của tôi, mới nhất trước",
    description=(
        "Gồm cả tin mất và tin nhặt của người dùng. Chỉ trả dữ liệu công khai của tin bên kia, "
        "không có số điện thoại."
    ),
)
async def list_unread_notifications(user: CurrentUser, service: Service):
    """API GET /notifications/unread: thông báo match HIGH chưa đọc của người dùng, mới nhất trước.

    \f
    Input:
        user (User): Người dùng đang đăng nhập.
        service (MatchingService): Service ghép cặp được inject.
    Output:
        ApiResponse[list[NotificationRead]]: Danh sách thông báo chưa đọc.
    """
    return ApiResponse(data=await service.list_unread_notifications(user))


@notifications_router.post(
    "/{match_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Đánh dấu đã đọc thông báo của một match (idempotent)",
)
async def mark_notification_read(
    match_id: Annotated[UUID, Path(json_schema_extra={"example": examples.MATCH_ID})], user: CurrentUser, service: Service
) -> None:
    """API POST /notifications/{match_id}/read: đánh dấu đã đọc thông báo của một match (idempotent).

    \f
    Input:
        match_id (UUID): ID match.
        user (User): Người dùng đang đăng nhập.
        service (MatchingService): Service ghép cặp được inject.
    Output:
        None (HTTP 204).
    """
    await service.mark_notification_read(match_id, user)
