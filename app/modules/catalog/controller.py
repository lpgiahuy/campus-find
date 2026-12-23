from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.core.dependencies import (
    get_optional_current_user,
    get_pagination,
    get_service,
    require_admin,
)
from app.db.models import User
from app.modules.catalog.schemas import (
    CategoryCreate,
    CategoryPatch,
    CategoryRead,
    CategoryUpdate,
    LocationCreate,
    LocationPatch,
    LocationRead,
    LocationUpdate,
)
from app.modules.catalog.service import CatalogService
from app.shared import examples
from app.shared.enums import UserRole
from app.shared.schemas import (
    ApiResponse,
    PaginatedData,
    PaginatedResponse,
    PaginationParams,
)
from app.shared.utils import calculate_total_pages

categories_router = APIRouter(prefix="/categories", tags=["Categories"])
locations_router = APIRouter(prefix="/locations", tags=["Locations"])


@categories_router.get(
    "",
    response_model=PaginatedResponse[CategoryRead],
    summary="Lấy danh sách danh mục (có phân trang và tìm kiếm)",
)
async def list_categories(
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    keyword: Annotated[str | None, Query(description="Từ khóa tìm kiếm")] = None,
    is_active: Annotated[
        bool | None, Query(description="Lọc theo trạng thái kích hoạt")
    ] = None,
    current_user: Annotated[User | None, Depends(get_optional_current_user)] = None,
    service: Annotated[CatalogService, Depends(get_service(CatalogService))] = None,
) -> PaginatedResponse[CategoryRead]:
    """API GET /categories: danh sách danh mục có tìm kiếm và phân trang.

    Người không phải ADMIN chỉ thấy danh mục đang hoạt động; ADMIN được lọc theo is_active.

    \f
    Input:
        pagination (PaginationParams): Tham số phân trang.
        keyword (str | None): Từ khóa tìm trong tên và mô tả.
        is_active (bool | None): Lọc theo trạng thái (chỉ có tác dụng với ADMIN).
        current_user (User | None): Người dùng hiện tại nếu đã đăng nhập.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        PaginatedResponse[CategoryRead]: Trang danh sách danh mục.
    """
    effective_is_active = (
        is_active if (current_user and current_user.role == UserRole.ADMIN) else True
    )
    items, total = await service.list_categories(
        offset=pagination.offset,
        limit=pagination.page_size,
        keyword=keyword,
        is_active=effective_is_active,
    )
    return PaginatedResponse(
        data=PaginatedData(
            items=[CategoryRead.model_validate(item) for item in items],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=calculate_total_pages(total, pagination.page_size),
        )
    )


@categories_router.get(
    "/{id}",
    response_model=ApiResponse[CategoryRead],
    summary="Xem chi tiết một danh mục",
)
async def get_category(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.CATEGORY_ID})],
    current_user: Annotated[User | None, Depends(get_optional_current_user)] = None,
    service: Annotated[CatalogService, Depends(get_service(CatalogService))] = None,
) -> ApiResponse[CategoryRead]:
    """API GET /categories/{id}: xem chi tiết một danh mục; danh mục đã ngưng hoạt động chỉ ADMIN xem được.

    \f
    Input:
        id (UUID): ID danh mục.
        current_user (User | None): Người dùng hiện tại nếu đã đăng nhập.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[CategoryRead]: Thông tin danh mục.
    """
    is_admin = bool(current_user and current_user.role == UserRole.ADMIN)
    category = await service.get_category(id, is_admin=is_admin)
    return ApiResponse(data=CategoryRead.model_validate(category))


