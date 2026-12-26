"""Hai phía của một match: nhìn từ tin mất hoặc từ tin nhặt."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Literal

from sqlalchemy.orm import InstrumentedAttribute

from app.db.models import FoundReport, LostReport, Match
from app.modules.reports.repository import Report
from app.modules.reports.schemas import FoundReportPublic, LostReportPublic
from app.modules.reports.service import (
    FoundReportService,
    LostReportService,
    ReportService,
)
from app.shared.enums import FoundReportStatus, LostReportStatus

Side = Literal["lost", "found"]


class MatchSide(ABC):
    """Lớp trừu tượng mô tả bảng matches nhìn từ một phía.

    Repository và service chỉ dùng giao diện này, không cần rẽ nhánh mất / nhặt.
    """

    def __init__(
        self,
        *,
        name: Side,
        source_model: type[Report],
        source_open: str,
        source_col: InstrumentedAttribute,
        other_model: type[Report],
        other_open: str,
        other_col: InstrumentedAttribute,
        other_time_col: InstrumentedAttribute,
        other_schema: type[LostReportPublic | FoundReportPublic],
        report_service_class: type[ReportService],
    ):
        """Khởi tạo thông tin của một phía; lớp con truyền giá trị qua super().__init__().

        Input:
            name (Side): Tên phía, cũng là tiền tố cột trong bảng matches ("lost" / "found").
            source_model (type[Report]): Model của tin nguồn.
            source_open (str): Trạng thái mở của tin nguồn.
            source_col (InstrumentedAttribute): Cột trỏ tới tin nguồn.
            other_model (type[Report]): Model của tin bên kia.
            other_open (str): Trạng thái mở của tin bên kia.
            other_col (InstrumentedAttribute): Cột trỏ tới tin bên kia.
            other_time_col (InstrumentedAttribute): Cột thời gian của tin bên kia.
            other_schema (type[LostReportPublic | FoundReportPublic]): Schema công khai của tin bên kia.
            report_service_class (type[ReportService]): Service quản lý tin nguồn.
        Output:
            None.
        """
        self.name = name
        self.source_model = source_model
        self.source_open = source_open
        self.source_col = source_col
        self.other_model = other_model
        self.other_open = other_open
        self.other_col = other_col
        self.other_time_col = other_time_col
        self.other_schema = other_schema
        self.report_service_class = report_service_class

    @abstractmethod
    def source_time(self, source: Report) -> datetime:
        """Lấy thời điểm mất / nhặt của tin nguồn.

        Input:
            source (Report): Tin nguồn.
        Output:
            datetime: Thời điểm của tin.
        """

    @abstractmethod
    def as_pair(self, source: Report, other: Report) -> tuple[LostReport, FoundReport]:
        """Xếp tin nguồn và tin bên kia theo thứ tự cố định.

        Input:
            source (Report): Tin nguồn.
            other (Report): Tin bên kia.
        Output:
            tuple[LostReport, FoundReport]: (tin mất, tin nhặt).
        """

    @property
    def notified_col(self) -> InstrumentedAttribute:
        """Cột mốc thông báo của phía này.

        Input:
            Không có.
        Output:
            InstrumentedAttribute: Cột của bảng matches.
        """
        return getattr(Match, f"{self.name}_notified_at")

    @property
    def seen_col(self) -> InstrumentedAttribute:
        """Cột mốc đã xem của phía này.

        Input:
            Không có.
        Output:
            InstrumentedAttribute: Cột của bảng matches.
        """
        return getattr(Match, f"{self.name}_seen_at")


class LostSide(MatchSide):
    """Nhìn từ phía tin mất: tin nguồn là tin mất, bên kia là tin nhặt."""

    def __init__(self):
        """Khởi tạo phía tin mất.

        Input:
            Không có.
        Output:
            None.
        """
        super().__init__(
            name="lost",
            source_model=LostReport,
            source_open=LostReportStatus.OPEN,
            source_col=Match.lost_report_id,
            other_model=FoundReport,
            other_open=FoundReportStatus.OPEN,
            other_col=Match.found_report_id,
            other_time_col=FoundReport.found_at,
            other_schema=FoundReportPublic,
            report_service_class=LostReportService,
        )

    def source_time(self, source: LostReport) -> datetime:
        """Thời điểm mất của tin nguồn.

        Input:
            source (LostReport): Tin nguồn.
        Output:
            datetime: Thời điểm của tin.
        """
        return source.lost_at

    def as_pair(self, source: LostReport, other: FoundReport) -> tuple[LostReport, FoundReport]:
        """Xếp cặp theo thứ tự (tin mất, tin nhặt).

        Input:
            source (LostReport): Tin nguồn.
            other (FoundReport): Tin bên kia.
        Output:
            tuple[LostReport, FoundReport]: (tin mất, tin nhặt).
        """
        return source, other


class FoundSide(MatchSide):
    """Nhìn từ phía tin nhặt: tin nguồn là tin nhặt, bên kia là tin mất."""

    def __init__(self):
        """Khởi tạo phía tin nhặt.

        Input:
            Không có.
        Output:
            None.
        """
        super().__init__(
            name="found",
            source_model=FoundReport,
            source_open=FoundReportStatus.OPEN,
            source_col=Match.found_report_id,
            other_model=LostReport,
            other_open=LostReportStatus.OPEN,
            other_col=Match.lost_report_id,
            other_time_col=LostReport.lost_at,
            other_schema=LostReportPublic,
            report_service_class=FoundReportService,
        )

    def source_time(self, source: FoundReport) -> datetime:
        """Thời điểm nhặt của tin nguồn.

        Input:
            source (FoundReport): Tin nguồn.
        Output:
            datetime: Thời điểm của tin.
        """
        return source.found_at

    def as_pair(self, source: FoundReport, other: LostReport) -> tuple[LostReport, FoundReport]:
        """Xếp cặp theo thứ tự (tin mất, tin nhặt).

        Input:
            source (FoundReport): Tin nguồn.
            other (LostReport): Tin bên kia.
        Output:
            tuple[LostReport, FoundReport]: (tin mất, tin nhặt).
        """
        return other, source


SIDES: dict[Side, MatchSide] = {side.name: side for side in (LostSide(), FoundSide())}
