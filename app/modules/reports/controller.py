"""Reports Controller."""

from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.core.dependencies import (
    get_current_user,
    get_optional_current_user,
    get_pagination,
    get_service,
)
from app.db.models import User
from app.modules.matching.service import MatchingService
from app.modules.matching.sides import Side
from app.modules.reports.schemas import (
    FoundReportCreate,
    FoundReportPatch,
    FoundReportPrivate,
    FoundReportPublic,
    LostReportCreate,
    LostReportPatch,
    LostReportPrivate,
    LostReportPublic,
)
from app.modules.reports.service import (
    FoundReportService,
    LostReportService,
    ReportService,
    is_owner_or_admin,
)
from app.shared import examples
from app.shared.enums import FoundReportStatus, LostReportStatus, SortOrder
from app.shared.schemas import (
    ApiResponse,
    BaseSchema,
    PaginatedData,
    PaginatedResponse,
    PaginationParams,
)
from app.shared.utils import calculate_total_pages


def build_report_router(
    *,
    prefix: str,
    tag: str,
    side: Side,
    service_cls: type[ReportService],
    create_schema: type[BaseSchema],
    patch_schema: type[BaseSchema],
    public_schema: type[BaseSchema],
    private_schema: type[BaseSchema],
    status_enum: type[StrEnum],
    create_example: dict[str, Any],
    patch_example: dict[str, Any],
    id_example: str,
    close_id_example: str,
) -> APIRouter:
    """Tạo router cho tin mất hoặc tin nhặt; hai loại tin có cùng 5 endpoint, chỉ khác schema/service.

    Các endpoint: tạo tin, danh sách, chi tiết, sửa và đóng tin. Tạo/sửa tin sẽ
    tính lại kết quả ghép cặp (matching) cho tin đó.

    Input:
        prefix (str): Tiền tố đường dẫn, ví dụ "/lost-reports".
        tag (str): Tên nhóm hiển thị trên Swagger.
        side (Side): Phía của tin trong matching, "lost" hoặc "found".
        service_cls (type[ReportService]): Lớp service xử lý loại tin.
        create_schema (type[BaseSchema]): Schema body khi tạo tin.
        patch_schema (type[BaseSchema]): Schema body khi sửa tin.
        public_schema (type[BaseSchema]): Schema trả về cho người xem thường.
        private_schema (type[BaseSchema]): Schema trả về cho chủ tin/ADMIN.
        status_enum (type[StrEnum]): Enum trạng thái của loại tin.
        create_example (dict[str, Any]): Body mẫu trên Swagger khi tạo tin.
        patch_example (dict[str, Any]): Body mẫu trên Swagger khi sửa tin.
        id_example (str): ID tin mẫu trên Swagger.
        close_id_example (str): ID tin mẫu cho API đóng tin.
    Output:
        APIRouter: Router đã đăng ký đủ 5 endpoint.
    """
    router = APIRouter(prefix=prefix, tags=[tag])
    label = service_cls.get_label()
    Service = Annotated[service_cls, Depends(get_service(service_cls))]
    Matching = Annotated[MatchingService, Depends(get_service(MatchingService))]
    CurrentUser = Annotated[User, Depends(get_current_user)]
    # Xem danh sách / chi tiết không cần đăng nhập; token sai coi như khách.
    OptionalUser = Annotated[User | None, Depends(get_optional_current_user)]
    ReportId = Annotated[UUID, Path(json_schema_extra={"example": id_example})]
    # Dữ liệu công khai thiếu field riêng tư (không có default) nên chỉ khớp Public.
    ReadSchema = private_schema | public_schema

    def to_read(user: User | None, report):
        """Chọn schema trả về theo quyền người xem.

        Input:
            user (User | None): Người xem (None nếu chưa đăng nhập).
            report: Bản ghi LostReport hoặc FoundReport.
        Output:
            BaseSchema: Dạng private nếu là chủ tin/ADMIN, ngược lại dạng public.
        """
        schema = private_schema if is_owner_or_admin(user, report) else public_schema
        return schema.model_validate(report)

    @router.post(
        "",
        response_model=ApiResponse[private_schema],
        status_code=status.HTTP_201_CREATED,
        summary=f"Đăng {label.lower()}",
        description="Đăng tin mới và tự động tính ghép cặp (match) cho tin đó.",
    )
    async def create_report(
        data: Annotated[create_schema, Body(examples=[create_example])],
        user: CurrentUser,
        service: Service,
        matching: Matching,
    ):
        """API POST {prefix}: đăng tin mới và tính ghép cặp cho tin đó.

        \f
        Input:
            data (create_schema): Dữ liệu tin.
            user (User): Người đăng tin.
            service (ReportService): Service loại tin được inject.
            matching (MatchingService): Service ghép cặp được inject.
        Output:
            ApiResponse[private_schema]: Tin vừa tạo (HTTP 201).
        """
        report = await service.create(data, user)
        await matching.recalculate(side, report.id, user)
        return ApiResponse(
            message=f"Đăng {label.lower()} thành công",
            data=private_schema.model_validate(report),
        )

    @router.get(
        "",
        response_model=PaginatedResponse[ReadSchema],
        summary=f"Danh sách {label.lower()} (riêng tư với tin của mình / ADMIN)",
        description="Không bắt buộc đăng nhập. Mặc định chỉ tin OPEN; khi `mine=true` mặc định mọi trạng thái.",
    )
    async def list_reports(
        pagination: Annotated[PaginationParams, Depends(get_pagination)],
        user: OptionalUser,
        service: Service,
        status: Annotated[
            status_enum | None,
            Query(description="Mặc định OPEN; khi mine=true mặc định mọi trạng thái"),
        ] = None,
        category_id: Annotated[UUID | None, Query()] = None,
        location_id: Annotated[UUID | None, Query()] = None,
        mine: Annotated[
            bool, Query(description="Chỉ tin của tôi (cần đăng nhập)")
        ] = False,
        order: Annotated[SortOrder, Query(description="Sắp xếp theo thời gian mất / nhặt")] = SortOrder.DESC,
    ):
        """API GET {prefix}: danh sách tin có lọc và phân trang, không bắt buộc đăng nhập.

        Mặc định chỉ tin OPEN; khi mine=true mặc định mọi trạng thái.

        \f
        Input:
            pagination (PaginationParams): Tham số phân trang.
            user (User | None): Người xem (None nếu chưa đăng nhập hoặc token sai).
            service (ReportService): Service loại tin được inject.
            status (status_enum | None): Lọc theo trạng thái.
            category_id (UUID | None): Lọc theo danh mục.
            location_id (UUID | None): Lọc theo địa điểm.
            mine (bool): Chỉ lấy tin của tôi (cần đăng nhập).
            order (SortOrder): Chiều sắp xếp theo thời điểm mất/nhặt.
        Output:
            PaginatedResponse[private_schema | public_schema]: Trang danh sách tin.
        """
        items, total = await service.list(
            user,
            mine=mine,
            status=status,
            category_id=category_id,
            location_id=location_id,
            order=order,
            offset=pagination.offset,
            limit=pagination.page_size,
        )
        return PaginatedResponse(
            data=PaginatedData(
                items=[to_read(user, item) for item in items],
                total=total,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pages=calculate_total_pages(total, pagination.page_size),
            )
        )

    @router.get(
        "/{id}",
        response_model=ApiResponse[ReadSchema],
        summary=f"Xem chi tiết {label.lower()} (riêng tư nếu là chủ tin / ADMIN)",
        description="Không bắt buộc đăng nhập; chủ tin / ADMIN thấy thêm thông tin riêng tư.",
    )
    async def get_report(id: ReportId, user: OptionalUser, service: Service):
        """API GET {prefix}/{id}: xem chi tiết tin; chủ tin/ADMIN thấy thêm thông tin riêng tư.

        \f
        Input:
            id (UUID): ID tin.
            user (User | None): Người xem.
            service (ReportService): Service loại tin được inject.
        Output:
            ApiResponse[private_schema | public_schema]: Chi tiết tin.
        """
        return ApiResponse(data=to_read(user, await service.get(id)))

    @router.patch(
        "/{id}",
        response_model=ApiResponse[private_schema],
        summary=f"Sửa {label.lower()} (chủ tin, khi tin còn OPEN)",
        description="Chỉ sửa các trường được gửi, sau đó tự động tính lại ghép cặp (match).",
    )
    async def update_report(
        id: ReportId,
        data: Annotated[patch_schema, Body(examples=[patch_example])],
        user: CurrentUser,
        service: Service,
        matching: Matching,
    ):
        """API PATCH {prefix}/{id}: chủ tin sửa tin còn OPEN, sau đó tính lại ghép cặp.

        \f
        Input:
            id (UUID): ID tin.
            data (patch_schema): Các trường cần sửa.
            user (User): Người dùng đang đăng nhập.
            service (ReportService): Service loại tin được inject.
            matching (MatchingService): Service ghép cặp được inject.
        Output:
            ApiResponse[private_schema]: Tin sau khi cập nhật.
        """
        report = await service.update(id, data, user)
        await matching.recalculate(side, report.id, user)
        return ApiResponse(
            message=f"Cập nhật {label.lower()} thành công",
            data=private_schema.model_validate(report),
        )

    @router.post(
        "/{id}/close",
        response_model=ApiResponse[private_schema],
        summary=f"Đóng {label.lower()} (chủ tin hoặc ADMIN)",
        description="Chỉ đóng được tin còn OPEN.",
    )
    async def close_report(
        id: Annotated[UUID, Path(json_schema_extra={"example": close_id_example})],
        user: CurrentUser,
        service: Service,
    ):
        """API POST {prefix}/{id}/close: chủ tin hoặc ADMIN đóng tin còn OPEN.

        \f
        Input:
            id (UUID): ID tin.
            user (User): Người dùng đang đăng nhập.
            service (ReportService): Service loại tin được inject.
        Output:
            ApiResponse[private_schema]: Tin ở trạng thái CLOSED.
        """
        report = await service.close(id, user)  # chỉ chủ tin / ADMIN tới được đây
        return ApiResponse(
            message=f"Đóng {label.lower()} thành công",
            data=private_schema.model_validate(report),
        )

    return router


lost_reports_router = build_report_router(
    prefix="/lost-reports",
    side="lost",
    tag="Lost Reports",
    service_cls=LostReportService,
    create_schema=LostReportCreate,
    patch_schema=LostReportPatch,
    public_schema=LostReportPublic,
    private_schema=LostReportPrivate,
    status_enum=LostReportStatus,
    create_example=examples.LOST_CREATE,
    patch_example=examples.LOST_PATCH,
    id_example=examples.LOST_ID,
    close_id_example=examples.OTHER_LOST_ID,
)

found_reports_router = build_report_router(
    prefix="/found-reports",
    side="found",
    tag="Found Reports",
    service_cls=FoundReportService,
    create_schema=FoundReportCreate,
    patch_schema=FoundReportPatch,
    public_schema=FoundReportPublic,
    private_schema=FoundReportPrivate,
    status_enum=FoundReportStatus,
    create_example=examples.FOUND_CREATE,
    patch_example=examples.FOUND_PATCH,
    id_example=examples.FOUND_ID,
    close_id_example=examples.OTHER_FOUND_ID,
)
