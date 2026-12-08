from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.shared.repository import BaseRepository
from app.shared.utils import escape_like_term


class UserRepository(BaseRepository[User]):
    """Repository truy cập bảng users: tìm theo email và tìm kiếm/lọc danh sách người dùng."""
    def __init__(self, db: AsyncSession):
        """Khởi tạo repository cho model User.

        Input:
            db (AsyncSession): Session DB.
        Output:
            None.
        """
        super().__init__(db, User)

    async def get_by_email(self, email: str) -> User | None:
        """Tìm người dùng theo email, không phân biệt hoa thường.

        Input:
            email (str): Email cần tìm.
        Output:
            User | None: Người dùng tìm thấy, hoặc None.
        """
        result = await self.db.execute(
            select(User).where(func.lower(User.email) == func.lower(email))
        )
        return result.scalar_one_or_none()

    async def list_users(
        self,
        keyword: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[User], int]:
        """Tìm kiếm và lọc người dùng, sắp xếp mới nhất trước, có phân trang.

        Input:
            keyword (str | None): Từ khóa tìm trong họ tên, email, số điện thoại (ILIKE).
            role (str | None): Lọc theo vai trò.
            is_active (bool | None): Lọc theo trạng thái hoạt động.
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
        Output:
            tuple[list[User], int]: (danh sách người dùng của trang, tổng số khớp bộ lọc).
        """
        stmt = select(User)
        count_stmt = select(func.count()).select_from(User)

        if role is not None:
            stmt = stmt.where(User.role == role)
            count_stmt = count_stmt.where(User.role == role)

        if is_active is not None:
            stmt = stmt.where(User.is_active == is_active)
            count_stmt = count_stmt.where(User.is_active == is_active)

        if keyword:
            kw = f"%{escape_like_term(keyword.strip())}%"
            filter_expr = or_(
                User.full_name.ilike(kw),
                User.email.ilike(kw),
                User.contact_phone.ilike(kw),
            )
            stmt = stmt.where(filter_expr)
            count_stmt = count_stmt.where(filter_expr)

        total_res = await self.db.execute(count_stmt)
        total = total_res.scalar_one()

        stmt = stmt.order_by(User.created_at.desc()).offset(offset).limit(limit)
        items_res = await self.db.execute(stmt)
        items = list(items_res.scalars().all())

        return items, total
