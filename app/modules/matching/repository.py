"""Matching Data Access Repository."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, extract, func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.db.models import FoundReport, LostReport, Match
from app.modules.matching.engine.scorer import THRESHOLD_HIGH
from app.modules.matching.sides import SIDES, Side
from app.modules.reports.repository import Report
from app.shared.repository import BaseRepository

# ponytail: hằng số cố định; hẹp lại nếu điểm thời gian của scorer (#11)
# về 0 trước 14 ngày. Sắp theo abs(...) không dùng được thứ tự index →
# Postgres sort Top-N trong bộ nhớ; ổn với cửa sổ 28 ngày.
CANDIDATE_WINDOW = timedelta(days=14)
CANDIDATE_LIMIT = 50

class MatchingRepository(BaseRepository[Match]):
    """Lọc ứng viên lost–found (#10) và lưu / đọc bảng `matches` (#12)."""

    def _get_model(self) -> type[Match]:
        """Repository quản lý model Match.

        Input:
            Không có.
        Output:
            type[Match]: Lớp model.
        """
        return Match

    async def find_found_candidates(self, lost: LostReport) -> list[FoundReport]:
        """Tìm các tin nhặt có thể khớp với một tin mất.

        Input:
            lost (LostReport): Tin mất nguồn.
        Output:
            list[FoundReport]: Tối đa CANDIDATE_LIMIT tin nhặt ứng viên, gần thời điểm nhất trước.
        """
        return await self.find_candidates("lost", lost)

    async def find_lost_candidates(self, found: FoundReport) -> list[LostReport]:
        """Tìm các tin mất có thể khớp với một tin nhặt.

        Input:
            found (FoundReport): Tin nhặt nguồn.
        Output:
            list[LostReport]: Tối đa CANDIDATE_LIMIT tin mất ứng viên, gần thời điểm nhất trước.
        """
        return await self.find_candidates("found", found)

    async def find_candidates(self, side: Side, source: Report) -> list[Report]:
        """Lọc ứng viên bên kia: cùng danh mục, còn OPEN, khác chủ tin, trong cửa sổ ±14 ngày.

        Input:
            side (Side): Phía của tin nguồn.
            source (Report): Tin nguồn.
        Output:
            list[Report]: Ứng viên sắp theo độ lệch thời gian tăng dần (tối đa CANDIDATE_LIMIT).
        """
        view = SIDES[side]
        model = view.other_model
        time_column = view.other_time_col
        source_time = view.source_time(source)
        stmt = (
            select(model)
            .where(
                model.category_id == source.category_id,
                model.status == view.other_open,
                model.user_id != source.user_id,
                time_column.between(
                    source_time - CANDIDATE_WINDOW, source_time + CANDIDATE_WINDOW
                ),
            )
            .order_by(func.abs(extract("epoch", time_column - source_time)), model.id)
            .limit(CANDIDATE_LIMIT)
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def replace_for(self, side: Side, source_id: UUID, rows: list[dict]) -> None:
        """Thay toàn bộ match của tin nguồn bằng rows: xóa cặp không còn đạt, upsert phần còn lại.

        Khi upsert giữ nguyên mốc thông báo đầu tiên (chỉ đặt nếu trước đó chưa có).

        Input:
            side (Side): Phía của tin nguồn.
            source_id (UUID): ID tin nguồn.
            rows (list[dict]): Các dòng match cần lưu (lost/found id, điểm, breakdown, mốc thông báo).
        Output:
            None.
        """
        cfg = SIDES[side]
        keep_ids = [row[cfg.other_col.key] for row in rows]
        await self._db.execute(
            delete(Match).where(
                cfg.source_col == source_id, cfg.other_col.not_in(keep_ids)
            )
        )
        if not rows:
            return
        stmt = insert(Match).values(rows)
        new = stmt.excluded
        await self._db.execute(
            stmt.on_conflict_do_update(
                constraint="uq_match_lost_found",
                set_={
                    "score": new.score,
                    "score_breakdown": new.score_breakdown,
                    "algorithm_version": new.algorithm_version,
                    "calculated_at": func.now(),
                    # Giữ mốc thông báo đầu tiên; chỉ đặt khi trước đó chưa có.
                    "lost_notified_at": func.coalesce(
                        Match.lost_notified_at, new.lost_notified_at
                    ),
                    "found_notified_at": func.coalesce(
                        Match.found_notified_at, new.found_notified_at
                    ),
                },
            )
        )

    async def list_for(
        self, side: Side, source_id: UUID
    ) -> list[tuple[Match, LostReport | FoundReport]]:
        """Lấy match của tin nguồn kèm tin bên kia còn OPEN, điểm giảm dần.

        Input:
            side (Side): Phía của tin nguồn.
            source_id (UUID): ID tin nguồn.
        Output:
            list[tuple[Match, LostReport | FoundReport]]: Các cặp (match, tin bên kia).
        """
        cfg = SIDES[side]
        stmt = (
            select(Match, cfg.other_model)
            .join(cfg.other_model, cfg.other_model.id == cfg.other_col)
            .where(
                cfg.source_col == source_id,
                cfg.other_model.status == cfg.other_open,
            )
            .order_by(Match.score.desc(), Match.id)
            # replace_for ghi bằng Core → làm mới object Match có sẵn trong session.
            .execution_options(populate_existing=True)
        )
        rows = (await self._db.execute(stmt)).all()
        return [(match, other) for match, other in rows]

    async def mark_seen(self, side: Side, match_ids: list[UUID]) -> None:
        """Đánh dấu đã xem các match vừa hiển thị cho chủ tin (chỉ match đã thông báo và chưa xem).

        Input:
            side (Side): Phía của chủ tin.
            match_ids (list[UUID]): ID các match vừa hiển thị.
        Output:
            None.
        """
        if not match_ids:
            return
        seen = SIDES[side].seen_col
        notified = SIDES[side].notified_col
        await self._db.execute(
            update(Match)
            .where(Match.id.in_(match_ids), notified.is_not(None), seen.is_(None))
            .values({seen.key: func.now()})
            .execution_options(synchronize_session=False)
        )

    async def list_unread(
        self, side: Side, user_id: UUID
    ) -> list[tuple[Match, LostReport | FoundReport]]:
        """Lấy các match HIGH đã thông báo nhưng chưa xem của người dùng ở một phía.

        Chỉ tính khi cả tin của người dùng và tin bên kia đều còn OPEN.

        Input:
            side (Side): Phía của tin người dùng.
            user_id (UUID): ID người dùng.
        Output:
            list[tuple[Match, LostReport | FoundReport]]: Các cặp (match, tin bên kia), điểm giảm dần.
        """
        cfg = SIDES[side]
        stmt = (
            select(Match, cfg.other_model)
            .join(cfg.source_model, cfg.source_model.id == cfg.source_col)
            .join(cfg.other_model, cfg.other_model.id == cfg.other_col)
            .where(
                cfg.source_model.user_id == user_id,
                cfg.source_model.status == cfg.source_open,
                cfg.other_model.status == cfg.other_open,
                Match.score >= THRESHOLD_HIGH,
                cfg.notified_col.is_not(None),
                cfg.seen_col.is_(None),
            )
            .order_by(Match.score.desc(), Match.id)
        )
        return [(match, other) for match, other in (await self._db.execute(stmt)).all()]

    async def mark_read(self, side: Side, match_id: UUID, user_id: UUID) -> bool:
        """Đánh dấu đã đọc thông báo của một match nếu tin nguồn thuộc người dùng (giữ mốc cũ nếu đã đọc).

        Input:
            side (Side): Phía của tin người dùng.
            match_id (UUID): ID match.
            user_id (UUID): ID người dùng.
        Output:
            bool: True nếu tìm thấy thông báo hợp lệ ở phía này.
        """
        cfg = SIDES[side]
        seen = cfg.seen_col
        result = await self._db.execute(
            update(Match)
            .where(
                Match.id == match_id,
                cfg.notified_col.is_not(None),
                cfg.source_col.in_(
                    select(cfg.source_model.id).where(
                        cfg.source_model.user_id == user_id
                    )
                ),
            )
            .values({seen.key: func.coalesce(seen, func.now())})
            .returning(Match.id)
            .execution_options(synchronize_session=False)
        )
        return result.first() is not None
