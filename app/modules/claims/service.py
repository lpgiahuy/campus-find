"""Claims Business Logic Service."""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BusinessLogicError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.db.models import Claim, ClaimEvidence, FoundReport, LostReport, User
from app.modules.claims.actions import (
    ConfirmHandoverAction,
    ConsentAction,
    DeclineConsentAction,
    DisputeHandoverAction,
    PartyAction,
    RevokeHandoverAction,
)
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
from app.modules.reports.repository import FoundReportRepository, LostReportRepository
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
        self._claims = ClaimRepository(db)
        self._founds = FoundReportRepository(db)
        self._losts = LostReportRepository(db)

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
        found = await self._founds.get_for_update(data.found_report_id)
        if found is None:
            raise NotFoundError("Tin nhặt được đồ không tồn tại")
        if found.user_id == user.id:
            raise BusinessLogicError("Không thể gửi yêu cầu nhận cho tin do chính bạn đăng")
        if found.status != FoundReportStatus.OPEN:
            raise ConflictError("Tin nhặt được đồ không còn mở")
        if data.lost_report_id is not None:
            lost = await self._losts.get_by_id(data.lost_report_id)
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
            await self._claims.create(claim)
            self._db.add_all([self.__evidence(claim.id, e) for e in data.evidence])
            await self._db.flush()
        return await self.__read(claim, user)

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
        claims, total = await self._claims.list_for(
            user.id, scope, status, offset, limit, order
        )
        details = await self._claims.load_details(claims)
        return [self.__to_read(d, user) for d in details], total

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
        claim = await self._claims.get_by_id(claim_id)
        if claim is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        [detail] = await self._claims.load_details([claim])
        if user.role != UserRole.ADMIN and user.id not in (
            detail.claimant.id,
            detail.finder.id,
        ):
            raise ForbiddenError("Bạn không có quyền xem yêu cầu này")
        return self.__to_read(detail, user)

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
        claim = await self.__lock_as_claimant(claim_id, user, ACTIVE)
        if await self._claims.count_evidence(claim.id) >= MAX_EVIDENCE:
            raise ConflictError(f"Mỗi yêu cầu chỉ có tối đa {MAX_EVIDENCE} bằng chứng")
        self._db.add(self.__evidence(claim.id, data))
        return await self.__read(claim, user)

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
        claim = await self.__lock_as_claimant(claim_id, user, ACTIVE)
        claim.status = ClaimStatus.WITHDRAWN
        return await self.__read(claim, user)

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
        return await self.__run_party_action(ConsentAction(), claim_id, user)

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
        if await self._claims.has_other_approved(found.id, claim.id):
            raise ConflictError("Tin này đã có yêu cầu được duyệt — hãy từ chối yêu cầu đó trước")
        async with handle_unique_violation("Tin này đã có yêu cầu được duyệt"):
            self.__review(claim, ClaimStatus.APPROVED, data.review_note, admin)
            return await self.__read(claim, admin)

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
        self.__review(claim, ClaimStatus.REJECTED, data.review_note, admin)
        return await self.__read(claim, admin)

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
        ids = await self._claims.get_report_ids(claim_id)
        if ids is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        found_id, lost_id = ids
        found = await self._founds.get_for_update(found_id)
        lost = await self._losts.get_for_update(lost_id) if lost_id else None
        claim = await self.__lock(claim_id)
        self.__forbid_party(claim, found, admin)
        self.__ensure_status(claim, allowed)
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
        await self._claims.cancel_others(claim, admin.id)

    @staticmethod
    def __forbid_party(claim: Claim, found: FoundReport, admin: User) -> None:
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
    def __review(claim: Claim, status: ClaimStatus, note: str | None, admin: User) -> None:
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
        return await self.__run_party_action(DeclineConsentAction(), claim_id, user)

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
        return await self.__run_party_action(ConfirmHandoverAction(), claim_id, user)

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
        return await self.__run_party_action(RevokeHandoverAction(), claim_id, user)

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
        return await self.__run_party_action(DisputeHandoverAction(data.note), claim_id, user)

    async def __run_party_action(
        self, action: PartyAction, claim_id: UUID, user: User
    ) -> ClaimRead:
        """Quy trình chung của mọi thao tác hai bên: xác định bên, khóa, kiểm tra trạng thái, áp dụng.

        Input:
            action (PartyAction): Thao tác cụ thể.
            claim_id (UUID): ID claim.
            user (User): Người gửi yêu cầu hoặc người nhặt.
        Output:
            ClaimPrivate | ClaimPublic: Claim sau khi cập nhật.
        Raises:
            NotFoundError: Claim không tồn tại.
            ForbiddenError: Người gọi không phải một bên của claim.
            ConflictError: Claim chưa được duyệt, hoặc action không áp dụng được.
            BusinessLogicError: Điều kiện riêng của action không thỏa.
        """
        party = await self.__party(claim_id, user)
        claim = await self.__lock(claim_id)  # đọc lại trạng thái mới nhất trên dòng đã khóa
        self.__ensure_status(claim, CONSENTABLE)
        action.apply(claim, party, user)
        return await self.__read(claim, user)

    async def __party(self, claim_id: UUID, user: User) -> str:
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
        claim = await self.__get(claim_id)
        found = await self._founds.get_by_id(claim.found_report_id)
        if user.id == claim.claimant_id:
            return "claimant"
        if user.id == found.user_id:
            return "finder"
        # kể cả ADMIN: chỉ hai bên được chia sẻ liên hệ / xác nhận giao nhận của mình
        raise ForbiddenError("Chỉ người gửi yêu cầu hoặc người nhặt được thực hiện thao tác này")

    async def __get(self, claim_id: UUID) -> Claim:
        """Lấy claim theo ID (không khóa).

        Input:
            claim_id (UUID): ID claim.
        Output:
            Claim: Claim tìm thấy.
        Raises:
            NotFoundError: Claim không tồn tại.
        """
        claim = await self._claims.get_by_id(claim_id)
        if claim is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        return claim

    async def __lock(self, claim_id: UUID) -> Claim:
        """Lấy claim theo ID và khóa dòng tới hết transaction.

        Input:
            claim_id (UUID): ID claim.
        Output:
            Claim: Claim đã khóa.
        Raises:
            NotFoundError: Claim không tồn tại.
        """
        claim = await self._claims.get_for_update(claim_id)
        if claim is None:
            raise NotFoundError("Yêu cầu nhận không tồn tại")
        return claim

    async def __lock_as_claimant(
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
        if (await self.__get(claim_id)).claimant_id != user.id:
            raise ForbiddenError("Chỉ người gửi yêu cầu được thực hiện thao tác này")
        claim = await self.__lock(claim_id)
        self.__ensure_status(claim, allowed)
        return claim

    @staticmethod
    def __ensure_status(claim: Claim, allowed: set[ClaimStatus]) -> None:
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
    def __evidence(claim_id: UUID, data: EvidenceCreate) -> ClaimEvidence:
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

    async def __read(self, claim: Claim, user: User) -> ClaimRead:
        """Flush thay đổi, đọc lại giá trị DB đặt (created_at, updated_at) rồi dựng response.

        Input:
            claim (Claim): Claim vừa ghi.
            user (User): Người dùng đang xem.
        Output:
            ClaimPrivate | ClaimPublic: Response theo quyền người xem.
        """
        await self._save(claim)
        # load_details nhận danh sách nên bọc [claim]; kết quả có đúng 1 ClaimDetail, VD:
        # ClaimDetail(claim=Claim(status=PENDING, reason="trong ví có thẻ SV tên An"),
        #             found=FoundReport(item_name="Ví da đen"), claimant=User(user1),
        #             finder=User(user2), evidence=[ClaimEvidence(...), ...])
        [detail] = await self._claims.load_details([claim])
        return self.__to_read(detail, user)

    @staticmethod
    def __to_read(d: ClaimDetail, viewer: User) -> ClaimRead:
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

        # Chỉ hiện liên hệ khi cả 2 bên đồng ý và claim APPROVED/COMPLETED; ADMIN không thấy
        contact = None
        if (
            not is_admin
            and claim.claimant_contact_consent
            and claim.finder_contact_consent
            and claim.status in CONTACT_VISIBLE
        ):
            # Lấy liên hệ của bên kia: người nhặt xem -> người gửi claim, người gửi xem -> người nhặt
            other = d.claimant if is_finder else d.finder
            if other.contact_phone:
                contact = ContactInfo(
                    full_name=other.full_name, contact_phone=other.contact_phone
                )

        # Tạo bản công khai rồi điền contact, làm 2 bước vì bảng claims không có cột contact:
        # 1) model_validate(claim): đọc thuộc tính của object claim (SQLAlchemy) thành ClaimPublic, lúc này contact = None theo giá trị mặc định của schema
        # 2) model_copy(update=...): tạo bản sao của ClaimPublic đó, thay contact bằng giá trị vừa tính; bản sao không chạy validate lại nên contact phải đúng kiểu ContactInfo | None
        public = ClaimPublic.model_validate(claim).model_copy(update={"contact": contact})
        # Người nhặt chỉ nhận ClaimPublic (bản rút gọn), không thấy lý do và bằng chứng.
        # VD claim ghi "trong ví có thẻ SV tên An": người nhặt không thấy câu này, còn ADMIN được thấy để đối chiếu với private_identifiers của tin nhặt rồi mới duyệt
        if is_finder and not is_admin:
            return public
        # Người gửi claim và ADMIN: chép hết bản công khai, thêm các trường riêng tư
        return ClaimPrivate(
            # Đổi public thành dict rồi rải ra thành tham số: id=..., status=..., contact=...
            **public.model_dump(),
            lost_report_id=claim.lost_report_id,
            reason=claim.reason,
            review_note=claim.review_note,
            evidence=[EvidenceRead.model_validate(e) for e in d.evidence],
            found_report=FoundReportPublic.model_validate(d.found),
        )
