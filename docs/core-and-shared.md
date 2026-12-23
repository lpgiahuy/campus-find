# Core và Shared: phần dùng chung cho mọi module

> **Đọc nhanh.** `app/core/` chứa hạ tầng: cấu hình, đăng nhập (JWT), dependency của FastAPI, xử lý lỗi, logging. `app/shared/` chứa lớp cha và tiện ích mà mọi module kế thừa: `BaseRepository`, `BaseService`, schema response chuẩn, enum, hàm validate. `app/db/` chứa kết nối database và model. Nắm vững ba thư mục này thì đọc module nào cũng thấy quen.

## 1. Cấu hình: `app/core/config.py`

Class `Settings` (pydantic-settings) đọc biến môi trường từ file `.env`. Dùng ở mọi nơi qua `from app.core.config import settings`.

| Biến | Bắt buộc | Ý nghĩa |
| :--- | :---: | :--- |
| `DATABASE_URL` | Có | Dạng `postgresql+asyncpg://user:pass@host:5432/db`. Server dùng driver async. |
| `JWT_SECRET_KEY` | Có | Khoá ký token. Đổi khoá thì mọi token cũ mất hiệu lực. |
| `SYNC_DATABASE_URL` | Không | Bỏ trống thì tự suy ra từ `DATABASE_URL` (đổi sang `psycopg2`), dùng cho Alembic và các script. |
| `APP_NAME`, `APP_ENV`, `DEBUG` | Không | `DEBUG=True` thì in câu SQL ra log. |
| `API_V1_PREFIX` | Không | Mặc định `/api/v1`. |
| `BACKEND_CORS_ORIGINS` | Không | Danh sách origin được gọi API từ trình duyệt. |

Mẫu đầy đủ nằm ở [`.env.example`](../.env.example).

## 2. Kết nối database: `app/db/session.py`

- `async_engine`: một engine dùng chung cho cả ứng dụng.
- `get_db()`: dependency tạo một `AsyncSession` cho **mỗi request**.

Một request là **một transaction**:

```python
async with async_session_maker() as session:
    try:
        yield session          # controller/service chạy ở đây
        await session.commit() # không có lỗi → commit
    except Exception:
        await session.rollback()  # có lỗi → huỷ toàn bộ
        raise
```

Hệ quả khi viết code:

- Service và repository **không gọi `commit()`**, chỉ gọi `flush()` khi cần database thực thi ngay (để lấy id, để bắt lỗi UNIQUE…).
- Nếu service ném lỗi giữa chừng, mọi thứ đã ghi trong request đó đều bị huỷ. Ví dụ, bàn giao ghi 4 bảng; một bảng lỗi thì cả 4 không đổi.
- Sau khi ghi, gọi `await self.db.refresh(obj)` để đọc lại các giá trị database tự sinh (`id`, `created_at`, `updated_at` do trigger đặt).

## 3. Đăng nhập: `app/core/security.py`

| Hàm | Việc làm |
| :--- | :--- |
| `hash_password(pw)` / `verify_password(pw, hash)` | Băm / kiểm tra mật khẩu bằng `pwdlib` (argon2). |
| `create_access_token(user_id, role)` | Tạo JWT HS256, hạn **60 phút**, payload `{"sub": user_id, "role": role, "exp": ...}`. |
| `decode_token(token)` | Giải mã; token sai hoặc hết hạn → `UnauthorizedError` (401). |
| `DUMMY_PASSWORD_HASH` | Dùng khi email không tồn tại, để thời gian phản hồi giống hệt lúc sai mật khẩu (kẻ gian không đoán được email nào có thật). |

## 4. Dependency: `app/core/dependencies.py`

Đây là các hàm FastAPI tự gọi trước khi vào controller (qua `Depends(...)`).

| Dependency | Dùng khi | Kết quả |
| :--- | :--- | :--- |
| `get_service(MyService)` | Cần service trong controller | Tạo `MyService(db)` với session của request. |
| `get_current_user` | Endpoint bắt buộc đăng nhập | `User` đọc lại từ DB. Không có token → 401; tài khoản bị khoá → 403. |
| `get_optional_current_user` | Endpoint ai cũng xem được nhưng chủ tin thấy nhiều hơn | `User` hoặc `None`. Token sai coi như khách, không báo lỗi. |
| `require_admin` | Endpoint chỉ ADMIN | `User` là ADMIN, nếu không thì 403. |
| `get_pagination` | API danh sách | `PaginationParams(page, page_size)`, `page_size` tối đa 100. |
| `ensure_owner_or_admin(user, owner_id)` | Hàm thường, gọi trong code | Không phải chủ và không phải ADMIN → 403. |

