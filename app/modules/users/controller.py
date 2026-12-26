from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Query

from app.core.dependencies import (
    ensure_owner_or_admin,
    get_current_user,
    get_pagination,
    get_service,
    require_admin,
)
from app.db.models import User
from app.modules.users.schemas import UserProfileUpdate, UserRead, UserStatusUpdate
from app.modules.users.service import UserService
from app.shared import examples
from app.shared.enums import UserRole
from app.shared.schemas import (
    ApiResponse,
    PaginatedData,
    PaginatedResponse,
    PaginationParams,
    SearchKeyword,
)
from app.shared.utils import calculate_total_pages

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "",
    response_model=PaginatedResponse[UserRead],
    summary="Danh sách người dùng (Admin)",
    dependencies=[Depends(require_admin)],
)
async def list_users(
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    keyword: Annotated[
        SearchKeyword | None, Query(description="Tìm kiếm theo tên, email hoặc SĐT")
    ] = None,
    role: Annotated[UserRole | None, Query(description="Lọc theo vai trò")] = None,
    is_active: Annotated[
        bool | None, Query(description="Lọc theo trạng thái hoạt động")
    ] = None,
    service: Annotated[UserService, Depends(get_service(UserService))] = None,
) -> PaginatedResponse[UserRead]:
    """API GET /users: danh sách người dùng có tìm kiếm, lọc và phân trang (chỉ ADMIN).

    \f
    Input:
        pagination (PaginationParams): Tham số phân trang.
        keyword (str | None): Từ khóa tìm theo tên, email hoặc số điện thoại.
        role (UserRole | None): Lọc theo vai trò.
        is_active (bool | None): Lọc theo trạng thái hoạt động.
        service (UserService): Service người dùng được inject.
    Output:
        PaginatedResponse[UserRead]: Trang danh sách người dùng.
    """
    role_str = role.value if role else None
    items, total = await service.list_users(
        offset=pagination.offset,
        limit=pagination.page_size,
        keyword=keyword,
        role=role_str,
        is_active=is_active,
    )
    return PaginatedResponse(
        data=PaginatedData(
            items=[UserRead.model_validate(item) for item in items],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=calculate_total_pages(total, pagination.page_size),
        )
    )


@router.patch(
    "/me",
    response_model=ApiResponse[UserRead],
    summary="Cập nhật thông tin cá nhân của tài khoản đang đăng nhập",
)
async def update_my_profile(
    data: Annotated[UserProfileUpdate, Body(examples=[examples.PROFILE])],
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_service(UserService))],
) -> ApiResponse[UserRead]:
    """API PATCH /users/me: cập nhật họ tên/số điện thoại của tài khoản đang đăng nhập.

    \f
    Input:
        data (UserProfileUpdate): Các trường cần cập nhật.
        current_user (User): Người dùng hiện tại.
        service (UserService): Service người dùng được inject.
    Output:
        ApiResponse[UserRead]: Thông tin tài khoản sau khi cập nhật.
    """
    updated_user = await service.update_profile(current_user.id, data)
    return ApiResponse(
        message="Cập nhật thông tin cá nhân thành công",
        data=UserRead.model_validate(updated_user),
    )


@router.get(
    "/{id}",
    response_model=ApiResponse[UserRead],
    summary="Xem chi tiết người dùng (Admin hoặc chính chủ)",
)
async def get_user_by_id(
    # json_schema_extra: ghi thêm id mẫu để Swagger (/docs) điền sẵn, không ảnh hưởng lúc chạy
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.USER1_ID})],
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_service(UserService))],
) -> ApiResponse[UserRead]:
    """API GET /users/{id}: xem chi tiết một người dùng (ADMIN hoặc chính chủ).

    \f
    Input:
        id (UUID): ID người dùng cần xem.
        current_user (User): Người dùng hiện tại.
        service (UserService): Service người dùng được inject.
    Output:
        ApiResponse[UserRead]: Thông tin người dùng.
    Raises:
        ForbiddenError: Không phải chính chủ và không phải ADMIN.
        NotFoundError: Người dùng không tồn tại.
    """
    ensure_owner_or_admin(current_user, id)
    user = await service.get_user_by_id(id)
    return ApiResponse(data=UserRead.model_validate(user))


@router.patch(
    "/{id}/status",
    response_model=ApiResponse[UserRead],
    summary="Khóa hoặc mở khóa tài khoản (Admin)",
)
async def update_user_status(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.USER3_ID})],
    data: Annotated[UserStatusUpdate, Body(examples=[examples.USER_STATUS])],
    current_admin: Annotated[User, Depends(require_admin)],
    service: Annotated[UserService, Depends(get_service(UserService))],
) -> ApiResponse[UserRead]:
    """API PATCH /users/{id}/status: khóa hoặc mở khóa tài khoản (chỉ ADMIN).

    Không khóa được tài khoản ADMIN, kể cả của chính mình.

    \f
    Input:
        id (UUID): ID tài khoản cần đổi trạng thái.
        data (UserStatusUpdate): Trạng thái is_active mới.
        current_admin (User): ADMIN đang thao tác.
        service (UserService): Service người dùng được inject.
    Output:
        ApiResponse[UserRead]: Thông tin tài khoản sau khi đổi trạng thái.
    """
    updated_user = await service.update_status(id, data.is_active, current_admin)
    action_text = "Mở khóa" if data.is_active else "Khóa"
    return ApiResponse(
        message=f"{action_text} tài khoản thành công",
        data=UserRead.model_validate(updated_user),
    )
