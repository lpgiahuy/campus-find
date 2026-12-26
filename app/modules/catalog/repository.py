from abc import ABC

from app.db.models import Category, Location
from app.shared.repository import ModelType, SearchableRepository


class CatalogItemRepository(SearchableRepository[ModelType], ABC):
    """Repository trừu tượng cho các bảng danh mục dùng chung cấu trúc tên, mô tả, is_active."""

    def _search_columns(self) -> tuple:
        """Tìm từ khóa trong tên và mô tả.

        Input:
            Không có.
        Output:
            tuple: Các cột được tìm.
        """
        return self.model.name, self.model.description

    def _default_order(self):
        """Sắp xếp theo tên tăng dần.

        Input:
            Không có.
        Output:
            Biểu thức ORDER BY của SQLAlchemy.
        """
        return self.model.name.asc()

    async def list_items(
        self,
        keyword: str | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[ModelType], int]:
        """Tìm kiếm và lọc theo trạng thái, có phân trang.

        Input:
            keyword (str | None): Từ khóa tìm trong tên và mô tả (ILIKE).
            is_active (bool | None): Lọc theo trạng thái; None để lấy tất cả.
            offset (int): Số bản ghi bỏ qua.
            limit (int): Số bản ghi tối đa.
        Output:
            tuple[list[ModelType], int]: (bản ghi của trang, tổng số khớp bộ lọc).
        """
        filters = []
        if is_active is not None:
            filters.append(self.model.is_active == is_active)
        return await self._search(*filters, keyword=keyword, offset=offset, limit=limit)


class CategoryRepository(CatalogItemRepository[Category]):
    """Repository truy cập bảng categories."""

    def _get_model(self) -> type[Category]:
        """Repository quản lý model Category.

        Input:
            Không có.
        Output:
            type[Category]: Lớp model.
        """
        return Category


class LocationRepository(CatalogItemRepository[Location]):
    """Repository truy cập bảng locations."""

    def _get_model(self) -> type[Location]:
        """Repository quản lý model Location.

        Input:
            Không có.
        Output:
            type[Location]: Lớp model.
        """
        return Location
