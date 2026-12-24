"""Handovers Data Access Repository."""
from app.db.models import HandoverRecord
from app.shared.repository import BaseRepository


class HandoverRepository(BaseRepository[HandoverRecord]):
    """Repository truy cập bảng handover_records."""

    def _get_model(self) -> type[HandoverRecord]:
        """Repository quản lý model HandoverRecord.

        Input:
            Không có.
        Output:
            type[HandoverRecord]: Lớp model.
        """
        return HandoverRecord
