from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessLogicError, NotFoundError
from app.db.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserProfileUpdate
from app.shared.enums import UserRole
from app.shared.service import BaseService


class UserService(BaseService):
    """Service nghiệp vụ quản lý người dùng: liệt kê, xem chi tiết,
    khóa/mở khóa tài khoản và cập nhật hồ sơ cá nhân.
    """
    def __init__(self, db: AsyncSession):
        """Khởi tạo service và repository người dùng.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self._users = UserRepository(db)

    async def list_users(
        self,
        offset: int = 0,
        limit: int = 20,
        keyword: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[User], int]:
        """Lấy danh sách người dùng có tìm kiếm, lọc và phân trang.

        Input:
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            keyword (str | None): Từ khóa tìm kiếm.
            role (str | None): Lọc theo vai trò.
            is_active (bool | None): Lọc theo trạng thái hoạt động.
        Output:
            tuple[list[User], int]: (danh sách người dùng, tổng số khớp bộ lọc).
        """
        return await self._users.list_users(
            keyword=keyword,
            role=role,
            is_active=is_active,
            offset=offset,
            limit=limit,
        )

    async def get_user_by_id(self, user_id: UUID) -> User:
        """Lấy người dùng theo ID.

        Input:
            user_id (UUID): ID người dùng.
        Output:
            User: Người dùng tìm thấy.
        Raises:
            NotFoundError: Người dùng không tồn tại.
        """
        user = await self._users.get_by_id(user_id)
        if not user:
            raise NotFoundError("Người dùng không tồn tại")
        return user

    async def update_status(
        self, target_user_id: UUID, is_active: bool, current_admin: User
    ):
        """Khóa hoặc mở khóa tài khoản; không cho phép khóa tài khoản ADMIN.

        Input:
            target_user_id (UUID): ID tài khoản cần đổi trạng thái.
            is_active (bool): Trạng thái mới.
            current_admin (User): ADMIN đang thao tác.
        Output:
            User: Tài khoản sau khi cập nhật.
        Raises:
            NotFoundError: Tài khoản không tồn tại.
            BusinessLogicError: Cố khóa chính mình hoặc khóa một ADMIN khác.
        """
        target_user = await self.get_user_by_id(target_user_id)
        if target_user.role == UserRole.ADMIN and not is_active:
            if target_user_id == current_admin.id:
                raise BusinessLogicError(
                    "Bạn không thể tự khóa tài khoản quản trị của chính mình"
                )
            raise BusinessLogicError("Không thể khóa tài khoản của Quản trị viên khác")
        target_user.is_active = is_active
        await self._save(target_user)
        return target_user

    async def update_profile(self, user_id: UUID, data: UserProfileUpdate) -> User:
        """Cập nhật các trường hồ sơ được gửi lên (bỏ qua trường không gửi).

        Input:
            user_id (UUID): ID người dùng.
            data (UserProfileUpdate): Dữ liệu cập nhật.
        Output:
            User: Người dùng sau khi cập nhật.
        Raises:
            NotFoundError: Người dùng không tồn tại.
        """
        # Chỉ cập nhật trường client thực sự gửi (exclude_unset), tránh ghi đè trường khác thành None, model_dump(): đổi schema thành dict.
        user = await self.get_user_by_id(user_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(user, field, value)
        await self._save(user)
        return user
