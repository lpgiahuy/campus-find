"""Admin Statistics & Lookup Service."""
from enum import StrEnum
from typing import Literal
from uuid import UUID

from sqlalchemy import Select, func, select

from app.db.models import Claim, FoundReport, HandoverRecord, LostReport, Match
from app.modules.admin.schemas import AdminMatchRead, StatsRead
from app.modules.handovers.schemas import HandoverRead
from app.modules.matching.engine.scorer import THRESHOLD_HIGH, THRESHOLD_MEDIUM
from app.shared.enums import (
    ClaimStatus,
    FoundReportStatus,
    HandoverMethod,
    LostReportStatus,
    MatchLevel,
    SortOrder,
)
from app.shared.schemas import PaginatedData, PaginationParams
from app.shared.service import BaseService
from app.shared.utils import calculate_total_pages

MatchSort = Literal["score", "calculated_at"]


class AdminService(BaseService):
    """Service nghiệp vụ cho trang quản trị: thống kê tổng quan và tra cứu match,
    biên bản bàn giao có lọc, sắp xếp, phân trang.
    """
    async def stats(self) -> StatsRead:
        """Tổng hợp số liệu thống kê toàn hệ thống.

        Input:
            Không có.
        Output:
            StatsRead: Số tin mất/nhặt/claim theo từng trạng thái (trạng thái trống trả 0),
            số match đạt ngưỡng HIGH và tổng số biên bản bàn giao.
        """
        high = select(func.count()).select_from(Match).where(Match.score >= THRESHOLD_HIGH)
        handovers = select(func.count()).select_from(HandoverRecord)
        # Các enum trạng thái (LostReportStatus, FoundReportStatus, ClaimStatus) được định nghĩa ở app/shared/enums.py; mỗi enum đi cùng model của bảng tương ứng.
        # Ví dụ object StatsRead trả về (số liệu minh họa):
        # {
        #     "lost": {"OPEN": 12, "RESOLVED": 5, "CLOSED": 2},
        #     "found": {"OPEN": 8, "RETURNED": 4, "CLOSED": 0},
        #     "claims": {"PENDING": 3, "UNDER_REVIEW": 1, "APPROVED": 2, "REJECTED": 1, "WITHDRAWN": 0, "CANCELLED": 0, "COMPLETED": 4},
        #     "high_matches": 6,   # số match có score >= THRESHOLD_HIGH
        #     "handovers": 4,      # tổng số biên bản bàn giao
        # }
        return StatsRead(
            lost=await self.__count_by_status(LostReport, LostReportStatus),
            found=await self.__count_by_status(FoundReport, FoundReportStatus),
            claims=await self.__count_by_status(Claim, ClaimStatus),
            high_matches=(await self._db.execute(high)).scalar_one(),
            handovers=(await self._db.execute(handovers)).scalar_one(),
        )

    async def list_matches(
        self,
        pagination: PaginationParams,
        level: MatchLevel | None,
        sort: MatchSort,
        order: SortOrder,
    ) -> PaginatedData[AdminMatchRead]:
        """Lấy danh sách match có lọc theo mức và sắp xếp.

        Input:
            pagination (PaginationParams): Tham số phân trang.
            level (MatchLevel | None): Mức cần lọc; None để lấy tất cả.
            sort (MatchSort): Cột sắp xếp, "score" hoặc "calculated_at".
            order (SortOrder): Chiều sắp xếp.
        Output:
            PaginatedData[AdminMatchRead]: Trang kết quả kèm tổng số và số trang.
        """
        stmt = select(Match)
        if level == MatchLevel.HIGH:
            stmt = stmt.where(Match.score >= THRESHOLD_HIGH)
        elif level == MatchLevel.MEDIUM:
            stmt = stmt.where(Match.score >= THRESHOLD_MEDIUM, Match.score < THRESHOLD_HIGH)
        elif level == MatchLevel.LOW:
            stmt = stmt.where(Match.score < THRESHOLD_MEDIUM)
        column = Match.score if sort == "score" else Match.calculated_at
        # Ví dụ object PaginatedData[AdminMatchRead] trả về (số liệu minh họa):
        # {
        #     "items": [
        #         {
        #             "id": "a1f3c2d4-0000-0000-0000-000000000001",
        #             "lost_report_id": "b2e4d3c5-0000-0000-0000-000000000002",
        #             "found_report_id": "c3d5e4f6-0000-0000-0000-000000000003",
        #             "score": 86.5,
        #             "calculated_at": "2026-12-20T09:30:00Z",
        #             "level": "HIGH",   # tính từ score: >= 80 HIGH, >= 60 MEDIUM, còn lại LOW
        #         },
        #     ],
        #     "total": 23,        # tổng số match khớp bộ lọc, không chỉ trong trang này
        #     "page": 1,
        #     "page_size": 10,
        #     "total_pages": 3,   # 23 bản ghi, mỗi trang 10
        # }
        return await self.__paginate(stmt, Match, column, order, pagination, AdminMatchRead)

    async def list_handovers(
        self,
        pagination: PaginationParams,
        method: HandoverMethod | None,
        verified_by: UUID | None,
        order: SortOrder,
    ) -> PaginatedData[HandoverRead]:
        """Lấy danh sách biên bản bàn giao có lọc theo hình thức và người xác nhận.

        Input:
            pagination (PaginationParams): Tham số phân trang.
            method (HandoverMethod | None): Hình thức bàn giao cần lọc.
            verified_by (UUID | None): ID ADMIN xác nhận cần lọc.
            order (SortOrder): Chiều sắp xếp theo thời điểm bàn giao.
        Output:
            PaginatedData[HandoverRead]: Trang kết quả kèm tổng số và số trang.
        """
        stmt = select(HandoverRecord)
        if method is not None:
            stmt = stmt.where(HandoverRecord.method == method)
        if verified_by is not None:
            stmt = stmt.where(HandoverRecord.verified_by == verified_by)
        # Ví dụ object PaginatedData[HandoverRead] trả về (số liệu minh họa):
        # {
        #     "items": [
        #         {
        #             "id": "d4e6f5a7-0000-0000-0000-000000000001",
        #             "claim_id": "e5f7a6b8-0000-0000-0000-000000000002",
        #             "verified_by": "f6a8b7c9-0000-0000-0000-000000000003",
        #             "handed_over_at": "2026-12-20T09:30:00Z",
        #             "method": "IN_PERSON",            # hoặc "ADMIN_ASSISTED"
        #             "confirmation_note": "Đã đối chiếu thẻ sinh viên",  # có thể là null
        #             "created_at": "2026-12-20T09:35:00Z",
        #         },
        #     ],
        #     "total": 4,         # tổng số biên bản khớp bộ lọc
        #     "page": 1,
        #     "page_size": 10,
        #     "total_pages": 1,
        # }
        return await self.__paginate(
            stmt, HandoverRecord, HandoverRecord.handed_over_at, order, pagination, HandoverRead
        )

    async def __count_by_status(self, model, statuses: type[StrEnum]) -> dict:
        """Đếm số bản ghi theo từng trạng thái của một bảng.

        Input:
            model: Lớp model SQLAlchemy có cột status.
            statuses (type[StrEnum]): Enum liệt kê đầy đủ các trạng thái.
        Output:
            dict: Ánh xạ trạng thái -> số lượng, trạng thái không có bản ghi là 0.
        """
        rows = await self._db.execute(select(model.status, func.count()).group_by(model.status))
        counts = dict(rows.all())
        return {s: counts.get(s, 0) for s in statuses}

    async def __paginate(
        self,
        stmt: Select,
        model,
        column,
        order: SortOrder,
        pagination: PaginationParams,
        schema,
    ) -> PaginatedData:
        """Thực thi truy vấn có đếm tổng, sắp xếp, phân trang và chuyển kết quả sang schema.

        Input:
            stmt (Select): Câu truy vấn đã áp bộ lọc.
            model: Lớp model, dùng cột id để sắp xếp phụ cho ổn định.
            column: Cột sắp xếp chính.
            order (SortOrder): Chiều sắp xếp.
            pagination (PaginationParams): Tham số phân trang.
            schema: Lớp Pydantic dùng để validate từng bản ghi.
        Output:
            PaginatedData: Danh sách item của trang cùng total, page, page_size, total_pages.
        """
        total = (
            await self._db.execute(select(func.count()).select_from(stmt.subquery()))
        ).scalar_one()
        ordered = column.desc() if order == SortOrder.DESC else column.asc()
        rows = await self._db.execute(
            stmt.order_by(ordered, model.id).offset(pagination.offset).limit(pagination.page_size)
        )
        return PaginatedData(
            # chưa scalars(): mỗi người nằm trong một hộp ( ,) [ (An,), (Bình,), (Chi,) ] , # có scalars():  lấy người ra khỏi hộp [ An, Bình, Chi ]  
            items=[schema.model_validate(r) for r in rows.scalars()],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=calculate_total_pages(total, pagination.page_size),
        )
