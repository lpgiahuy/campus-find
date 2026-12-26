from collections.abc import Callable
from functools import lru_cache
from typing import Annotated, TypeVar
from uuid import UUID

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token
from app.db.models import User
from app.db.session import get_db
from app.modules.users.repository import UserRepository
from app.shared.enums import UserRole
from app.shared.schemas import MAX_PAGE, PaginationParams

T = TypeVar("T")

# auto_error=False: tự ném UnauthorizedError để lỗi 401 đúng chuẩn ApiErrorResponse.
bearer_scheme = HTTPBearer(auto_error=False)

# scope="function": get_db commit xong mới gửi response, nên commit lỗi sẽ trả 500 thay vì 2xx.
# Luôn dùng chung alias này: khác scope thì FastAPI tạo session riêng trong cùng request.
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]


# get_service(X) chỉ tạo và trả về hàm dependency, chưa khởi tạo X.
# Khi có request: FastAPI chạy get_db (mở session) -> gọi _get_service(db) -> nhận X(db).
# lru_cache: nhớ kết quả, gọi lại với cùng service thì trả về hàm cũ, không tạo hàm mới.
@lru_cache
def get_service(service_cls: type[T]) -> Callable[[AsyncSession], T]:
    """Factory tạo dependency khởi tạo Service và tự inject DB session.

    Cách dùng trong router: service: MyService = Depends(get_service(MyService)).

    Input:
        service_cls (type[T]): Lớp Service cần khởi tạo, nhận AsyncSession trong constructor.
    Output:
        Callable[[AsyncSession], T]: Hàm dependency trả về instance của service_cls
        (được cache theo service_cls).
    """

    # FastAPI gọi hàm này ở MỖI request (không phải lúc server khởi động).
    def _get_service(db: DbSession) -> T:
        """Dependency nội bộ khởi tạo service với session của request hiện tại.

        Input:
            db (AsyncSession): Session DB được FastAPI inject từ get_db.
        Output:
            T: Instance của service_cls.
        """
        # FastAPI đã chạy get_db trước để có db, ở đây chỉ việc tạo service,
        # ví dụ UserService(db), rồi FastAPI đưa nó vào tham số của hàm API
        return service_cls(db)
    # Chỉ trả về hàm, chưa gọi: get_service(UserService) chưa tạo UserService nào.
    # Route khai báo Depends(hàm này), nên mỗi khi có request FastAPI mới gọi nó để tạo UserService (ví dụ)/ hoặc các service khác.
    return _get_service


def get_pagination(
    page: int = Query(
        default=1, ge=1, le=MAX_PAGE, description="Số thứ tự trang (bắt đầu từ 1)"
    ),
    page_size: int = Query(
        default=20, ge=1, le=100, description="Số bản ghi mỗi trang (tối đa 100)"
    ),
) -> PaginationParams:
    """Dependency đọc và validate tham số phân trang từ query string.

    Input:
        page (int): Số thứ tự trang, từ 1 đến MAX_PAGE.
        page_size (int): Số bản ghi mỗi trang, từ 1 đến 100.
    Output:
        PaginationParams: Đối tượng chứa page, page_size và offset tương ứng.
    """
    return PaginationParams(page=page, page_size=page_size)


async def get_current_user(
    # bearer_scheme: đọc token từ header "Authorization: Bearer abc123"
    # HTTPAuthorizationCredentials: object chứa kết quả, gồm scheme="Bearer" và credentials="abc123" (token)
    # Không gửi token thì là None
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    db: DbSession,
) -> User:
    """Dependency bắt buộc đăng nhập: giải mã JWT và đọc lại user từ DB.

    Đọc lại từ DB để tài khoản vừa bị khóa mất quyền ngay, không chờ token hết hạn.

    Input:
        credentials (HTTPAuthorizationCredentials | None): Header Authorization dạng Bearer.
        db (AsyncSession): Session DB của request.
    Output:
        User: Người dùng đang đăng nhập và còn hoạt động.
    Raises:
        UnauthorizedError: Thiếu token, token sai/hết hạn hoặc user không tồn tại.
        ForbiddenError: Tài khoản đã bị khóa.
    """
    if credentials is None:
        raise UnauthorizedError()
    payload = decode_token(credentials.credentials)
    try:
        user_id = UUID(payload["sub"])
    except ValueError as exc:
        raise UnauthorizedError("Token không hợp lệ hoặc đã hết hạn") from exc
    user = await UserRepository(db).get_by_id(user_id)
    if user is None:
        raise UnauthorizedError("Token không hợp lệ hoặc đã hết hạn")
    if not user.is_active:
        raise ForbiddenError("Tài khoản đã bị khóa")
    return user


async def get_optional_current_user(
    # bearer_scheme: đọc token từ header "Authorization: Bearer abc123"
    # HTTPAuthorizationCredentials: object chứa kết quả, gồm scheme="Bearer" và credentials="abc123" (token)
    # Không gửi token thì là None
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    db: DbSession,
) -> User | None:
    """Dependency đăng nhập tùy chọn: trả về user nếu token hợp lệ, ngược lại trả về None.

    Dùng cho các API công khai nhưng hiển thị thêm dữ liệu khi người xem đã đăng nhập.

    Input:
        credentials (HTTPAuthorizationCredentials | None): Header Authorization dạng Bearer.
        db (AsyncSession): Session DB của request.
    Output:
        User | None: User đang hoạt động, hoặc None nếu không có/không hợp lệ token
        hoặc tài khoản bị khóa.
    """
    # Không có token = khách, vẫn được xem API công khai nên không báo lỗi
    if credentials is None:
        return None
    try:
        # Kiểm tra token thật và còn hạn, rồi lấy thông tin bên trong. VD: {"sub": "3f2a...", "role": "USER", ...}
        payload = decode_token(credentials.credentials)
        # sub (subject) = ID user, được cất vào token lúc đăng nhập; đổi từ chuỗi về UUID để tìm trong DB
        user_id = UUID(payload["sub"])
    except Exception:
        # Token giả hoặc hết hạn: cũng coi như khách
        return None
    user = await UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        return None
    return user


async def require_admin(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Dependency bắt buộc người gọi có vai trò ADMIN.

    Input:
        user (User): Người dùng đã đăng nhập (từ get_current_user).
    Output:
        User: Chính user đó nếu là ADMIN.
    Raises:
        ForbiddenError: User không phải ADMIN.
    """
    if user.role != UserRole.ADMIN:
        raise ForbiddenError()
    return user


def ensure_owner_or_admin(user: User, owner_id: UUID) -> None:
    """Kiểm tra quyền: chỉ chủ sở hữu tài nguyên hoặc ADMIN được thao tác.

    Input:
        user (User): Người dùng đang thực hiện thao tác.
        owner_id (UUID): ID chủ sở hữu tài nguyên.
    Output:
        None.
    Raises:
        ForbiddenError: User không phải chủ sở hữu và không phải ADMIN.
    """
    if user.role != UserRole.ADMIN and user.id != owner_id:
        raise ForbiddenError()
