from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.db.models import Category, Location
from app.modules.catalog.repository import CategoryRepository, LocationRepository
from app.modules.catalog.schemas import (
    CategoryCreate,
    CategoryPatch,
    CategoryUpdate,
    LocationCreate,
    LocationPatch,
    LocationUpdate,
)
from app.shared.service import BaseService
from app.shared.utils import handle_unique_violation


class CatalogService(BaseService):
    """Service nghiệp vụ quản lý danh mục đồ vật và địa điểm: liệt kê, xem, tạo,
    cập nhật và xóa; chặn trùng tên và chặn xóa khi đang được tin báo sử dụng.
    """
    def __init__(self, db: AsyncSession):
        """Khởi tạo service với repository danh mục và địa điểm.

        Input:
            db (AsyncSession): Session DB của request.
        Output:
            None.
        """
        super().__init__(db)
        self.categories = CategoryRepository(db)
        self.locations = LocationRepository(db)

    async def list_categories(
        self,
        offset: int = 0,
        limit: int = 20,
        keyword: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[Category], int]:
        """Lấy danh sách danh mục có tìm kiếm, lọc và phân trang.

        Input:
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            keyword (str | None): Từ khóa tìm kiếm.
            is_active (bool | None): Lọc theo trạng thái.
        Output:
            tuple[list[Category], int]: (danh sách danh mục, tổng số khớp bộ lọc).
        """
        return await self.categories.list_categories(
            keyword=keyword,
            is_active=is_active,
            offset=offset,
            limit=limit,
        )

    async def get_category(self, category_id: UUID, is_admin: bool = False) -> Category:
        """Lấy danh mục theo ID; danh mục ngưng hoạt động chỉ trả về cho ADMIN.

        Input:
            category_id (UUID): ID danh mục.
            is_admin (bool): Người gọi có phải ADMIN không.
        Output:
            Category: Danh mục tìm thấy.
        Raises:
            NotFoundError: Không tồn tại, hoặc đã ngưng hoạt động mà người gọi không phải ADMIN.
        """
        category = await self.categories.get_by_id(category_id)
        if not category or (not category.is_active and not is_admin):
            raise NotFoundError("Danh mục không tồn tại")
        return category

    async def create_category(self, data: CategoryCreate) -> Category:
        """Tạo danh mục mới.

        Input:
            data (CategoryCreate): Tên và mô tả.
        Output:
            Category: Danh mục vừa tạo.
        Raises:
            ConflictError: Tên đã tồn tại (không phân biệt hoa thường).
        """
        category = Category(
            name=data.name,
            description=data.description,
        )
        async with handle_unique_violation("Tên danh mục đã tồn tại trong hệ thống"):
            await self.categories.create(category)
        await self.db.refresh(category)
        return category

    async def update_category(
        self, category_id: UUID, data: CategoryUpdate
    ) -> Category:
        """Cập nhật toàn bộ thông tin danh mục.

        Input:
            category_id (UUID): ID danh mục.
            data (CategoryUpdate): Tên, mô tả và trạng thái mới.
        Output:
            Category: Danh mục sau khi cập nhật.
        Raises:
            NotFoundError: Danh mục không tồn tại.
            ConflictError: Tên mới trùng với danh mục khác.
        """
        category = await self.get_category(category_id, is_admin=True)
        category.name = data.name
        category.description = data.description
        category.is_active = data.is_active
        async with handle_unique_violation("Tên danh mục đã tồn tại trong hệ thống"):
            await self.db.flush()
        await self.db.refresh(category)
        return category

    async def patch_category(self, category_id: UUID, data: CategoryPatch) -> Category:
        """Cập nhật một phần danh mục (chỉ các trường được gửi).

        Input:
            category_id (UUID): ID danh mục.
            data (CategoryPatch): Các trường cần thay đổi.
        Output:
            Category: Danh mục sau khi cập nhật.
        Raises:
            NotFoundError: Danh mục không tồn tại.
            ConflictError: Tên mới trùng với danh mục khác.
        """
        category = await self.get_category(category_id, is_admin=True)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(category, field, value)
        async with handle_unique_violation("Tên danh mục đã tồn tại trong hệ thống"):
            await self.db.flush()
        await self.db.refresh(category)
        return category

    async def delete_category(self, category_id: UUID) -> None:
        """Xóa vĩnh viễn danh mục.

        Input:
            category_id (UUID): ID danh mục.
        Output:
            None.
        Raises:
            NotFoundError: Danh mục không tồn tại.
            ConflictError: Danh mục đang được tin báo sử dụng (nên chuyển is_active=False).
        """
        category = await self.get_category(category_id, is_admin=True)
        try:
            await self.categories.delete(category)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise ConflictError(
                    "Danh mục đang được sử dụng trong các tin báo thất lạc, không thể xóa vĩnh viễn. "
                    "Vui lòng chuyển trạng thái sang ngưng hoạt động (is_active=False)."
                ) from exc
            raise

    async def list_locations(
        self,
        offset: int = 0,
        limit: int = 20,
        keyword: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[Location], int]:
        """Lấy danh sách địa điểm có tìm kiếm, lọc và phân trang.

        Input:
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
            keyword (str | None): Từ khóa tìm kiếm.
            is_active (bool | None): Lọc theo trạng thái.
        Output:
            tuple[list[Location], int]: (danh sách địa điểm, tổng số khớp bộ lọc).
        """
        return await self.locations.list_locations(
            keyword=keyword,
            is_active=is_active,
            offset=offset,
            limit=limit,
        )

    async def get_location(self, location_id: UUID, is_admin: bool = False) -> Location:
        """Lấy địa điểm theo ID; địa điểm ngưng hoạt động chỉ trả về cho ADMIN.

        Input:
            location_id (UUID): ID địa điểm.
            is_admin (bool): Người gọi có phải ADMIN không.
        Output:
            Location: Địa điểm tìm thấy.
        Raises:
            NotFoundError: Không tồn tại, hoặc đã ngưng hoạt động mà người gọi không phải ADMIN.
        """
        location = await self.locations.get_by_id(location_id)
        if not location or (not location.is_active and not is_admin):
            raise NotFoundError("Địa điểm không tồn tại")
        return location

    async def create_location(self, data: LocationCreate) -> Location:
        """Tạo địa điểm mới.

        Input:
            data (LocationCreate): Tên và mô tả.
        Output:
            Location: Địa điểm vừa tạo.
        Raises:
            ConflictError: Tên đã tồn tại (không phân biệt hoa thường).
        """
        location = Location(
            name=data.name,
            description=data.description,
        )
        async with handle_unique_violation("Tên địa điểm đã tồn tại trong hệ thống"):
            await self.locations.create(location)
        await self.db.refresh(location)
        return location

    async def update_location(
        self, location_id: UUID, data: LocationUpdate
    ) -> Location:
        """Cập nhật toàn bộ thông tin địa điểm.

        Input:
            location_id (UUID): ID địa điểm.
            data (LocationUpdate): Tên, mô tả và trạng thái mới.
        Output:
            Location: Địa điểm sau khi cập nhật.
        Raises:
            NotFoundError: Địa điểm không tồn tại.
            ConflictError: Tên mới trùng với địa điểm khác.
        """
        location = await self.get_location(location_id, is_admin=True)
        location.name = data.name
        location.description = data.description
        location.is_active = data.is_active
        async with handle_unique_violation("Tên địa điểm đã tồn tại trong hệ thống"):
            await self.db.flush()
        await self.db.refresh(location)
        return location

    async def patch_location(self, location_id: UUID, data: LocationPatch) -> Location:
        """Cập nhật một phần địa điểm (chỉ các trường được gửi).

        Input:
            location_id (UUID): ID địa điểm.
            data (LocationPatch): Các trường cần thay đổi.
        Output:
            Location: Địa điểm sau khi cập nhật.
        Raises:
            NotFoundError: Địa điểm không tồn tại.
            ConflictError: Tên mới trùng với địa điểm khác.
        """
        location = await self.get_location(location_id, is_admin=True)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(location, field, value)
        async with handle_unique_violation("Tên địa điểm đã tồn tại trong hệ thống"):
            await self.db.flush()
        await self.db.refresh(location)
        return location

    async def delete_location(self, location_id: UUID) -> None:
        """Xóa vĩnh viễn địa điểm.

        Input:
            location_id (UUID): ID địa điểm.
        Output:
            None.
        Raises:
            NotFoundError: Địa điểm không tồn tại.
            ConflictError: Địa điểm đang được tin báo sử dụng (nên chuyển is_active=False).
        """
        location = await self.get_location(location_id, is_admin=True)
        try:
            await self.locations.delete(location)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise ConflictError(
                    "Địa điểm đang được sử dụng trong các tin báo thất lạc, không thể xóa vĩnh viễn. "
                    "Vui lòng chuyển trạng thái sang ngưng hoạt động (is_active=False)."
                ) from exc
            raise
