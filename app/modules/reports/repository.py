"""Reports Data Access Repository."""
from abc import ABC, abstractmethod
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import InstrumentedAttribute

from app.db.models import FoundReport, LostReport
from app.shared.enums import SortOrder
from app.shared.repository import BaseRepository

Report = LostReport | FoundReport


class ReportRepository(BaseRepository[Report], ABC):
    """Repository trừu tượng dùng chung cho lost_reports và found_reports."""

    @abstractmethod
    def _time_column(self) -> InstrumentedAttribute:
        """Cột thời gian dùng để sắp xếp (lost_at / found_at).

        Input:
            Không có.
        Output:
            InstrumentedAttribute: Cột của model.
        """

    async def list_reports(
        self,
        status: str | None = None,
        category_id: UUID | None = None,
        location_id: UUID | None = None,
        user_id: UUID | None = None,
        order: SortOrder = SortOrder.DESC,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Report], int]:
        """Lọc danh sách tin theo trạng thái, danh mục, địa điểm, chủ tin; sắp xếp theo thời điểm mất/nhặt.

        Input:
            status (str | None): Lọc theo trạng thái.
            category_id (UUID | None): Lọc theo danh mục.
            location_id (UUID | None): Lọc theo địa điểm.
            user_id (UUID | None): Lọc theo chủ tin.
            order (SortOrder): Chiều sắp xếp theo cột thời gian.
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
        Output:
            tuple[list[Report], int]: (danh sách tin của trang, tổng số khớp bộ lọc).
        """
        filters = []
        if status is not None:
            filters.append(self.model.status == status)
        if category_id is not None:
            filters.append(self.model.category_id == category_id)
        if location_id is not None:
            filters.append(self.model.location_id == location_id)
        if user_id is not None:
            filters.append(self.model.user_id == user_id)

        count_stmt = select(func.count()).select_from(self.model).where(*filters)
        total = (await self._db.execute(count_stmt)).scalar_one()

        stmt = (
            select(self.model)
            .where(*filters)
            .order_by(
                self._time_column().desc() if order == SortOrder.DESC else self._time_column().asc(),
                self.model.id,
            )
            .offset(offset)
            .limit(limit)
        )
        items = list((await self._db.execute(stmt)).scalars().all())
        return items, total


class LostReportRepository(ReportRepository):
    """Repository truy cập bảng lost_reports."""

    def _get_model(self) -> type[LostReport]:
        """Repository quản lý model LostReport.

        Input:
            Không có.
        Output:
            type[LostReport]: Lớp model.
        """
        return LostReport

    def _time_column(self) -> InstrumentedAttribute:
        """Sắp xếp theo thời điểm mất.

        Input:
            Không có.
        Output:
            InstrumentedAttribute: Cột của model.
        """
        return LostReport.lost_at


class FoundReportRepository(ReportRepository):
    """Repository truy cập bảng found_reports."""

    def _get_model(self) -> type[FoundReport]:
        """Repository quản lý model FoundReport.

        Input:
            Không có.
        Output:
            type[FoundReport]: Lớp model.
        """
        return FoundReport

    def _time_column(self) -> InstrumentedAttribute:
        """Sắp xếp theo thời điểm nhặt.

        Input:
            Không có.
        Output:
            InstrumentedAttribute: Cột của model.
        """
        return FoundReport.found_at
