"""Reports Business Logic Service."""
from abc import ABC, abstractmethod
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
from app.modules.claims.repository import ClaimRepository
from app.modules.reports.repository import (
    FoundReportRepository,
    LostReportRepository,
    Report,
    ReportRepository,
)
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


class ReportService(BaseService, ABC):
    """Logic dùng chung cho tin mất / tin nhặt; lớp con bắt buộc override các phương thức trừu tượng."""

    @abstractmethod
    def _get_model(self) -> type[Report]:
        """Model của loại tin.

        Input:
            Không có.
        Output:
            type[Report]: Lớp model.
        """

    @abstractmethod
    def _create_repository(self, db: AsyncSession) -> ReportRepository:
        """Tạo repository của loại tin.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            ReportRepository: Repository của loại tin.
        """

    @abstractmethod
    def _get_status_enum(self) -> type[LostReportStatus | FoundReportStatus]:
        """Enum trạng thái của loại tin.

        Input:
            Không có.
        Output:
            type[LostReportStatus | FoundReportStatus]: Lớp enum trạng thái.
        """

    @classmethod
    @abstractmethod
    def get_label(cls) -> str:
        """Tên loại tin, dùng trong thông báo và tài liệu API (gọi được từ lớp).

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """

    def __init__(self, db: AsyncSession):
        """Khởi tạo service với repository tin, danh mục và địa điểm.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self._model = self._get_model()
        self._status_enum = self._get_status_enum()
        self._reports = self._create_repository(db)
        self._categories = CategoryRepository(db)
        self._locations = LocationRepository(db)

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
        await self.__ensure_active_catalog(data.category_id, data.location_id)
        report = self._model(**data.model_dump(), user_id=user.id)
        await self._reports.create(report)
        await self._db.refresh(report)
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
            status = self._status_enum.OPEN
        return await self._reports.list_reports(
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
            for_update (bool): True để khóa dòng (SELECT ... FOR NO KEY UPDATE).
        Output:
            Report: Tin tìm thấy.
        Raises:
            NotFoundError: Tin không tồn tại.
        """
        if for_update:
            report = await self._reports.get_for_update(report_id)
        else:
            report = await self._reports.get_by_id(report_id)
        if report is None:
            raise NotFoundError(f"{self.get_label()} không tồn tại")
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
            raise ForbiddenError(f"Chỉ chủ tin được sửa {self.get_label().lower()}")
        self.ensure_open(report)
        changes = data.model_dump(exclude_unset=True)
        # Chỉ kiểm tra khi đổi sang giá trị mới: giữ nguyên danh mục đã ngừng dùng vẫn sửa được.
        await self.__ensure_active_catalog(
            self.__new_value_if_changed(report, changes, "category_id"),
            self.__new_value_if_changed(report, changes, "location_id"),
        )
        for field, value in changes.items():
            setattr(report, field, value)
        await self._save(report)  # lấy updated_at mới do trigger DB đặt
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
            ConflictError: Tin không còn OPEN, hoặc tin nhặt đang có claim đã duyệt.
        """
        report = await self.get(report_id, for_update=True)
        if not is_owner_or_admin(user, report):
            raise ForbiddenError()
        self.ensure_open(report)
        await self._before_close(report)
        report.status = self._status_enum.CLOSED
        await self._save(report)
        return report

    async def _before_close(self, report: Report) -> None:
        """Xử lý riêng của loại tin trước khi đóng; mặc định không làm gì.

        Input:
            report (Report): Tin sắp đóng (đã khóa).
        Output:
            None.
        """

    @staticmethod
    def __new_value_if_changed(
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
        if report.status != self._status_enum.OPEN:
            raise ConflictError(f"{self.get_label()} không còn mở, không thể thay đổi")

    async def __ensure_active_catalog(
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
            category = await self._categories.get_by_id(category_id)
            if category is None or not category.is_active:
                raise BusinessLogicError("Danh mục không tồn tại hoặc đã ngừng sử dụng")
        if location_id is not None:
            location = await self._locations.get_by_id(location_id)
            if location is None or not location.is_active:
                raise BusinessLogicError("Địa điểm không tồn tại hoặc đã ngừng sử dụng")


class LostReportService(ReportService):
    """Service nghiệp vụ tin mất đồ: cấu hình ReportService với LostReportRepository."""

    def _get_model(self) -> type[LostReport]:
        """Model của loại tin.

        Input:
            Không có.
        Output:
            type[LostReport]: Lớp model.
        """
        return LostReport

    def _create_repository(self, db: AsyncSession) -> LostReportRepository:
        """Dùng LostReportRepository.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            LostReportRepository: Repository dùng chung session.
        """
        return LostReportRepository(db)

    def _get_status_enum(self) -> type[LostReportStatus]:
        """Enum trạng thái của loại tin.

        Input:
            Không có.
        Output:
            type[LostReportStatus]: Lớp enum trạng thái.
        """
        return LostReportStatus

    @classmethod
    def get_label(cls) -> str:
        """Tên loại tin.

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """
        return "Tin mất đồ"


class FoundReportService(ReportService):
    """Service nghiệp vụ tin nhặt được đồ: cấu hình ReportService với FoundReportRepository."""

    def _get_model(self) -> type[FoundReport]:
        """Model của loại tin.

        Input:
            Không có.
        Output:
            type[FoundReport]: Lớp model.
        """
        return FoundReport

    def _create_repository(self, db: AsyncSession) -> FoundReportRepository:
        """Dùng FoundReportRepository.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            FoundReportRepository: Repository dùng chung session.
        """
        return FoundReportRepository(db)

    def _get_status_enum(self) -> type[FoundReportStatus]:
        """Enum trạng thái của loại tin.

        Input:
            Không có.
        Output:
            type[FoundReportStatus]: Lớp enum trạng thái.
        """
        return FoundReportStatus

    @classmethod
    def get_label(cls) -> str:
        """Tên loại tin.

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """
        return "Tin nhặt được đồ"

    def __init__(self, db: AsyncSession):
        """Khởi tạo service tin nhặt, thêm repository claim để xử lý claim khi đóng tin.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self._claims = ClaimRepository(db)

    async def _before_close(self, report: FoundReport) -> None:
        """Không cho đóng khi có claim đã duyệt; hủy các claim đang chờ để không bị kẹt.

        Input:
            report (FoundReport): Tin nhặt sắp đóng (đã khóa, nên không thể duyệt claim cùng lúc).
        Output:
            None.
        Raises:
            ConflictError: Tin đang có claim đã duyệt.
        """
        if await self._claims.has_other_approved(report.id):
            raise ConflictError(
                "Tin đang có yêu cầu nhận đã được duyệt, hãy gỡ yêu cầu đó trước khi đóng"
            )
        await self._claims.cancel_waiting(report.id)