Vì sao `get_current_user` đọc lại user từ database thay vì tin luôn token? Để khi ADMIN khoá một tài khoản thì tài khoản đó mất quyền **ngay lập tức**, không phải đợi token hết hạn.

Ví dụ một endpoint đầy đủ:

```python
@router.get("/{id}", response_model=ApiResponse[UserRead])
async def get_user_by_id(
    id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_service(UserService))],
):
    ensure_owner_or_admin(current_user, id)
    user = await service.get_user_by_id(id)
    return ApiResponse(data=UserRead.model_validate(user))
```

## 5. Lỗi: `app/core/exceptions.py`

Trong service, **ném exception** thay vì tự trả response lỗi. Bộ xử lý tập trung sẽ biến exception thành JSON chuẩn.

| Exception | HTTP | `code` | Dùng khi |
| :--- | :---: | :--- | :--- |
| `NotFoundError` | 404 | `RESOURCE_NOT_FOUND` | Không tìm thấy bản ghi. |
| `UnauthorizedError` | 401 | `UNAUTHORIZED` | Chưa đăng nhập, token sai/hết hạn, sai mật khẩu. |
| `ForbiddenError` | 403 | `FORBIDDEN` | Đã đăng nhập nhưng không đủ quyền. |
| `ConflictError` | 409 | `RESOURCE_CONFLICT` | Trùng dữ liệu, hoặc trạng thái hiện tại không cho phép thao tác. |
| `BusinessLogicError` | 400 | `BUSINESS_RULE_VIOLATION` | Vi phạm quy tắc nghiệp vụ (ví dụ claim tin của chính mình). |
| *(Pydantic)* | 422 | `VALIDATION_ERROR` | Body/query sai kiểu, thiếu trường, sai độ dài. |
| *(lỗi khác)* | 500 | `INTERNAL_SERVER_ERROR` | Lỗi chưa lường trước; chi tiết chỉ in ra log server. |

Mọi response lỗi có cùng dạng:

```json
{
  "success": false,
  "error": {
    "code": "RESOURCE_CONFLICT",
    "message": "Email đã được sử dụng",
    "details": null
  }
}
```

Với lỗi 422, `details` là danh sách `{field, message, type}`, ví dụ `"field": "body -> email"`.

Trên Swagger, mọi lỗi được mô tả chung ở một mục **`4XX`** với schema `ApiErrorResponse` (khai báo trong `app/api/v1/router.py`), thay cho mẫu 422 mặc định của FastAPI vốn khác với lỗi thật.

**Phân biệt 400 và 409:** 409 khi thao tác hợp lệ nhưng *thời điểm này* không làm được (tin đã đóng, claim đã duyệt rồi). 400 khi thao tác sai về bản chất, làm lúc nào cũng sai (tự claim tin của mình, chọn danh mục đã ngừng dùng).

## 6. Logging: `app/core/logging.py`

`setup_logging()` chạy lúc khởi động. Bộ lọc `SafeLogFilter` tự che `password`, `token`, `secret`, `Authorization: Bearer ...` trong log. Trong code dùng như sau:

```python
import logging
logger = logging.getLogger(__name__)
logger.info("...")
```

## 7. Response chuẩn: `app/shared/schemas.py`

| Schema | Dùng cho |
| :--- | :--- |
| `BaseSchema` | Lớp cha của **mọi** schema. Bật `from_attributes` (đọc thẳng từ object SQLAlchemy) và tự `strip()` khoảng trắng ở mọi chuỗi. |
| `ApiResponse[T]` | Response thành công: `{"success": true, "message": "...", "data": T}`. |
| `PaginatedResponse[T]` | Như trên, `data` là `PaginatedData[T]`. |
| `PaginatedData[T]` | `{items, total, page, page_size, total_pages}`. |
| `PaginationParams` | `page`, `page_size`, kèm property `offset`. |

