"""Admin Pydantic Schemas."""
from datetime import datetime
from uuid import UUID

from pydantic import Field, computed_field

from app.modules.matching.engine.scorer import get_match_level
from app.shared.enums import (
    ClaimStatus,
    FoundReportStatus,
    LostReportStatus,
    MatchLevel,
)
from app.shared.schemas import BaseSchema


class StatsRead(BaseSchema):
    """Số lượng theo trạng thái; trạng thái không có bản ghi vẫn trả 0."""

    lost: dict[LostReportStatus, int]
    found: dict[FoundReportStatus, int]
    claims: dict[ClaimStatus, int]
    high_matches: int = Field(description="Số match có điểm ≥ ngưỡng HIGH")
    handovers: int


class AdminMatchRead(BaseSchema):
    """Schema trả về một match trong trang quản trị: ID hai tin, điểm, thời điểm tính
    và mức độ khớp (tính từ điểm).
    """
    id: UUID
    lost_report_id: UUID
    found_report_id: UUID
    score: float
    calculated_at: datetime

    @computed_field(description="Mức độ khớp suy ra từ điểm: HIGH, MEDIUM hoặc LOW")
    @property
    def level(self) -> MatchLevel:
        """Suy ra mức độ khớp từ điểm số của match.

        Input:
            Không có (dùng self.score).
        Output:
            MatchLevel: HIGH, MEDIUM hoặc LOW theo ngưỡng của bộ chấm điểm.
        """
        return get_match_level(self.score)
