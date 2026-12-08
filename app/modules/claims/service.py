"""Claims Business Logic Service."""
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BusinessLogicError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.db.models import Claim, ClaimEvidence, FoundReport, LostReport, User
from app.modules.claims.repository import ClaimDetail, ClaimRepository
from app.modules.claims.schemas import (
    MAX_EVIDENCE,
    ClaimApprove,
    ClaimCreate,
    ClaimPrivate,
    ClaimPublic,
    ClaimReject,
    HandoverDispute,
    ClaimScope,
    ContactInfo,
    EvidenceCreate,
    EvidenceRead,
)
from app.modules.reports.repository import ReportRepository
from app.modules.reports.schemas import FoundReportPublic
from app.shared.enums import (
    ClaimStatus,
    FoundReportStatus,
    LostReportStatus,
    SortOrder,
    UserRole,
)
from app.shared.service import BaseService
from app.shared.utils import handle_unique_violation

ACTIVE = {ClaimStatus.PENDING, ClaimStatus.UNDER_REVIEW}  # còn rút / thêm bằng chứng được
REJECTABLE = ACTIVE | {ClaimStatus.APPROVED}  # APPROVED → REJECTED: gỡ khi hẹn trả đồ hỏng
# Chỉ chia sẻ liên hệ sau khi ADMIN đã duyệt (đã thẩm định bằng chứng); rút / từ chối / hủy → ẩn lại.
CONSENTABLE = {ClaimStatus.APPROVED}
CONTACT_VISIBLE = {ClaimStatus.APPROVED, ClaimStatus.COMPLETED}

ClaimRead = ClaimPrivate | ClaimPublic