Mẫu trả danh sách có phân trang (lặp lại ở nhiều controller):

```python
return PaginatedResponse(data=PaginatedData(
    items=[CategoryRead.model_validate(x) for x in items],
    total=total,
    page=pagination.page,
    page_size=pagination.page_size,
    total_pages=calculate_total_pages(total, pagination.page_size),
))
```

## 8. Lớp cha: `app/shared/repository.py`, `app/shared/service.py`

**`BaseRepository[Model]`** cung cấp sẵn:

| Hàm | Việc làm |
| :--- | :--- |
| `get_by_id(id)` | Trả object hoặc `None`. |
| `list(offset, limit)` | Trả `(items, total)`. |
| `create(obj)` | `add` + `flush`, trả lại obj (đã có `id`). |
| `delete(obj)` | `delete` + `flush`. |

Repository con kế thừa và thêm các câu query riêng:

```python
class UserRepository(BaseRepository[User]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, User)

    async def get_by_email(self, email: str) -> User | None: ...
```

**`BaseService`** chỉ lưu `self.db`. Service con tự tạo các repository mình cần trong `__init__`.

## 9. Enum: `app/shared/enums.py`

`UserRole`, `LostReportStatus`, `FoundReportStatus`, `ClaimStatus`, `HandoverMethod`, `MatchLevel`, `SortOrder`. Tất cả là `StrEnum`, nên so sánh trực tiếp với chuỗi trong database được (`user.role == UserRole.ADMIN`).

Thêm giá trị mới vào enum trạng thái thì phải sửa **cả** CHECK constraint trong database (bằng migration mới), nếu không database sẽ từ chối giá trị đó.

## 10. Tiện ích: `app/shared/utils.py`

| Hàm | Việc làm |
| :--- | :--- |
| `normalize_vietnamese_text(text, preserve_newlines=False)` | Chuẩn hoá Unicode NFC và gộp khoảng trắng. Dùng trước khi **lưu** chữ người dùng nhập. |
| `validate_full_name(value)` | Họ tên 1–150 ký tự; cấm ký tự ẩn/điều khiển và `<` `>`. |
| `validate_vietnamese_title(value, field_name, min_len, max_len)` | Tên danh mục/địa điểm: chỉ chữ tiếng Việt, số và vài dấu `' - . , / ( ) _ &`. |
| `reject_null(value)` | Dùng trong schema PATCH: báo lỗi khi client gửi `null` cho trường bắt buộc. Không gửi trường đó thì vẫn là "không đổi". |
| `escape_like_term(term)` | Thoát `%` `_` `\` trước khi đưa vào `ILIKE` (người dùng gõ `%` không làm khớp mọi thứ). |
| `calculate_total_pages(total, page_size)` | Tính số trang. |
| `handle_unique_violation(message)` | Context manager: bắt lỗi UNIQUE của PostgreSQL (mã `23505`) rồi đổi thành `ConflictError(message)`. |

Mẫu dùng `handle_unique_violation`, xử lý được cả khi hai request chạy cùng lúc:

```python
async with handle_unique_violation("Tên danh mục đã tồn tại trong hệ thống"):
    await self.categories.create(category)
```

> Đừng nhầm `normalize_vietnamese_text` (giữ dấu, dùng để **lưu**) với `normalize()` trong `matching/engine/normalizer.py` (bỏ dấu, chữ thường, chỉ dùng để **so khớp**, không bao giờ lưu).

## 11. Dữ liệu mẫu trên Swagger: `app/shared/examples.py`

Chứa các ID và body điền sẵn, lấy theo bộ dữ liệu demo, để mở Swagger là bấm **Execute** được. Controller dùng như sau:

```python
id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})]
data: Annotated[ClaimCreate, Body(examples=[examples.CLAIM_CREATE])]
```

- Với ID trên đường dẫn phải dùng `json_schema_extra`, vì Swagger UI không điền sẵn từ `Path(examples=[...])`.
- Các endpoint `DELETE` cố ý không có mẫu, để tránh bấm nhầm xoá dữ liệu thật.
- [`scripts/demo_db.py`](../scripts/README.md#demo_db-làm-sạch-để-demo-rồi-khôi-phục) dùng chung các ID này. Đổi ID ở đây thì lệnh `clean` cũng theo.
