"""Reports Business Logic Service."""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BusinessLogicError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from app.db.models import FoundReport, LostReport, User
from app.modules.catalog.repository import CategoryRepository, LocationRepository
from app.modules.reports.repository import Report, ReportRepository
from app.shared.enums import FoundReportStatus, LostReportStatus, SortOrder, UserRole
from app.shared.schemas import BaseSchema
from app.shared.service import BaseService


def is_owner_or_admin(user: User | None, report: Report) -> bool:
    """Kiểm tra người dùng là chủ tin hoặc ADMIN (được xem thông tin riêng tư và đóng tin).

    Input:
        user (User | None): Người dùng (None nếu chưa đăng nhập).
        report (Report): Tin mất hoặc tin nhặt.
    Output:
        bool: True nếu là chủ tin hoặc ADMIN.
    """
    return user is not None and (
        user.role == UserRole.ADMIN or user.id == report.user_id
    )


class ReportService(BaseService):
    """Logic dùng chung cho tin mất / tin nhặt; lớp con chỉ khai báo model."""

    model: type[Report]
    status_enum: type[LostReportStatus | FoundReportStatus]
    time_field: str
    label: str

    def __init__(self, db: AsyncSession):
        """Khởi tạo service với repository tin, danh mục và địa điểm.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self.reports = ReportRepository(db, self.model, self.time_field)
        self.categories = CategoryRepository(db)
        self.locations = LocationRepository(db)

    async def create(self, data: BaseSchema, user: User) -> Report:
        """Tạo tin mới ở trạng thái OPEN cho người dùng hiện tại.

        Input:
            data (BaseSchema): Schema tạo tin đã validate.
            user (User): Người đăng tin.
        Output:
            Report: Tin vừa tạo.
        Raises:
            BusinessLogicError: Danh mục hoặc địa điểm không tồn tại/đã ngừng sử dụng.
        """
        await self._ensure_active_catalog(data.category_id, data.location_id)
        report = self.model(**data.model_dump(), user_id=user.id)
        await self.reports.create(report)
        await self.db.refresh(report)
        return report

    async def list(
        self,
        user: User | None,
        mine: bool = False,
        status: str | None = None,
        category_id: UUID | None = None,
        location_id: UUID | None = None,
        order: SortOrder = SortOrder.DESC,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Report], int]:
        """Lấy danh sách tin có lọc; mặc định chỉ tin OPEN, "tin của tôi" thì mọi trạng thái.

        Input:
            user (User | None): Người xem.
            mine (bool): Chỉ lấy tin của người xem.
            status (str | None): Lọc theo trạng thái.
            category_id (UUID | None): Lọc theo danh mục.
            location_id (UUID | None): Lọc theo địa điểm.
            order (SortOrder): Chiều sắp xếp theo thời điểm mất/nhặt.
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
        Output:
            tuple[list[Report], int]: (danh sách tin, tổng số khớp bộ lọc).
        Raises:
            UnauthorizedError: mine=True nhưng chưa đăng nhập.
        """
        if mine and user is None:
            raise UnauthorizedError()
        # Mặc định chỉ tin OPEN; "tin của tôi" thì mọi trạng thái nếu không lọc status.
        if status is None and not mine:
            status = self.status_enum.OPEN
        return await self.reports.list_reports(
            status=status,
            category_id=category_id,
            location_id=location_id,
            user_id=user.id if mine else None,
            order=order,
            offset=offset,
            limit=limit,
        )

    async def get(self, report_id: UUID, for_update: bool = False) -> Report:
        """Lấy tin theo ID, có thể khóa dòng để cập nhật.

        Input:
            report_id (UUID): ID tin.
            for_update (bool): True để khóa dòng (SELECT ... FOR UPDATE).
        Output:
            Report: Tin tìm thấy.
        Raises:
            NotFoundError: Tin không tồn tại.
        """
        if for_update:
            report = await self.reports.get_for_update(report_id)
        else:
            report = await self.reports.get_by_id(report_id)
        if report is None:
            raise NotFoundError(f"{self.label} không tồn tại")
        return report

    async def update(self, report_id: UUID, data: BaseSchema, user: User) -> Report:
        """Chủ tin sửa tin còn OPEN; chỉ kiểm tra danh mục/địa điểm khi đổi sang giá trị mới.

        Input:
            report_id (UUID): ID tin.
            data (BaseSchema): Schema sửa tin (chỉ các trường được gửi).
            user (User): Người dùng đang thao tác.
        Output:
            Report: Tin sau khi cập nhật.
        Raises:
            NotFoundError: Tin không tồn tại.
            ForbiddenError: Không phải chủ tin.
            ConflictError: Tin không còn OPEN.
            BusinessLogicError: Danh mục/địa điểm mới không hợp lệ.
        """
        report = await self.get(report_id, for_update=True)
        if report.user_id != user.id:
            raise ForbiddenError(f"Chỉ chủ tin được sửa {self.label.lower()}")
        self.ensure_open(report)
        changes = data.model_dump(exclude_unset=True)
        # Chỉ kiểm tra khi đổi sang giá trị mới: giữ nguyên danh mục đã ngừng dùng vẫn sửa được.
        await self._ensure_active_catalog(
            self._new_value_if_changed(report, changes, "category_id"),
            self._new_value_if_changed(report, changes, "location_id"),
        )
        for field, value in changes.items():
            setattr(report, field, value)
        await self.db.flush()
        await self.db.refresh(report)  # lấy updated_at mới do trigger DB đặt
        return report

    async def close(self, report_id: UUID, user: User) -> Report:
        """Chủ tin hoặc ADMIN đóng tin còn OPEN.

        Input:
            report_id (UUID): ID tin.
            user (User): Người dùng đang thao tác.
        Output:
            Report: Tin ở trạng thái CLOSED.
        Raises:
            NotFoundError: Tin không tồn tại.
            ForbiddenError: Không phải chủ tin hoặc ADMIN.
            ConflictError: Tin không còn OPEN.
        """
        report = await self.get(report_id, for_update=True)
        if not is_owner_or_admin(user, report):
            raise ForbiddenError()
        self.ensure_open(report)
        report.status = self.status_enum.CLOSED
        await self.db.flush()
        await self.db.refresh(report)
        return report

    @staticmethod
    def _new_value_if_changed(
        report: Report, changes: dict, field: str
    ) -> UUID | None:
        """Lấy giá trị mới của một trường nếu nó khác giá trị hiện tại.

        Input:
            report (Report): Tin hiện tại.
            changes (dict): Các thay đổi được gửi lên.
            field (str): Tên trường cần xét.
        Output:
            UUID | None: Giá trị mới nếu có thay đổi, ngược lại None.
        """
        value = changes.get(field)
        return value if value != getattr(report, field) else None

    def ensure_open(self, report: Report) -> None:
        """Kiểm tra tin còn ở trạng thái OPEN.

        Input:
            report (Report): Tin cần kiểm tra.
        Output:
            None.
        Raises:
            ConflictError: Tin không còn OPEN.
        """
        if report.status != self.status_enum.OPEN:
            raise ConflictError(f"{self.label} không còn mở, không thể thay đổi")

    async def _ensure_active_catalog(
        self, category_id: UUID | None, location_id: UUID | None
    ) -> None:
        """Kiểm tra danh mục và địa điểm tồn tại và còn hoạt động (bỏ qua giá trị None).

        Input:
            category_id (UUID | None): ID danh mục cần kiểm tra.
            location_id (UUID | None): ID địa điểm cần kiểm tra.
        Output:
            None.
        Raises:
            BusinessLogicError: Danh mục hoặc địa điểm không tồn tại/đã ngừng sử dụng.
        """
        if category_id is not None:
            category = await self.categories.get_by_id(category_id)
            if category is None or not category.is_active:
                raise BusinessLogicError("Danh mục không tồn tại hoặc đã ngừng sử dụng")
        if location_id is not None:
            location = await self.locations.get_by_id(location_id)
            if location is None or not location.is_active:
                raise BusinessLogicError("Địa điểm không tồn tại hoặc đã ngừng sử dụng")


class LostReportService(ReportService):
    """Service nghiệp vụ tin mất đồ: cấu hình ReportService cho model LostReport (cột lost_at)."""
    model = LostReport
    status_enum = LostReportStatus
    time_field = "lost_at"
    label = "Tin mất đồ"


class FoundReportService(ReportService):
    """Service nghiệp vụ tin nhặt được đồ: cấu hình ReportService cho model FoundReport (cột found_at)."""
    model = FoundReport
    status_enum = FoundReportStatus
    time_field = "found_at"
    label = "Tin nhặt được đồ"
