from abc import ABC, abstractmethod
from typing import Any, Generic, List, Optional, Tuple, Type, TypeVar
from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.base import Base
from app.shared.utils import escape_like_term

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(ABC, Generic[ModelType]):
    """
    Lớp Repository trừu tượng (Data Access Layer) cung cấp các thao tác truy vấn chung.
    Repository con bắt buộc override `_get_model()`, và có thể override thêm để mở rộng truy vấn.
    """

    def __init__(self, db: AsyncSession):
        """Khởi tạo repository với session DB.

        Input:
            db (AsyncSession): Session DB để thực thi truy vấn.
        Output:
            None.
        """
        self._db = db
        self.model = self._get_model()

    @abstractmethod
    def _get_model(self) -> Type[ModelType]:
        """Lớp model SQLAlchemy mà repository quản lý.

        Input:
            Không có.
        Output:
            Type[ModelType]: Lớp model.
        """

    async def get_by_id(self, entity_id: Any) -> Optional[ModelType]:
        """Truy vấn một bản ghi theo khóa chính.

        Input:
            entity_id (Any): Giá trị khóa chính (thường là UUID).
        Output:
            Optional[ModelType]: Bản ghi tìm thấy, hoặc None nếu không có.
        """
        result = await self._db.execute(select(self.model).where(self.model.id == entity_id))
        return result.scalar_one_or_none()

    def _lock_statement(self, entity_id: Any) -> Select:
        """Dựng câu truy vấn khóa dòng; lớp con override để thêm tùy chọn.

        Input:
            entity_id (Any): Giá trị khóa chính.
        Output:
            Select: Câu SELECT ... FOR UPDATE.
        """
        return select(self.model).where(self.model.id == entity_id).with_for_update()

    async def get_for_update(self, entity_id: Any) -> Optional[ModelType]:
        """Đọc bản ghi và khóa dòng tới hết transaction, chặn thao tác khác ghi đè.

        Input:
            entity_id (Any): Giá trị khóa chính.
        Output:
            Optional[ModelType]: Bản ghi đã khóa, hoặc None nếu không tồn tại.
        """
        result = await self._db.execute(self._lock_statement(entity_id))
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
        total_result = await self._db.execute(count_stmt)
        total = total_result.scalar_one()

        stmt = select(self.model).offset(offset).limit(limit)
        items_result = await self._db.execute(stmt)
        items = list(items_result.scalars().all())

        return items, total

    async def create(self, entity: ModelType) -> ModelType:
        """Thêm mới một bản ghi và flush để DB sinh ID/giá trị mặc định.

        Input:
            entity (ModelType): Đối tượng model cần lưu.
        Output:
            ModelType: Chính đối tượng đó sau khi flush.
        """
        self._db.add(entity)
        await self._db.flush()
        return entity

    async def delete(self, entity: ModelType) -> None:
        """Xóa một bản ghi khỏi DB và flush ngay.

        Input:
            entity (ModelType): Đối tượng model cần xóa.
        Output:
            None.
        """
        await self._db.delete(entity)
        await self._db.flush()


class SearchableRepository(BaseRepository[ModelType], ABC):
    """Repository trừu tượng cho bảng tìm kiếm được theo từ khóa.

    Lớp cha giữ quy trình lọc, đếm, phân trang; lớp con quyết định tìm ở cột nào
    và sắp xếp ra sao.
    """

    @abstractmethod
    def _search_columns(self) -> tuple:
        """Các cột được tìm theo từ khóa.

        Input:
            Không có.
        Output:
            tuple: Các cột được tìm.
        """

    @abstractmethod
    def _default_order(self):
        """Thứ tự sắp xếp mặc định của danh sách.

        Input:
            Không có.
        Output:
            Biểu thức ORDER BY của SQLAlchemy.
        """

    async def _search(
        self,
        *filters,
        keyword: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> Tuple[List[ModelType], int]:
        """Lọc, tìm theo từ khóa (ILIKE), sắp xếp và phân trang.

        Input:
            *filters: Các điều kiện lọc SQLAlchemy của lớp con.
            keyword (str | None): Từ khóa tìm trong _search_columns().
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
        Output:
            Tuple[List[ModelType], int]: (bản ghi của trang, tổng số khớp bộ lọc).
        """
        conditions = [*filters]
        if keyword:
            kw = f"%{escape_like_term(keyword.strip())}%"
            conditions.append(or_(*(col.ilike(kw) for col in self._search_columns())))

        count_stmt = select(func.count()).select_from(self.model).where(*conditions)
        total = (await self._db.execute(count_stmt)).scalar_one()

        stmt = (
            select(self.model)
            .where(*conditions)
            .order_by(self._default_order())
            .offset(offset)
            .limit(limit)
        )
        items = (await self._db.execute(stmt)).scalars().all()
        return [*items], total
