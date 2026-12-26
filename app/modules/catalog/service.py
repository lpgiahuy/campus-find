from abc import ABC, abstractmethod
from typing import Generic
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.db.models import Category, Location
from app.modules.catalog.repository import (
    CatalogItemRepository,
    CategoryRepository,
    LocationRepository,
)
from app.shared.repository import ModelType
from app.shared.schemas import BaseSchema
from app.shared.service import BaseService
from app.shared.utils import handle_unique_violation


class CatalogItemService(BaseService, ABC, Generic[ModelType]):
    """Service trừu tượng cho một loại mục danh mục: liệt kê, xem, tạo, cập nhật, xóa.

    Lớp con override cách tạo repository và nhãn hiển thị; quy trình nghiệp vụ nằm ở lớp cha.
    """

    def __init__(self, db: AsyncSession):
        """Khởi tạo service với repository do lớp con chỉ định.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        # Lớp con chọn repository, VD: CategoryService -> CategoryRepository(db)
        # _items.model được gán sẵn trong __init__ của BaseRepository, VD: CategoryRepository -> model = Category
        self._items = self._create_repository(db)

    @abstractmethod
    def _create_repository(self, db: AsyncSession) -> CatalogItemRepository[ModelType]:
        """Tạo repository mà service sử dụng.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            CatalogItemRepository[ModelType]: Repository của loại mục.
        """

    @abstractmethod
    def get_label(self) -> str:
        """Tên loại mục, dùng trong thông báo lỗi (ví dụ "Danh mục").

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """

    @property
    def __duplicate_message(self) -> str:
        """Thông báo khi trùng tên.

        Input:
            Không có.
        Output:
            str: Thông điệp lỗi.
        """
        return f"Tên {self.get_label().lower()} đã tồn tại trong hệ thống"

    async def list_items(
        self,
        offset: int = 0,
        limit: int = 20,
        keyword: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[ModelType], int]:
        """Lấy danh sách có tìm kiếm, lọc và phân trang.

        Input:
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            keyword (str | None): Từ khóa tìm kiếm.
            is_active (bool | None): Lọc theo trạng thái.
        Output:
            tuple[list[ModelType], int]: (danh sách, tổng số khớp bộ lọc).
        """
        return await self._items.list_items(
            keyword=keyword, is_active=is_active, offset=offset, limit=limit
        )

    async def get(self, item_id: UUID, is_admin: bool = False) -> ModelType:
        """Lấy một mục theo ID; mục ngưng hoạt động chỉ trả về cho ADMIN.

        Input:
            item_id (UUID): ID cần lấy.
            is_admin (bool): Người gọi có phải ADMIN không.
        Output:
            ModelType: Bản ghi tìm thấy.
        Raises:
            NotFoundError: Không tồn tại, hoặc đã ngưng hoạt động mà người gọi không phải ADMIN.
        """
        item = await self._items.get_by_id(item_id)
        if not item or (not item.is_active and not is_admin):
            raise NotFoundError(f"{self.get_label()} không tồn tại")
        return item

    async def create(self, data: BaseSchema) -> ModelType:
        """Tạo mục mới.

        Input:
            data (BaseSchema): Tên và mô tả.
        Output:
            ModelType: Bản ghi vừa tạo.
        Raises:
            ConflictError: Tên đã tồn tại (không phân biệt hoa thường).
        """
        # model là Category hoặc Location, tùy service con đang chạy
        # VD: Category(name="Ví", description="Ví da, ví vải"); lúc này chưa lưu xuống DB
        item = self._items.model(name=data.name, description=data.description)
        # Lưu xuống DB; nếu trùng tên thì báo lỗi 409 "Tên danh mục đã tồn tại trong hệ thống"
        async with handle_unique_violation(self.__duplicate_message):
            await self._items.create(item)
        # Đọc lại từ DB để có đủ các giá trị DB tự đặt, VD: id, is_active = true
        await self._db.refresh(item)
        return item

    async def update(self, item_id: UUID, data: BaseSchema) -> ModelType:
        """Cập nhật toàn bộ thông tin.

        Input:
            item_id (UUID): ID cần cập nhật.
            data (BaseSchema): Tên, mô tả và trạng thái mới.
        Output:
            ModelType: Bản ghi sau khi cập nhật.
        Raises:
            NotFoundError: Không tồn tại.
            ConflictError: Tên mới trùng với bản ghi khác.
        """
        item = await self.get(item_id, is_admin=True)
        item.name = data.name
        item.description = data.description
        item.is_active = data.is_active
        return await self.__save_unique(item)

    async def patch(self, item_id: UUID, data: BaseSchema) -> ModelType:
        """Cập nhật một phần (chỉ các trường được gửi).

        Input:
            item_id (UUID): ID cần cập nhật.
            data (BaseSchema): Các trường cần thay đổi.
        Output:
            ModelType: Bản ghi sau khi cập nhật.
        Raises:
            NotFoundError: Không tồn tại.
            ConflictError: Tên mới trùng với bản ghi khác.
        """
        item = await self.get(item_id, is_admin=True)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(item, field, value)
        return await self.__save_unique(item)

    async def delete(self, item_id: UUID) -> None:
        """Xóa vĩnh viễn một mục.

        Input:
            item_id (UUID): ID cần xóa.
        Output:
            None.
        Raises:
            NotFoundError: Không tồn tại.
            ConflictError: Đang được tin báo sử dụng (nên chuyển is_active=False).
        """
        item = await self.get(item_id, is_admin=True)
        try:
            await self._items.delete(item)
        except IntegrityError as exc:
            # Còn bảng khác đang dùng. VD: xóa "Ví" khi còn tin báo mất chọn danh mục "Ví"
            # Mã lỗi: PostgreSQL 17 trở xuống là 23503, từ PostgreSQL 18 là 23001
            # exc.orig = lỗi gốc từ PostgreSQL; getattr(..., None): không có sqlstate thì trả None, không báo lỗi
            if getattr(exc.orig, "sqlstate", None) in ("23503", "23001"):
                raise ConflictError(
                    f"{self.get_label()} đang được sử dụng trong các tin báo thất lạc, không thể xóa vĩnh viễn. "
                    "Vui lòng chuyển trạng thái sang ngưng hoạt động (is_active=False)."
                ) from exc
            # Lỗi khác: ném lại nguyên vẹn
            raise

    async def __save_unique(self, item: ModelType) -> ModelType:
        """Lưu thay đổi, đổi lỗi trùng tên thành ConflictError.

        Input:
            item (ModelType): Bản ghi vừa sửa.
        Output:
            ModelType: Bản ghi sau khi đọc lại từ DB.
        Raises:
            ConflictError: Tên trùng với bản ghi khác.
        """
        async with handle_unique_violation(self.__duplicate_message):
            await self._db.flush()
        await self._db.refresh(item)
        return item


class CategoryService(CatalogItemService[Category]):
    """Service nghiệp vụ danh mục đồ vật."""

    def _create_repository(self, db: AsyncSession) -> CategoryRepository:
        """Dùng CategoryRepository.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            CategoryRepository: Repository dùng chung session.
        """
        return CategoryRepository(db)

    def get_label(self) -> str:
        """Tên loại mục.

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """
        return "Danh mục"


class LocationService(CatalogItemService[Location]):
    """Service nghiệp vụ địa điểm."""

    def _create_repository(self, db: AsyncSession) -> LocationRepository:
        """Dùng LocationRepository.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            LocationRepository: Repository dùng chung session.
        """
        return LocationRepository(db)

    def get_label(self) -> str:
        """Tên loại mục.

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """
        return "Địa điểm"
