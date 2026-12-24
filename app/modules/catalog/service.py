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
from app.modules.catalog.schemas import (
    CategoryCreate,
    CategoryPatch,
    CategoryUpdate,
    LocationCreate,
    LocationPatch,
    LocationUpdate,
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
        item = self._items.model(name=data.name, description=data.description)
        async with handle_unique_violation(self.__duplicate_message):
            await self._items.create(item)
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
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise ConflictError(
                    f"{self.get_label()} đang được sử dụng trong các tin báo thất lạc, không thể xóa vĩnh viễn. "
                    "Vui lòng chuyển trạng thái sang ngưng hoạt động (is_active=False)."
                ) from exc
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


class CatalogService(BaseService):
    """Facade cho controller: chuyển lời gọi tới CategoryService và LocationService."""

    def __init__(self, db: AsyncSession):
        """Khởi tạo hai service danh mục và địa điểm dùng chung session.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self._categories = CategoryService(db)
        self._locations = LocationService(db)

    async def list_categories(
        self,
        offset: int = 0,
        limit: int = 20,
        keyword: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[Category], int]:
        """Lấy danh sách danh mục (xem CatalogItemService.list_items).

        Input:
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            keyword (str | None): Từ khóa tìm kiếm.
            is_active (bool | None): Lọc theo trạng thái.
        Output:
            tuple[list[Category], int]: (danh sách của trang, tổng số khớp bộ lọc).
        """
        return await self._categories.list_items(
            offset=offset, limit=limit, keyword=keyword, is_active=is_active
        )

    async def get_category(self, category_id: UUID, is_admin: bool = False) -> Category:
        """Lấy danh mục theo ID (xem CatalogItemService.get).

        Input:
            category_id (UUID): ID danh mục.
            is_admin (bool): Người gọi có phải ADMIN không.
        Output:
            Category: Bản ghi tìm thấy.
        Raises:
            NotFoundError: Danh mục không tồn tại, hoặc đã ngưng hoạt động mà người gọi không phải ADMIN.
        """
        return await self._categories.get(category_id, is_admin=is_admin)

    async def create_category(self, data: CategoryCreate) -> Category:
        """Tạo danh mục mới (xem CatalogItemService.create).

        Input:
            data (CategoryCreate): Tên và mô tả.
        Output:
            Category: Bản ghi vừa tạo.
        Raises:
            ConflictError: Tên đã tồn tại.
        """
        return await self._categories.create(data)

    async def update_category(self, category_id: UUID, data: CategoryUpdate) -> Category:
        """Cập nhật toàn bộ danh mục (xem CatalogItemService.update).

        Input:
            category_id (UUID): ID danh mục.
            data (CategoryUpdate): Tên, mô tả và trạng thái mới.
        Output:
            Category: Bản ghi sau khi cập nhật.
        Raises:
            NotFoundError: Danh mục không tồn tại.
            ConflictError: Tên mới bị trùng.
        """
        return await self._categories.update(category_id, data)

    async def patch_category(self, category_id: UUID, data: CategoryPatch) -> Category:
        """Cập nhật một phần danh mục (xem CatalogItemService.patch).

        Input:
            category_id (UUID): ID danh mục.
            data (CategoryPatch): Các trường cần thay đổi.
        Output:
            Category: Bản ghi sau khi cập nhật.
        Raises:
            NotFoundError: Danh mục không tồn tại.
            ConflictError: Tên mới bị trùng.
        """
        return await self._categories.patch(category_id, data)

    async def delete_category(self, category_id: UUID) -> None:
        """Xóa vĩnh viễn danh mục (xem CatalogItemService.delete).

        Input:
            category_id (UUID): ID danh mục.
        Output:
            None.
        Raises:
            NotFoundError: Danh mục không tồn tại.
            ConflictError: Danh mục đang được tin báo sử dụng.
        """
        await self._categories.delete(category_id)

    async def list_locations(
        self,
        offset: int = 0,
        limit: int = 20,
        keyword: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[Location], int]:
        """Lấy danh sách địa điểm (xem CatalogItemService.list_items).

        Input:
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            keyword (str | None): Từ khóa tìm kiếm.
            is_active (bool | None): Lọc theo trạng thái.
        Output:
            tuple[list[Location], int]: (danh sách của trang, tổng số khớp bộ lọc).
        """
        return await self._locations.list_items(
            offset=offset, limit=limit, keyword=keyword, is_active=is_active
        )

    async def get_location(self, location_id: UUID, is_admin: bool = False) -> Location:
        """Lấy địa điểm theo ID (xem CatalogItemService.get).

        Input:
            location_id (UUID): ID địa điểm.
            is_admin (bool): Người gọi có phải ADMIN không.
        Output:
            Location: Bản ghi tìm thấy.
        Raises:
            NotFoundError: Địa điểm không tồn tại, hoặc đã ngưng hoạt động mà người gọi không phải ADMIN.
        """
        return await self._locations.get(location_id, is_admin=is_admin)

    async def create_location(self, data: LocationCreate) -> Location:
        """Tạo địa điểm mới (xem CatalogItemService.create).

        Input:
            data (LocationCreate): Tên và mô tả.
        Output:
            Location: Bản ghi vừa tạo.
        Raises:
            ConflictError: Tên đã tồn tại.
        """
        return await self._locations.create(data)

    async def update_location(self, location_id: UUID, data: LocationUpdate) -> Location:
        """Cập nhật toàn bộ địa điểm (xem CatalogItemService.update).

        Input:
            location_id (UUID): ID địa điểm.
            data (LocationUpdate): Tên, mô tả và trạng thái mới.
        Output:
            Location: Bản ghi sau khi cập nhật.
        Raises:
            NotFoundError: Địa điểm không tồn tại.
            ConflictError: Tên mới bị trùng.
        """
        return await self._locations.update(location_id, data)

    async def patch_location(self, location_id: UUID, data: LocationPatch) -> Location:
        """Cập nhật một phần địa điểm (xem CatalogItemService.patch).

        Input:
            location_id (UUID): ID địa điểm.
            data (LocationPatch): Các trường cần thay đổi.
        Output:
            Location: Bản ghi sau khi cập nhật.
        Raises:
            NotFoundError: Địa điểm không tồn tại.
            ConflictError: Tên mới bị trùng.
        """
        return await self._locations.patch(location_id, data)

    async def delete_location(self, location_id: UUID) -> None:
        """Xóa vĩnh viễn địa điểm (xem CatalogItemService.delete).

        Input:
            location_id (UUID): ID địa điểm.
        Output:
            None.
        Raises:
            NotFoundError: Địa điểm không tồn tại.
            ConflictError: Địa điểm đang được tin báo sử dụng.
        """
        await self._locations.delete(location_id)
