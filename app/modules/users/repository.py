from sqlalchemy import func, select

from app.db.models import User
from app.shared.repository import SearchableRepository


class UserRepository(SearchableRepository[User]):
    """Repository truy cập bảng users: tìm theo email và tìm kiếm/lọc danh sách người dùng."""

    def _get_model(self) -> type[User]:
        """Repository quản lý model User.

        Input:
            Không có.
        Output:
            type[User]: Lớp model.
        """
        return User

    def _search_columns(self) -> tuple:
        """Tìm từ khóa trong họ tên, email và số điện thoại.

        Input:
            Không có.
        Output:
            tuple: Các cột được tìm.
        """
        return User.full_name, User.email, User.contact_phone

    def _default_order(self):
        """Sắp xếp người dùng mới nhất trước.

        Input:
            Không có.
        Output:
            Biểu thức ORDER BY của SQLAlchemy.
        """
        return User.created_at.desc()

    async def get_by_email(self, email: str) -> User | None:
        """Tìm người dùng theo email, không phân biệt hoa thường.

        Input:
            email (str): Email cần tìm.
        Output:
            User | None: Người dùng tìm thấy, hoặc None.
        """
        result = await self._db.execute(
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
        filters = []
        if role is not None:
            filters.append(User.role == role)
        if is_active is not None:
            filters.append(User.is_active == is_active)
        return await self._search(*filters, keyword=keyword, offset=offset, limit=limit)