@categories_router.post(
    "",
    response_model=ApiResponse[CategoryRead],
    status_code=status.HTTP_201_CREATED,
    summary="Tạo danh mục mới (Admin)",
    dependencies=[Depends(require_admin)],
)
async def create_category(
    data: Annotated[CategoryCreate, Body(examples=[examples.CATEGORY_CREATE])],
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[CategoryRead]:
    """API POST /categories: tạo danh mục mới (chỉ ADMIN).

    \f
    Input:
        data (CategoryCreate): Tên và mô tả danh mục.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[CategoryRead]: Danh mục vừa tạo (HTTP 201).
    """
    category = await service.create_category(data)
    return ApiResponse(
        message="Tạo danh mục thành công",
        data=CategoryRead.model_validate(category),
    )


@categories_router.put(
    "/{id}",
    response_model=ApiResponse[CategoryRead],
    summary="Cập nhật toàn bộ thông tin danh mục (Admin)",
    dependencies=[Depends(require_admin)],
)
async def update_category(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.CATEGORY_ID})],
    data: Annotated[CategoryUpdate, Body(examples=[examples.CATEGORY_UPDATE])],
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[CategoryRead]:
    """API PUT /categories/{id}: cập nhật toàn bộ thông tin danh mục (chỉ ADMIN).

    \f
    Input:
        id (UUID): ID danh mục.
        data (CategoryUpdate): Tên, mô tả và trạng thái mới.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[CategoryRead]: Danh mục sau khi cập nhật.
    """
    category = await service.update_category(id, data)
    return ApiResponse(
        message="Cập nhật danh mục thành công",
        data=CategoryRead.model_validate(category),
    )


@categories_router.patch(
    "/{id}",
    response_model=ApiResponse[CategoryRead],
    summary="Cập nhật một phần danh mục (Admin)",
    dependencies=[Depends(require_admin)],
)
async def patch_category(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.CATEGORY_ID})],
    data: Annotated[CategoryPatch, Body(examples=[examples.CATEGORY_PATCH])],
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[CategoryRead]:
    """API PATCH /categories/{id}: cập nhật một phần thông tin danh mục (chỉ ADMIN).

    \f
    Input:
        id (UUID): ID danh mục.
        data (CategoryPatch): Các trường cần thay đổi.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[CategoryRead]: Danh mục sau khi cập nhật.
    """
    category = await service.patch_category(id, data)
    return ApiResponse(
        message="Cập nhật danh mục thành công",
        data=CategoryRead.model_validate(category),
    )


@categories_router.delete(
    "/{id}",
    response_model=ApiResponse[None],
    summary="Xóa danh mục (Admin)",
    dependencies=[Depends(require_admin)],
)
async def delete_category(
    id: UUID,
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[None]:
    """API DELETE /categories/{id}: xóa vĩnh viễn danh mục chưa được tin nào sử dụng (chỉ ADMIN).

    \f
    Input:
        id (UUID): ID danh mục.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[None]: Thông báo xóa thành công.
    """
    await service.delete_category(id)
    return ApiResponse(message="Xóa danh mục thành công", data=None)


@locations_router.get(
    "",
    response_model=PaginatedResponse[LocationRead],
    summary="Lấy danh sách địa điểm (có phân trang và tìm kiếm)",
)
async def list_locations(
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    keyword: Annotated[str | None, Query(description="Từ khóa tìm kiếm")] = None,
    is_active: Annotated[
        bool | None, Query(description="Lọc theo trạng thái kích hoạt")
    ] = None,
    current_user: Annotated[User | None, Depends(get_optional_current_user)] = None,
    service: Annotated[CatalogService, Depends(get_service(CatalogService))] = None,
) -> PaginatedResponse[LocationRead]:
    """API GET /locations: danh sách địa điểm có tìm kiếm và phân trang.

    Người không phải ADMIN chỉ thấy địa điểm đang hoạt động; ADMIN được lọc theo is_active.

    \f
    Input:
        pagination (PaginationParams): Tham số phân trang.
        keyword (str | None): Từ khóa tìm trong tên và mô tả.
        is_active (bool | None): Lọc theo trạng thái (chỉ có tác dụng với ADMIN).
        current_user (User | None): Người dùng hiện tại nếu đã đăng nhập.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        PaginatedResponse[LocationRead]: Trang danh sách địa điểm.
    """
    effective_is_active = (
        is_active if (current_user and current_user.role == UserRole.ADMIN) else True
    )
    items, total = await service.list_locations(
        offset=pagination.offset,
        limit=pagination.page_size,
        keyword=keyword,
        is_active=effective_is_active,
    )
    return PaginatedResponse(
        data=PaginatedData(
            items=[LocationRead.model_validate(item) for item in items],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=calculate_total_pages(total, pagination.page_size),
        )
    )


@locations_router.get(
    "/{id}",
    response_model=ApiResponse[LocationRead],
    summary="Xem chi tiết một địa điểm",
)
async def get_location(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.LOCATION_ID})],
    current_user: Annotated[User | None, Depends(get_optional_current_user)] = None,
    service: Annotated[CatalogService, Depends(get_service(CatalogService))] = None,
) -> ApiResponse[LocationRead]:
    """API GET /locations/{id}: xem chi tiết một địa điểm; địa điểm đã ngưng hoạt động chỉ ADMIN xem được.

    \f
    Input:
        id (UUID): ID địa điểm.
        current_user (User | None): Người dùng hiện tại nếu đã đăng nhập.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[LocationRead]: Thông tin địa điểm.
    """
    is_admin = bool(current_user and current_user.role == UserRole.ADMIN)
    location = await service.get_location(id, is_admin=is_admin)
    return ApiResponse(data=LocationRead.model_validate(location))


