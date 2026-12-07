"""Handover Business Logic Service."""
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.db.models import HandoverRecord, User
from app.modules.claims.service import ClaimService
from app.modules.handovers.schemas import HandoverCreate, HandoverRead
from app.shared.enums import ClaimStatus, HandoverMethod
from app.shared.repository import BaseRepository
from app.shared.service import BaseService
from app.shared.utils import handle_unique_violation


class HandoverService(BaseService):
    def __init__(self, db: AsyncSession):
        super().__init__(db)
        self.claim_service = ClaimService(db)
        self.handovers = BaseRepository(db, HandoverRecord)

    async def create(self, data: HandoverCreate, admin: User) -> HandoverRead:
        """Một transaction (get_db rollback nếu lỗi): biên bản + claim + 2 tin + hủy claim khác."""
        claim, found, lost = await self.claim_service.lock_for_decision(
            data.claim_id, admin, {ClaimStatus.APPROVED}
        )
        # IN_PERSON: ADMIN không có mặt, nên cần chính hai bên xác nhận trong ứng dụng.
        # ADMIN_ASSISTED: ADMIN chứng kiến trực tiếp, không bắt buộc.
        if data.method == HandoverMethod.IN_PERSON and not (
            claim.claimant_handover_confirmed_at and claim.finder_handover_confirmed_at
        ):
            raise ConflictError("Hai bên chưa cùng xác nhận đã giao nhận")
        async with handle_unique_violation("Tin này đã được bàn giao"):
            record = await self.handovers.create(
                HandoverRecord(
                    claim_id=claim.id,
                    verified_by=admin.id,
                    method=data.method,
                    confirmation_note=data.confirmation_note,
                )
            )
            await self.claim_service.complete(claim, found, lost, admin)
            await self.db.flush()
        await self.db.refresh(record)
        return HandoverRead.model_validate(record)
