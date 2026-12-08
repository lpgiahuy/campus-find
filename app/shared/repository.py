from typing import Any, Generic, List, Optional, Tuple, Type, TypeVar
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """
    Lớp Repository cơ sở (Data Access Layer) cung cấp các thao tác truy vấn chung.
    Các Repository con kế thừa từ lớp này để tái sử dụng và mở rộng các query phức tạp.
    """

    def __init__(self, db: AsyncSession, model: Type[ModelType]):
        """Khởi tạo repository cho một model cụ thể.

        Input:
            db (AsyncSession): Session DB để thực thi truy vấn.
            model (Type[ModelType]): Lớp model SQLAlchemy mà repository quản lý.
        Output:
            None.
        """
        self.db = db
        self.model = model

    async def get_by_id(self, entity_id: Any) -> Optional[ModelType]:
        """Truy vấn một bản ghi theo khóa chính.

        Input:
            entity_id (Any): Giá trị khóa chính (thường là UUID).
        Output:
            Optional[ModelType]: Bản ghi tìm thấy, hoặc None nếu không có.
        """
        result = await self.db.execute(select(self.model).where(self.model.id == entity_id))
        return result.scalar_one_or_none()

    async def list(
        self,
        offset: int = 0,
        limit: int = 20,
    ) -> Tuple[List[ModelType], int]:
        """Lấy danh sách bản ghi có phân trang kèm tổng số lượng.

        Input:
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa trả về.
        Output:
            Tuple[List[ModelType], int]: (danh sách bản ghi của trang, tổng số bản ghi).
        """
        count_stmt = select(func.count()).select_from(self.model)
        total_result = await self.db.execute(count_stmt)
        total = total_result.scalar_one()

        stmt = select(self.model).offset(offset).limit(limit)
        items_result = await self.db.execute(stmt)
        items = list(items_result.scalars().all())

        return items, total

    async def create(self, entity: ModelType) -> ModelType:
        """Thêm mới một bản ghi và flush để DB sinh ID/giá trị mặc định.

        Input:
            entity (ModelType): Đối tượng model cần lưu.
        Output:
            ModelType: Chính đối tượng đó sau khi flush.
        """
        self.db.add(entity)
        await self.db.flush()
        return entity

    async def delete(self, entity: ModelType) -> None:
        """Xóa một bản ghi khỏi DB và flush ngay.

        Input:
            entity (ModelType): Đối tượng model cần xóa.
        Output:
            None.
        """
        await self.db.delete(entity)
        await self.db.flush()

