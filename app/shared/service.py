from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base


class BaseService:
    """
    Lớp Service cơ sở (Business Logic Layer).
    Chịu trách nhiệm thực thi các quy tắc nghiệp vụ, điều phối transactions,
    và kiểm tra quyền sở hữu / trạng thái trước khi tương tác với Repository.
    """

    def __init__(self, db: AsyncSession):
        """Khởi tạo service với session DB dùng chung cho các repository bên dưới.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        self._db = db

    async def _save(self, entity: Base) -> None:
        """Ghi thay đổi xuống DB rồi đọc lại các giá trị DB tự đặt (created_at, updated_at...).

        Input:
            entity (Base): Đối tượng model vừa thay đổi.
        Output:
            None.
        """
        await self._db.flush()
        await self._db.refresh(entity)