@locations_router.post(
    "",
    response_model=ApiResponse[LocationRead],
    status_code=status.HTTP_201_CREATED,
    summary="Tạo địa điểm mới (Admin)",
    dependencies=[Depends(require_admin)],
)
async def create_location(
    data: Annotated[LocationCreate, Body(examples=[examples.LOCATION_CREATE])],
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[LocationRead]:
    """API POST /locations: tạo địa điểm mới (chỉ ADMIN).

    \f
    Input:
        data (LocationCreate): Tên và mô tả địa điểm.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[LocationRead]: Địa điểm vừa tạo (HTTP 201).
    """
    location = await service.create_location(data)
    return ApiResponse(
        message="Tạo địa điểm thành công",
        data=LocationRead.model_validate(location),
    )


@locations_router.put(
    "/{id}",
    response_model=ApiResponse[LocationRead],
    summary="Cập nhật toàn bộ thông tin địa điểm (Admin)",
    dependencies=[Depends(require_admin)],
)
async def update_location(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.LOCATION_ID})],
    data: Annotated[LocationUpdate, Body(examples=[examples.LOCATION_UPDATE])],
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[LocationRead]:
    """API PUT /locations/{id}: cập nhật toàn bộ thông tin địa điểm (chỉ ADMIN).

    \f
    Input:
        id (UUID): ID địa điểm.
        data (LocationUpdate): Tên, mô tả và trạng thái mới.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[LocationRead]: Địa điểm sau khi cập nhật.
    """
    location = await service.update_location(id, data)
    return ApiResponse(
        message="Cập nhật địa điểm thành công",
        data=LocationRead.model_validate(location),
    )


@locations_router.patch(
    "/{id}",
    response_model=ApiResponse[LocationRead],
    summary="Cập nhật một phần địa điểm (Admin)",
    dependencies=[Depends(require_admin)],
)
async def patch_location(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.LOCATION_ID})],
    data: Annotated[LocationPatch, Body(examples=[examples.LOCATION_PATCH])],
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[LocationRead]:
    """API PATCH /locations/{id}: cập nhật một phần thông tin địa điểm (chỉ ADMIN).

    \f
    Input:
        id (UUID): ID địa điểm.
        data (LocationPatch): Các trường cần thay đổi.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[LocationRead]: Địa điểm sau khi cập nhật.
    """
    location = await service.patch_location(id, data)
    return ApiResponse(
        message="Cập nhật địa điểm thành công",
        data=LocationRead.model_validate(location),
    )


@locations_router.delete(
    "/{id}",
    response_model=ApiResponse[None],
    summary="Xóa địa điểm (Admin)",
    dependencies=[Depends(require_admin)],
)
async def delete_location(
    id: UUID,
    service: Annotated[CatalogService, Depends(get_service(CatalogService))],
) -> ApiResponse[None]:
    """API DELETE /locations/{id}: xóa vĩnh viễn địa điểm chưa được tin nào sử dụng (chỉ ADMIN).

    \f
    Input:
        id (UUID): ID địa điểm.
        service (CatalogService): Service danh mục/địa điểm được inject.
    Output:
        ApiResponse[None]: Thông báo xóa thành công.
    """
    await service.delete_location(id)
    return ApiResponse(message="Xóa địa điểm thành công", data=None)
