"""Claims Data Access Repository."""
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Select, func, or_, select, update

from app.db.models import Claim, ClaimEvidence, FoundReport, User
from app.modules.claims.schemas import ClaimScope
from app.shared.enums import ClaimStatus, SortOrder
from app.shared.repository import BaseRepository

WAITING = (ClaimStatus.PENDING, ClaimStatus.UNDER_REVIEW)
CANCELLABLE = (*WAITING, ClaimStatus.APPROVED)


@dataclass
class ClaimDetail:
    """Gói dữ liệu đầy đủ của một claim để dựng response: claim, tin nhặt,
    người gửi yêu cầu, người nhặt và danh sách bằng chứng.
    """
    claim: Claim
    found: FoundReport
    claimant: User
    finder: User
    evidence: list[ClaimEvidence]


class ClaimRepository(BaseRepository[Claim]):
    """Repository truy cập bảng claims và claim_evidence: khóa dòng, lọc danh sách,
    hủy hàng loạt và nạp dữ liệu liên quan theo lô (tránh N+1).
    """

    def _get_model(self) -> type[Claim]:
        """Repository quản lý model Claim.

        Input:
            Không có.
        Output:
            type[Claim]: Lớp model.
        """
        return Claim

    def _lock_statement(self, entity_id: UUID) -> Select:
        """Khóa claim và đọc lại trạng thái mới nhất sau khi chờ khóa.

        Giúp hai bên đồng ý/xác nhận cùng lúc không ghi đè nhau.

        Input:
            entity_id (UUID): ID claim.
        Output:
            Select: Câu SELECT ... FOR NO KEY UPDATE.
        """
        return super()._lock_statement(entity_id).execution_options(populate_existing=True)

    async def get_report_ids(self, claim_id: UUID) -> tuple[UUID, UUID | None] | None:
        """Lấy ID tin nhặt và tin mất của claim mà không khóa dòng.

        Input:
            claim_id (UUID): ID claim.
        Output:
            tuple[UUID, UUID | None] | None: (found_report_id, lost_report_id), hoặc None
            nếu claim không tồn tại.
        """
        stmt = select(Claim.found_report_id, Claim.lost_report_id).where(Claim.id == claim_id)
        row = (await self._db.execute(stmt)).one_or_none()
        return None if row is None else (row[0], row[1])

    async def count_evidence(self, claim_id: UUID) -> int:
        """Đếm số bằng chứng của một claim.

        Input:
            claim_id (UUID): ID claim.
        Output:
            int: Số bằng chứng hiện có.
        """
        stmt = select(func.count()).select_from(ClaimEvidence).where(ClaimEvidence.claim_id == claim_id)
        return (await self._db.execute(stmt)).scalar_one()

    async def list_for(
        self,
        user_id: UUID,
        scope: ClaimScope,
        status: str | None,
        offset: int,
        limit: int,
        order: SortOrder = SortOrder.DESC,
    ) -> tuple[list[Claim], int]:
        """Lấy danh sách claim theo phạm vi người dùng, lọc trạng thái, sắp xếp theo ngày tạo.

        Input:
            user_id (UUID): ID người dùng đang xem.
            scope (ClaimScope): MINE (do user gửi), RECEIVED (trên tin nhặt của user) hoặc ALL.
            status (str | None): Lọc theo trạng thái.
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            order (SortOrder): Chiều sắp xếp theo created_at.
        Output:
            tuple[list[Claim], int]: (danh sách claim của trang, tổng số khớp bộ lọc).
        """
        stmt = select(Claim)
        if scope == ClaimScope.MINE:
            stmt = stmt.where(Claim.claimant_id == user_id)
        elif scope == ClaimScope.RECEIVED:
            stmt = stmt.join(FoundReport, Claim.found_report_id == FoundReport.id).where(
                FoundReport.user_id == user_id
            )
        if status is not None:
            stmt = stmt.where(Claim.status == status)

        total = (
            await self._db.execute(select(func.count()).select_from(stmt.subquery()))
        ).scalar_one()
        created = Claim.created_at.desc() if order == SortOrder.DESC else Claim.created_at.asc()
        page = stmt.order_by(created, Claim.id).offset(offset).limit(limit)
        return list((await self._db.execute(page)).scalars().all()), total

    async def has_other_approved(self, found_id: UUID, exclude_id: UUID | None = None) -> bool:
        """Kiểm tra tin nhặt đã có claim khác ở trạng thái APPROVED chưa.

        Input:
            found_id (UUID): ID tin nhặt.
            exclude_id (UUID | None): ID claim đang xét (bỏ qua); None thì xét mọi claim.
        Output:
            bool: True nếu đã có claim khác được duyệt.
        """
        stmt = select(
            select(Claim.id)
            .where(
                Claim.found_report_id == found_id,
                Claim.id != exclude_id,  # None thành IS NOT NULL: không bỏ qua claim nào
                Claim.status == ClaimStatus.APPROVED,
            )
            .exists()
        )
        return (await self._db.execute(stmt)).scalar_one()

    async def cancel_others(self, claim: Claim, admin_id: UUID) -> None:
        """Hủy các claim còn hiệu lực trên cùng tin nhặt hoặc cùng tin mất của claim vừa bàn giao.

        Input:
            claim (Claim): Claim vừa được bàn giao.
            admin_id (UUID): ID ADMIN, ghi vào reviewed_by của các claim bị hủy.
        Output:
            None.
        """
        same_report = [Claim.found_report_id == claim.found_report_id]
        if claim.lost_report_id is not None:
            same_report.append(Claim.lost_report_id == claim.lost_report_id)
        await self._db.execute(
            update(Claim)
            .where(
                Claim.id != claim.id,
                Claim.status.in_(CANCELLABLE),
                or_(*same_report),
            )
            .values(
                status=ClaimStatus.CANCELLED,
                reviewed_by=admin_id,
                review_note="Vật đã được bàn giao cho yêu cầu khác",
            )
            .execution_options(synchronize_session="fetch")
        )

    async def cancel_waiting(self, found_id: UUID) -> None:
        """Hủy các claim đang chờ duyệt của tin nhặt vừa bị đóng.

        Input:
            found_id (UUID): ID tin nhặt.
        Output:
            None.
        """
        await self._db.execute(
            update(Claim)
            .where(Claim.found_report_id == found_id, Claim.status.in_(WAITING))
            .values(status=ClaimStatus.CANCELLED, review_note="Tin nhặt đã được đóng")
            .execution_options(synchronize_session="fetch")
        )

    async def load_details(self, claims: list[Claim]) -> list[ClaimDetail]:
        """Nạp tin nhặt, bằng chứng và hai người dùng cho cả trang claim bằng 3 câu query (không N+1).

        Input:
            claims (list[Claim]): Danh sách claim cần nạp chi tiết.
        Output:
            list[ClaimDetail]: Chi tiết tương ứng từng claim, giữ nguyên thứ tự đầu vào.
        """
        if not claims:
            return []
        # Query 1: lấy mọi tin nhặt của các claim, xếp thành dict tra theo ID. VD: {F1: tin ví, F2: tin balo}
        founds = {
            # key: value -> key là ID, value là nguyên object tin nhặt; tra bằng founds[ID]
            f.id: f
            for f in (
                await self._db.execute(
                    select(FoundReport).where(
                        FoundReport.id.in_({c.found_report_id for c in claims})
                    )
                )
            # scalars(): mỗi dòng kết quả là (tin,) -> lấy thẳng tin ra, bỏ lớp bọc
            ).scalars()
        }
        # Gom ID người gửi claim và người nhặt; dấu | gộp 2 tập, tự bỏ ID trùng
        user_ids = {c.claimant_id for c in claims} | {f.user_id for f in founds.values()}
        # Query 2: lấy các user đó. VD: {U1: An, U2: Bình}
        users = {
            u.id: u
            for u in (
                await self._db.execute(select(User).where(User.id.in_(user_ids)))
            ).scalars() # scalars(): mỗi dòng kết quả là (tin,) -> lấy thẳng tin ra, bỏ lớp bọc
        }
        # Query 3: lấy bằng chứng, chia về từng claim; claim không có thì là []. VD: {C1: [bằng chứng 1, 2], C2: []}
        evidence: dict[UUID, list[ClaimEvidence]] = {c.id: [] for c in claims}
        rows = await self._db.execute(
            select(ClaimEvidence)
            .where(ClaimEvidence.claim_id.in_(evidence))
            .order_by(ClaimEvidence.created_at, ClaimEvidence.id)
            # Object đã có trong bộ nhớ thì vẫn ghi đè bằng dữ liệu mới từ DB (mặc định là giữ bản cũ), tóm lại là đọc ra giá trị mới
            # Cần vì bằng chứng vừa thêm chưa có created_at trong bộ nhớ, giờ đó do DB tự đặt
            .execution_options(populate_existing=True)
        )
        # Bỏ từng bằng chứng vào danh sách của claim nó thuộc về. VD: e1 của C1 -> {C1: [e1], C2: []}
        for e in rows.scalars():
            evidence[e.claim_id].append(e)
        # Ghép lại: mỗi claim tra tin nhặt, 2 người dùng và bằng chứng của nó trong các dict trên
        return [
            ClaimDetail(
                claim=c,
                found=founds[c.found_report_id],
                claimant=users[c.claimant_id],
                finder=users[founds[c.found_report_id].user_id],
                evidence=evidence[c.id],
            )
            for c in claims
        ]
