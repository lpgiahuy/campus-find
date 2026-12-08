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
    """Service nghiệp vụ bàn giao: lập biên bản và hoàn tất claim trong cùng một transaction."""
    def __init__(self, db: AsyncSession):
        """Khởi tạo service với ClaimService và repository biên bản bàn giao.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self.claim_service = ClaimService(db)
        self.handovers = BaseRepository(db, HandoverRecord)

    async def create(self, data: HandoverCreate, admin: User) -> HandoverRead:
        """Lập biên bản bàn giao cho claim APPROVED trong một transaction.

        Gồm: tạo biên bản, chuyển claim sang COMPLETED, cập nhật trạng thái hai tin
        và hủy các claim khác của tin nhặt (get_db rollback nếu có lỗi).
        Hình thức IN_PERSON yêu cầu cả hai bên đã xác nhận giao nhận trong ứng dụng.

        Input:
            data (HandoverCreate): Dữ liệu biên bản.
            admin (User): ADMIN lập biên bản.
        Output:
            HandoverRead: Biên bản bàn giao vừa tạo.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: ADMIN là một bên của claim.
            ConflictError: Claim không ở trạng thái APPROVED, hai bên chưa cùng xác nhận,
                hoặc tin đã được bàn giao.
        """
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
