"""Matching Business Logic Service."""

# Python 3.12 (CI) đánh giá annotation ngay: `list[...]` sau `def list`
# sẽ trỏ vào method.
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.db.models import FoundReport, LostReport, Match, User
from app.modules.matching.engine.scorer import calculate_match_score, get_match_level
from app.modules.matching.repository import MatchingRepository
from app.modules.matching.schemas import MatchRead, NotificationRead
from app.modules.matching.sides import SIDES, Side
from app.modules.reports.service import is_owner_or_admin
from app.shared.enums import MatchLevel
from app.shared.service import BaseService


class MatchingService(BaseService):
    """Chạy matching cho một tin và đọc kết quả đã lưu (#12)."""

    def __init__(self, db: AsyncSession):
        """Khởi tạo service với repository match.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self._matches = MatchingRepository(db)

    async def recalculate(
        self, side: Side, report_id: UUID, user: User
    ) -> list[MatchRead]:
        """Tính lại match cho một tin còn OPEN: lọc ứng viên, chấm điểm, lưu cặp MEDIUM/HIGH.

        Cặp LOW không được lưu; cặp HIGH được đánh dấu thông báo cho cả hai bên.
        Tin nguồn được khóa để hai lần tính cùng lúc không đan xen.

        Input:
            side (Side): Phía của tin nguồn, "lost" hoặc "found".
            report_id (UUID): ID tin nguồn.
            user (User): Người dùng đang thao tác.
        Output:
            list[MatchRead]: Danh sách match đã lưu sau khi tính lại.
        Raises:
            NotFoundError: Tin không tồn tại.
            ForbiddenError: Không phải chủ tin hoặc ADMIN.
            ConflictError: Tin không còn OPEN.
        """
        view = SIDES[side]
        reports = view.report_service_class(self._db)
        # Khóa tin nguồn: hai lần recalculate cùng lúc không đan xen delete / upsert.
        source = await reports.get(report_id, for_update=True)
        self.__ensure_access(user, source)
        reports.ensure_open(source)

        pairs = [
            view.as_pair(source, other)
            for other in await self._matches.find_candidates(side, source)
        ]

        now = datetime.now(UTC)
        rows = []
        for lost, found in pairs:
            result = calculate_match_score(lost, found)
            # LOW gồm cả điểm < 60 và tên quá khác (scorer hạ LOW) → không lưu.
            if result.level == MatchLevel.LOW:
                continue
            notified = now if result.level == MatchLevel.HIGH else None
            rows.append(
                {
                    "lost_report_id": lost.id,
                    "found_report_id": found.id,
                    "score": result.total_score,
                    "score_breakdown": result.breakdown.model_dump(mode="json"),
                    "algorithm_version": result.algorithm_version,
                    "lost_notified_at": notified,
                    "found_notified_at": notified,
                }
            )
        await self._matches.replace_for(side, source.id, rows)
        return await self.__read(side, source)

    async def list(self, side: Side, report_id: UUID, user: User) -> list[MatchRead]:
        """Xem match đã lưu của một tin; chủ tin xem thì đánh dấu đã xem các match đã thông báo.

        Tin đã đóng vẫn xem được kết quả cũ.

        Input:
            side (Side): Phía của tin nguồn.
            report_id (UUID): ID tin nguồn.
            user (User): Người dùng đang xem.
        Output:
            list[MatchRead]: Match có tin bên kia còn OPEN (seen_at null nghĩa là mới).
        Raises:
            NotFoundError: Tin không tồn tại.
            ForbiddenError: Không phải chủ tin hoặc ADMIN.
        """
        # Tin đã đóng vẫn xem được kết quả cũ, nên không kiểm tra OPEN.
        source = await SIDES[side].report_service_class(self._db).get(report_id)
        self.__ensure_access(user, source)
        items = await self.__read(side, source)
        # Đọc trước, đánh dấu sau: response lần này vẫn báo match mới (seen_at null).
        # Chỉ đánh dấu match vừa trả về; match bị ẩn (bên kia đã đóng) giữ nguyên.
        if user.id == source.user_id:
            await self._matches.mark_seen(side, [item.id for item in items])
        return items

    async def list_unread_notifications(self, user: User) -> list[NotificationRead]:
        """Gom thông báo match HIGH chưa đọc của người dùng ở cả hai phía, mới nhất trước.

        Input:
            user (User): Người dùng đang đăng nhập.
        Output:
            list[NotificationRead]: Thông báo sắp theo (thời điểm thông báo, điểm) giảm dần.
        """
        items = []
        # Tìm 2 lượt: "lost" (tin mất của bạn), rồi "found" (tin nhặt của bạn)
        for side in SIDES:
            # match: cặp tin đã ghép; other: tin của người bên kia
            for match, other in await self._matches.list_unread(side, user.id):
                read = self.__to_read(side, match, other)
                items.append(
                    NotificationRead(
                        # Chép hết các trường của read (điểm, mức, tin bên kia...), rồi thêm 2 trường dưới
                        **dict(read),
                        side=side,
                        # side = "lost" -> lấy match.lost_report_id (tin của bạn)
                        source_report_id=getattr(match, f"{side}_report_id"),
                    )
                )
        # Mới nhất trước; cùng thời điểm thì điểm cao trước
        return sorted(
            items, key=lambda item: (item.notified_at, item.score), reverse=True
        )

    async def mark_notification_read(self, match_id: UUID, user: User) -> None:
        """Đánh dấu đã đọc thông báo của một match thuộc người dùng.

        Input:
            match_id (UUID): ID match.
            user (User): Người dùng đang đăng nhập.
        Output:
            None.
        Raises:
            NotFoundError: Không có thông báo nào của người dùng với match này.
        """
        # Chưa biết người dùng là bên mất hay bên nhặt trong match này nên thử lần lượt "lost", "found"
        for side in SIDES:
            if await self._matches.mark_read(side, match_id, user.id):
                # mark_read trả True = đã đánh dấu xong -> dừng, không thử phía còn lại
                return
        # Cả 2 phía đều False: match không tồn tại, chưa thông báo, hoặc không phải của bạn -> lỗi 404
        raise NotFoundError("Thông báo không tồn tại")

    async def __read(
        self, side: Side, source: LostReport | FoundReport
    ) -> list[MatchRead]:
        """Đọc các match đã lưu của tin nguồn và chuyển sang schema trả về.

        Input:
            side (Side): Phía của tin nguồn.
            source (LostReport | FoundReport): Tin nguồn.
        Output:
            list[MatchRead]: Danh sách match.
        """
        return [
            self.__to_read(side, match, other)
            for match, other in await self._matches.list_for(side, source.id)
        ]

    @staticmethod
    def __ensure_access(user: User, source: LostReport | FoundReport) -> None:
        """Chỉ cho chủ tin hoặc ADMIN xem/tính lại match.

        Input:
            user (User): Người dùng đang thao tác.
            source (LostReport | FoundReport): Tin nguồn.
        Output:
            None.
        Raises:
            ForbiddenError: Không phải chủ tin hoặc ADMIN.
        """
        if not is_owner_or_admin(user, source):
            raise ForbiddenError("Chỉ chủ tin hoặc ADMIN được xem / tính lại match")

    @staticmethod
    def __to_read(
        side: Side, match: Match, other: LostReport | FoundReport
    ) -> MatchRead:
        """Chuyển một match và tin bên kia thành MatchRead nhìn từ phía side.

        Input:
            side (Side): Phía của người xem.
            match (Match): Bản ghi match.
            other (LostReport | FoundReport): Tin phía bên kia.
        Output:
            MatchRead: Điểm, mức, breakdown, mốc thông báo/đã xem và dữ liệu công khai của tin bên kia.
        """
        # Cột score trong DB là Decimal, đổi sang float. VD: Decimal("92.00") -> 92.0
        score = float(match.score)
        # Dòng đã lưu luôn có tên đạt ngưỡng scorer → suy level lại từ điểm là đúng.
        return MatchRead(
            id=match.id,
            score=score,
            level=get_match_level(score),
            score_breakdown=match.score_breakdown,
            algorithm_version=match.algorithm_version,
            calculated_at=match.calculated_at,
            # Lấy mốc giờ của phía người xem. VD side = "lost" -> match.lost_notified_at, match.lost_seen_at
            notified_at=getattr(match, f"{side}_notified_at"),
            seen_at=getattr(match, f"{side}_seen_at"),
            # Chỉ lấy các trường công khai của tin bên kia, bỏ private_identifiers, storage_note...
            report=SIDES[side].other_schema.model_validate(other),
        )