class ClaimService(BaseService):
    """Service nghiệp vụ yêu cầu nhận đồ (claim).

    Quản lý toàn bộ vòng đời claim: tạo, xem, thêm bằng chứng, rút, duyệt/từ chối,
    đồng ý chia sẻ liên hệ, xác nhận/rút/tranh chấp giao nhận và hoàn tất khi bàn giao.
    Kiểm tra quyền của từng bên và khóa dòng theo thứ tự cố định để tránh race condition.
    """
    def __init__(self, db: AsyncSession):
        """Khởi tạo service với repository claim, tin nhặt và tin mất.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self.claims = ClaimRepository(db)
        self.founds = ReportRepository(db, FoundReport, "found_at")
        self.losts = ReportRepository(db, LostReport, "lost_at")

    async def create(self, data: ClaimCreate, user: User) -> ClaimPrivate:
        """Tạo yêu cầu nhận đồ cho một tin nhặt đang mở.

        Input:
            data (ClaimCreate): Dữ liệu yêu cầu và bằng chứng.
            user (User): Người gửi yêu cầu.
        Output:
            ClaimPrivate: Yêu cầu vừa tạo.
        Raises:
            NotFoundError: Tin nhặt hoặc tin mất không tồn tại.
            BusinessLogicError: Claim vào tin của chính mình, hoặc tin mất không phải của mình.
            ConflictError: Tin không còn mở, hoặc đã gửi yêu cầu cho tin này.
        """
        # Khóa tin nhặt để không claim vào tin vừa được bàn giao / đóng.
        found = await self.founds.get_for_update(data.found_report_id)
        if found is None:
            raise NotFoundError("Tin nhặt được đồ không tồn tại")
        if found.user_id == user.id:
            raise BusinessLogicError("Không thể gửi yêu cầu nhận cho tin do chính bạn đăng")
        if found.status != FoundReportStatus.OPEN:
            raise ConflictError("Tin nhặt được đồ không còn mở")
        if data.lost_report_id is not None:
            lost = await self.losts.get_by_id(data.lost_report_id)
            if lost is None:
                raise NotFoundError("Tin mất đồ không tồn tại")
            if lost.user_id != user.id:
                raise BusinessLogicError("Tin mất đồ không phải của bạn")
            if lost.status != LostReportStatus.OPEN:
                raise ConflictError("Tin mất đồ không còn mở")

        # Trùng claim: chặn bởi uq_claim_claimant_found, bắt cả khi hai request chạy song song.
        async with handle_unique_violation("Bạn đã gửi yêu cầu nhận cho tin này"):
            claim = Claim(
                found_report_id=found.id,
                lost_report_id=data.lost_report_id,
                claimant_id=user.id,
                reason=data.reason,
            )
            await self.claims.create(claim)
            self.db.add_all([self._evidence(claim.id, e) for e in data.evidence])
            await self.db.flush()
        return await self._read(claim, user)

    async def list(
        self,
        user: User,
        scope: ClaimScope,
        status: ClaimStatus | None,
        offset: int,
        limit: int,
        order: SortOrder = SortOrder.DESC,
    ) -> tuple[list[ClaimRead], int]:
        """Lấy danh sách claim theo phạm vi, kèm chi tiết và ẩn dữ liệu theo quyền người xem.

        Input:
            user (User): Người dùng đang xem.
            scope (ClaimScope): Phạm vi danh sách.
            status (ClaimStatus | None): Lọc theo trạng thái.
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            order (SortOrder): Chiều sắp xếp theo ngày tạo.
        Output:
            tuple[list[ClaimPrivate | ClaimPublic], int]: (danh sách claim, tổng số).
        Raises:
            ForbiddenError: Người không phải ADMIN dùng scope ALL.
        """
        if scope == ClaimScope.ALL and user.role != UserRole.ADMIN:
            raise ForbiddenError("Chỉ ADMIN được xem toàn bộ yêu cầu")
        claims, total = await self.claims.list_for(
            user.id, scope, status, offset, limit, order
        )
        details = await self.claims.load_details(claims)
        return [self._to_read(d, user) for d in details], total

    async def get(self, claim_id: UUID, user: User) -> ClaimRead:
        """Xem chi tiết một claim (chỉ người gửi, người nhặt hoặc ADMIN).

        Input:
            claim_id (UUID): ID claim.
            user (User): Người dùng đang xem.
        Output:
            ClaimPrivate | ClaimPublic: Chi tiết theo quyền người xem.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người xem không liên quan tới claim.
        """
        claim = await self.claims.get_by_id(claim_id)
        if claim is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        [detail] = await self.claims.load_details([claim])
        if user.role != UserRole.ADMIN and user.id not in (
            detail.claimant.id,
            detail.finder.id,
        ):
            raise ForbiddenError("Bạn không có quyền xem yêu cầu này")
        return self._to_read(detail, user)

    async def add_evidence(
        self, claim_id: UUID, data: EvidenceCreate, user: User
    ) -> ClaimPrivate:
        """Người gửi thêm bằng chứng khi claim còn PENDING/UNDER_REVIEW.

        Input:
            claim_id (UUID): ID claim.
            data (EvidenceCreate): Bằng chứng mới.
            user (User): Người gửi yêu cầu.
        Output:
            ClaimPrivate: Claim sau khi thêm bằng chứng.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Không phải người gửi yêu cầu.
            ConflictError: Sai trạng thái hoặc đã đủ MAX_EVIDENCE bằng chứng.
        """
        claim = await self._lock_as_claimant(claim_id, user, ACTIVE)
        if await self.claims.count_evidence(claim.id) >= MAX_EVIDENCE:
            raise ConflictError(f"Mỗi yêu cầu chỉ có tối đa {MAX_EVIDENCE} bằng chứng")
        self.db.add(self._evidence(claim.id, data))
        return await self._read(claim, user)

    async def withdraw(self, claim_id: UUID, user: User) -> ClaimPrivate:
        """Người gửi rút yêu cầu khi còn PENDING/UNDER_REVIEW.

        Input:
            claim_id (UUID): ID claim.
            user (User): Người gửi yêu cầu.
        Output:
            ClaimPrivate: Claim ở trạng thái WITHDRAWN.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Không phải người gửi yêu cầu.
            ConflictError: Sai trạng thái.
        """
        claim = await self._lock_as_claimant(claim_id, user, ACTIVE)
        claim.status = ClaimStatus.WITHDRAWN
        return await self._read(claim, user)

    async def consent(self, claim_id: UUID, user: User) -> ClaimRead:
        """Ghi nhận một bên đồng ý chia sẻ liên hệ; đủ hai bên thì đặt contact_shared_at.

        Chỉ cho phép khi claim đã APPROVED và người gọi đã có số điện thoại.

        Input:
            claim_id (UUID): ID claim.
            user (User): Người gửi yêu cầu hoặc người nhặt.
        Output:
            ClaimPrivate | ClaimPublic: Claim sau khi cập nhật.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người gọi không phải một bên của claim.
            ConflictError: Claim chưa được duyệt.
            BusinessLogicError: Người gọi chưa có số điện thoại.
        """
        flag = f"{await self._party(claim_id, user)}_contact_consent"
        claim = await self._lock(claim_id)  # đọc lại trạng thái mới nhất trên dòng đã khóa
        self._ensure_status(claim, CONSENTABLE)
        self._require_phone(user)

        setattr(claim, flag, True)  # đã bật thì giữ nguyên, không lỗi
        if (
            claim.claimant_contact_consent
            and claim.finder_contact_consent
            and claim.contact_shared_at is None
        ):
            claim.contact_shared_at = datetime.now(UTC)
        return await self._read(claim, user)

    async def approve(self, claim_id: UUID, data: ClaimApprove, admin: User) -> ClaimPrivate:
        """ADMIN duyệt claim; mỗi tin nhặt chỉ có tối đa một claim APPROVED.

        Input:
            claim_id (UUID): ID claim.
            data (ClaimApprove): Ghi chú duyệt.
            admin (User): ADMIN duyệt.
        Output:
            ClaimPrivate: Claim ở trạng thái APPROVED.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: ADMIN là một bên của claim.
            ConflictError: Sai trạng thái, tin không còn mở hoặc tin đã có claim khác được duyệt.
        """
        claim, found, lost = await self.lock_for_decision(claim_id, admin, ACTIVE)
        if lost is not None and lost.status != LostReportStatus.OPEN:
            raise ConflictError("Tin mất đồ liên kết không còn mở")
        # Tin nhặt đang bị khóa nên hai ADMIN duyệt hai claim cùng lúc không cùng lọt qua đây;
        # index uq_claims_one_approved_per_found chặn nốt đường code không qua khóa này.
        if await self.claims.has_other_approved(found.id, claim.id):
            raise ConflictError("Tin này đã có yêu cầu được duyệt — hãy từ chối yêu cầu đó trước")
        async with handle_unique_violation("Tin này đã có yêu cầu được duyệt"):
            self._review(claim, ClaimStatus.APPROVED, data.review_note, admin)
            return await self._read(claim, admin)

    async def reject(self, claim_id: UUID, data: ClaimReject, admin: User) -> ClaimPrivate:
        """ADMIN từ chối claim (kể cả claim đã APPROVED khi hẹn trả đồ không thành).

        Input:
            claim_id (UUID): ID claim.
            data (ClaimReject): Lý do từ chối.
            admin (User): ADMIN từ chối.
        Output:
            ClaimPrivate: Claim ở trạng thái REJECTED.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: ADMIN là một bên của claim.
            ConflictError: Sai trạng thái hoặc tin nhặt không còn mở.
        """
        claim, _, _ = await self.lock_for_decision(claim_id, admin, REJECTABLE)
        self._review(claim, ClaimStatus.REJECTED, data.review_note, admin)
        return await self._read(claim, admin)

    async def lock_for_decision(
        self, claim_id: UUID, admin: User, allowed: set[ClaimStatus]
    ) -> tuple[Claim, FoundReport, LostReport | None]:
        """Khóa tin nhặt -> tin mất -> claim theo thứ tự cố định trước khi duyệt/từ chối/bàn giao.

        Mọi đường đều theo thứ tự này, nếu không hai bàn giao cùng tin mất sẽ deadlock
        (cancel_others chạm claim của đường kia). found_report_id / lost_report_id bất biến.

        Input:
            claim_id (UUID): ID claim.
            admin (User): ADMIN thực hiện thao tác.
            allowed (set[ClaimStatus]): Các trạng thái claim được phép.
        Output:
            tuple[Claim, FoundReport, LostReport | None]: Claim, tin nhặt và tin mất (nếu có) đã khóa.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: ADMIN là một bên của claim.
            ConflictError: Claim sai trạng thái hoặc tin nhặt không còn mở.
        """
        ids = await self.claims.get_report_ids(claim_id)
        if ids is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        found_id, lost_id = ids
        found = await self.founds.get_for_update(found_id)
        lost = await self.losts.get_for_update(lost_id) if lost_id else None
        claim = await self._lock(claim_id)
        self._forbid_party(claim, found, admin)
        self._ensure_status(claim, allowed)
        if found.status != FoundReportStatus.OPEN:
            raise ConflictError("Tin nhặt được đồ không còn mở")
        return claim, found, lost

    async def complete(
        self, claim: Claim, found: FoundReport, lost: LostReport | None, admin: User
    ) -> None:
        """Hoàn tất bàn giao: claim COMPLETED, tin nhặt RETURNED, tin mất RESOLVED
        (nếu còn mở) và hủy các claim khác liên quan.

        Input:
            claim (Claim): Claim được bàn giao (đã khóa).
            found (FoundReport): Tin nhặt (đã khóa).
            lost (LostReport | None): Tin mất liên kết (nếu có).
            admin (User): ADMIN lập biên bản.
        Output:
            None.
        """
        claim.status = ClaimStatus.COMPLETED
        found.status = FoundReportStatus.RETURNED
        if lost is not None and lost.status == LostReportStatus.OPEN:  # CLOSED: chủ tin tự đóng
            lost.status = LostReportStatus.RESOLVED
        await self.claims.cancel_others(claim, admin.id)

    @staticmethod
    def _forbid_party(claim: Claim, found: FoundReport, admin: User) -> None:
        """Chặn ADMIN xử lý claim mà chính mình là một bên (xung đột lợi ích).

        Input:
            claim (Claim): Claim đang xử lý.
            found (FoundReport): Tin nhặt của claim.
            admin (User): ADMIN thao tác.
        Output:
            None.
        Raises:
            ForbiddenError: ADMIN là người gửi yêu cầu hoặc người nhặt.
        """
        if admin.id in (claim.claimant_id, found.user_id):  # xung đột lợi ích
            raise ForbiddenError("ADMIN không được xử lý yêu cầu mà mình là một bên")

    @staticmethod
    def _review(claim: Claim, status: ClaimStatus, note: str | None, admin: User) -> None:
        """Ghi kết quả xét duyệt vào claim.

        Input:
            claim (Claim): Claim cần cập nhật.
            status (ClaimStatus): Trạng thái mới (APPROVED/REJECTED).
            note (str | None): Ghi chú xét duyệt.
            admin (User): ADMIN xét duyệt.
        Output:
            None.
        """
        claim.status = status
        claim.reviewed_by = admin.id
        claim.review_note = note

    async def decline_consent(self, claim_id: UUID, user: User) -> ClaimRead:
        """Từ chối/thu hồi đồng ý chia sẻ liên hệ của chính mình; không còn tác dụng khi số đã được chia sẻ.

        Input:
            claim_id (UUID): ID claim.
            user (User): Người gửi yêu cầu hoặc người nhặt.
        Output:
            ClaimPrivate | ClaimPublic: Claim sau khi cập nhật.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người gọi không phải một bên của claim.
            ConflictError: Claim chưa được duyệt hoặc liên hệ đã được chia sẻ.
        """
        flag = f"{await self._party(claim_id, user)}_contact_consent"
        claim = await self._lock(claim_id)
        self._ensure_status(claim, CONSENTABLE)
        if claim.contact_shared_at is not None:
            raise ConflictError("Liên hệ đã được chia sẻ, không thể thu hồi đồng ý")
        setattr(claim, flag, False)  # chưa đồng ý thì giữ nguyên, không lỗi
        return await self._read(claim, user)

    async def confirm_handover(self, claim_id: UUID, user: User) -> ClaimRead:
        """Bên gọi xác nhận đã gặp và giao/nhận đúng đồ.

        Đủ hai bên thì ADMIN mới lập được biên bản IN_PERSON (xem HandoverService).
        Đã xác nhận rồi thì giữ nguyên thời điểm cũ.

        Input:
            claim_id (UUID): ID claim.
            user (User): Người gửi yêu cầu hoặc người nhặt.
        Output:
            ClaimPrivate | ClaimPublic: Claim sau khi cập nhật.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người gọi không phải một bên của claim.
            ConflictError: Claim không ở trạng thái APPROVED.
        """
        field = f"{await self._party(claim_id, user)}_handover_confirmed_at"
        claim = await self._lock(claim_id)
        self._ensure_status(claim, CONSENTABLE)
        if getattr(claim, field) is None:  # đã xác nhận thì giữ nguyên thời điểm cũ
            setattr(claim, field, datetime.now(UTC))
        return await self._read(claim, user)

    async def revoke_handover(self, claim_id: UUID, user: User) -> ClaimRead:
        """Rút xác nhận giao nhận của chính mình; chỉ có tác dụng trước khi biên bản được lập.

        Input:
            claim_id (UUID): ID claim.
            user (User): Người gửi yêu cầu hoặc người nhặt.
        Output:
            ClaimPrivate | ClaimPublic: Claim sau khi cập nhật.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người gọi không phải một bên của claim.
            ConflictError: Claim không ở trạng thái APPROVED.
        """
        field = f"{await self._party(claim_id, user)}_handover_confirmed_at"
        claim = await self._lock(claim_id)
        self._ensure_status(claim, CONSENTABLE)
        setattr(claim, field, None)
        return await self._read(claim, user)

    async def dispute_handover(
        self, claim_id: UUID, data: HandoverDispute, user: User
    ) -> ClaimRead:
        """Báo gặp nhưng đồ không khớp: hủy claim, lưu lý do và người báo.

        Tin nhặt/tin mất giữ nguyên OPEN nên tiếp tục hiển thị và được ghép như cũ;
        liên hệ tự ẩn vì CANCELLED không thuộc CONTACT_VISIBLE.

        Input:
            claim_id (UUID): ID claim.
            data (HandoverDispute): Lý do không khớp.
            user (User): Người gửi yêu cầu hoặc người nhặt.
        Output:
            ClaimPrivate | ClaimPublic: Claim ở trạng thái CANCELLED.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người gọi không phải một bên của claim.
            ConflictError: Claim không ở trạng thái APPROVED.
        """
        await self._party(claim_id, user)
        claim = await self._lock(claim_id)
        self._ensure_status(claim, CONSENTABLE)
        claim.status = ClaimStatus.CANCELLED
        claim.handover_dispute_note = data.note
        claim.handover_disputed_by = user.id
        return await self._read(claim, user)

    async def _party(self, claim_id: UUID, user: User) -> str:
        """Xác định người gọi là bên nào của claim.

        Kiểm tra trước khi khóa để người ngoài không giữ được lock dòng claim.
        ADMIN cũng không được coi là một bên.

        Input:
            claim_id (UUID): ID claim.
            user (User): Người dùng đang thao tác.
        Output:
            str: "claimant" (người gửi yêu cầu) hoặc "finder" (người nhặt).
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người gọi không phải một trong hai bên.
        """
        claim = await self._get(claim_id)
        found = await self.founds.get_by_id(claim.found_report_id)
        if user.id == claim.claimant_id:
            return "claimant"
        if user.id == found.user_id:
            return "finder"
        # kể cả ADMIN: chỉ hai bên được chia sẻ liên hệ / xác nhận giao nhận của mình
        raise ForbiddenError("Chỉ người gửi yêu cầu hoặc người nhặt được thực hiện thao tác này")

    async def _get(self, claim_id: UUID) -> Claim:
        """Lấy claim theo ID (không khóa).

        Input:
            claim_id (UUID): ID claim.
        Output:
            Claim: Claim tìm thấy.
        Raises:
            NotFoundError: Claim không tồn tại.
        """
        claim = await self.claims.get_by_id(claim_id)
        if claim is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        return claim

    async def _lock(self, claim_id: UUID) -> Claim:
        """Lấy claim theo ID và khóa dòng tới hết transaction.

        Input:
            claim_id (UUID): ID claim.
        Output:
            Claim: Claim đã khóa.
        Raises:
            NotFoundError: Claim không tồn tại.
        """
        claim = await self.claims.get_for_update(claim_id)
        if claim is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        return claim

    async def _lock_as_claimant(
        self, claim_id: UUID, user: User, allowed: set[ClaimStatus]
    ) -> Claim:
        """Kiểm tra người gọi là người gửi yêu cầu, rồi khóa claim và kiểm tra trạng thái.

        Input:
            claim_id (UUID): ID claim.
            user (User): Người dùng đang thao tác.
            allowed (set[ClaimStatus]): Các trạng thái được phép.
        Output:
            Claim: Claim đã khóa.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Không phải người gửi yêu cầu.
            ConflictError: Claim sai trạng thái.
        """
        if (await self._get(claim_id)).claimant_id != user.id:
            raise ForbiddenError("Chỉ người gửi yêu cầu được thực hiện thao tác này")
        claim = await self._lock(claim_id)
        self._ensure_status(claim, allowed)
        return claim

    @staticmethod
    def _ensure_status(claim: Claim, allowed: set[ClaimStatus]) -> None:
        """Kiểm tra claim đang ở một trong các trạng thái cho phép.

        Input:
            claim (Claim): Claim cần kiểm tra.
            allowed (set[ClaimStatus]): Các trạng thái được phép.
        Output:
            None.
        Raises:
            ConflictError: Trạng thái hiện tại không nằm trong allowed.
        """
        if claim.status not in allowed:
            raise ConflictError(
                f"Yêu cầu đang ở trạng thái {claim.status}, không thể thực hiện thao tác này"
            )

    @staticmethod
    def _require_phone(user: User) -> None:
        """Bắt buộc người dùng đã có số điện thoại trước khi đồng ý chia sẻ liên hệ.

        Input:
            user (User): Người dùng đang thao tác.
        Output:
            None.
        Raises:
            BusinessLogicError: Người dùng chưa có số điện thoại.
        """
        if not user.contact_phone:
            raise BusinessLogicError(
                "Hãy cập nhật số điện thoại trong hồ sơ trước khi đồng ý chia sẻ liên hệ"
            )

    @staticmethod
    def _evidence(claim_id: UUID, data: EvidenceCreate) -> ClaimEvidence:
        """Tạo đối tượng ClaimEvidence từ dữ liệu bằng chứng.

        Input:
            claim_id (UUID): ID claim sở hữu bằng chứng.
            data (EvidenceCreate): Nội dung bằng chứng.
        Output:
            ClaimEvidence: Bản ghi bằng chứng (chưa lưu DB).
        """
        return ClaimEvidence(
            claim_id=claim_id,
            evidence_text=data.evidence_text,
            file_reference=data.file_reference,
        )

    async def _read(self, claim: Claim, user: User) -> ClaimRead:
        """Flush thay đổi, đọc lại giá trị DB đặt (created_at, updated_at) rồi dựng response.

        Input:
            claim (Claim): Claim vừa ghi.
            user (User): Người dùng đang xem.
        Output:
            ClaimPrivate | ClaimPublic: Response theo quyền người xem.
        """
        await self.db.flush()
        await self.db.refresh(claim)
        [detail] = await self.claims.load_details([claim])
        return self._to_read(detail, user)

    @staticmethod
    def _to_read(d: ClaimDetail, viewer: User) -> ClaimRead:
        """Dựng response claim theo quyền người xem.

        Finder (không phải ADMIN) nhận ClaimPublic; người gửi và ADMIN nhận ClaimPrivate.
        Liên hệ của bên kia chỉ hiện khi cả hai đã đồng ý và claim APPROVED/COMPLETED
        (ADMIN không thấy liên hệ).

        Input:
            d (ClaimDetail): Dữ liệu đầy đủ của claim.
            viewer (User): Người dùng đang xem.
        Output:
            ClaimPrivate | ClaimPublic: Response đã lọc dữ liệu theo quyền.
        """
        claim = d.claim
        is_admin = viewer.role == UserRole.ADMIN
        is_finder = viewer.id == d.finder.id

        contact = None
        if (
            not is_admin
            and claim.claimant_contact_consent
            and claim.finder_contact_consent
            and claim.status in CONTACT_VISIBLE
        ):
            other = d.claimant if is_finder else d.finder
            if other.contact_phone:
                contact = ContactInfo(
                    full_name=other.full_name, contact_phone=other.contact_phone
                )

        public = ClaimPublic.model_validate(claim).model_copy(update={"contact": contact})
        if is_finder and not is_admin:
            return public
        return ClaimPrivate(
            **public.model_dump(),
            lost_report_id=claim.lost_report_id,
            reason=claim.reason,
            review_note=claim.review_note,
            evidence=[EvidenceRead.model_validate(e) for e in d.evidence],
            found_report=FoundReportPublic.model_validate(d.found),
        )
