# Viết thêm tính năng: hướng dẫn từng bước

> **Đọc nhanh.** Hầu hết tính năng mới đều đi theo cùng một đường: **schema → service → controller → (đăng ký router) → test**. Nếu cần thêm cột hoặc bảng thì thêm **migration** trước tiên. File này đi qua một ví dụ có thật trong dự án, sau đó là checklist cho trường hợp tạo hẳn một module mới.

Nên đọc [architecture.md](architecture.md) và [core-and-shared.md](core-and-shared.md) trước.

## Ví dụ: ADMIN đánh dấu claim "đang xem xét"

Trạng thái `UNDER_REVIEW` đã có trong enum và database, nhưng chưa có API nào dùng tới (xem [claims.md](modules/claims.md#vòng-đời-trạng-thái)). Ta thêm:

```
POST /api/v1/claims/{id}/review   (ADMIN)   PENDING → UNDER_REVIEW
```

### Bước 0: cần đổi database không?

Không. Cột `status` đã cho phép giá trị `UNDER_REVIEW` (CHECK `ck_claim_status`). Nếu tính năng cần cột hoặc bảng mới, làm theo [database.md › Khi cần đổi cấu trúc bảng](database.md#khi-cần-đổi-cấu-trúc-bảng) trước.

### Bước 1: schema

Endpoint không có body, và response dùng lại `ClaimPrivate`, nên không phải thêm gì. Nếu cần body, thêm một class vào `app/modules/claims/schemas.py`:

```python
class ClaimReview(BaseSchema):
    model_config = ConfigDict(extra="forbid")   # từ chối trường lạ
    review_note: str | None = Field(default=None, max_length=2000)
```

### Bước 2: service (quy tắc nghiệp vụ)

Thêm vào `ClaimService` trong `app/modules/claims/service.py`. Dùng lại đúng những hàm có sẵn:

```python
async def start_review(self, claim_id: UUID, admin: User) -> ClaimPrivate:
    # Khoá tin nhặt → tin mất → claim, kiểm tra ADMIN không phải một bên,
    # claim đang PENDING, tin nhặt còn OPEN.
    claim, _, _ = await self.lock_for_decision(claim_id, admin, {ClaimStatus.PENDING})
    claim.status = ClaimStatus.UNDER_REVIEW
    return await self._read(claim, admin)   # flush + refresh + dựng response
```

Những điều đã có sẵn mà không phải viết lại:

- Không tìm thấy claim → `NotFoundError` (404), có sẵn trong `lock_for_decision`.
- Sai trạng thái → `ConflictError` (409), có sẵn trong `_ensure_status`.
- Không `commit()`: `get_db` sẽ commit khi request kết thúc thành công.

### Bước 3: controller (endpoint)

Thêm vào `app/modules/claims/controller.py`, đặt cạnh `approve_claim` cho dễ tìm:

```python
@router.post(
    "/{id}/review",
    response_model=ApiResponse[ClaimPrivate],
    summary="Bắt đầu xem xét yêu cầu (ADMIN, khi PENDING)",
)
async def review_claim(
    id: Annotated[UUID, Path(json_schema_extra={"example": examples.CLAIM_ID})],
    admin: Admin,
    service: Service,
):
    return ApiResponse(message="Đã chuyển sang đang xem xét", data=await service.start_review(id, admin))
```

`Admin` và `Service` là các alias đã khai báo ở đầu file (`Depends(require_admin)`, `Depends(get_service(ClaimService))`). Quyền ADMIN được kiểm tra ngay tại đây.

`json_schema_extra` điền sẵn ID trên Swagger. Endpoint có body thì thêm mẫu vào `app/shared/examples.py` rồi dùng `Body(examples=[...])`, xem [core-and-shared.md](core-and-shared.md#11-dữ-liệu-mẫu-trên-swagger-appsharedexamplespy).

### Bước 4: đăng ký router

Không cần, vì router `claims` đã được gắn trong `app/api/v1/router.py`. Chỉ khi tạo **router mới** mới phải thêm `api_v1_router.include_router(...)`.

### Bước 5: thử trên Swagger

```powershell
uvicorn app.main:app --reload
```

Mở <http://localhost:8000/docs>, đăng nhập bằng `admin1@example.com` (xem README), tìm endpoint mới rồi bấm **Try it out**.

### Bước 6: test

- **Test API** (thêm vào `tests/integration/test_claims_api.py`): giả lập `service.start_review` rồi kiểm tra `200`; `401` khi không có token; `403` khi là USER.
- **Test với database** (thêm vào `tests/integration/test_claims_db.py`): `PENDING` → `UNDER_REVIEW` thành công; gọi lần hai → `ConflictError`; ADMIN là claimant → `ForbiddenError`; sau đó vẫn `approve` được (vì `UNDER_REVIEW` thuộc `ACTIVE`).

```powershell
python -m pytest tests/integration/test_claims_api.py tests/integration/test_claims_db.py tests/integration/test_swagger_examples.py
```

### Bước 7: cập nhật tài liệu

Thêm endpoint vào bảng trong [modules/claims.md](modules/claims.md) và sửa sơ đồ trạng thái.

## Checklist khi tạo một module mới

Giả sử thêm module `feedback` (người dùng góp ý):

1. **Model + migration:** thêm `class Feedback(Base)` vào `app/db/models.py`; tạo `alembic/versions/0006_feedback.py` với `upgrade()` / `downgrade()`.
2. **Thư mục** `app/modules/feedback/` gồm `__init__.py`, `schemas.py`, `repository.py`, `service.py`, `controller.py`.
3. **Schema:** `FeedbackCreate` (kế thừa `BaseSchema`, `extra="forbid"`) và `FeedbackRead`.
4. **Repository:** `class FeedbackRepository(BaseRepository[Feedback])`; chỉ viết thêm query mà `get_by_id` / `list` / `create` chưa có.
5. **Service:** `class FeedbackService(BaseService)`, tạo repository trong `__init__`; ném exception từ `app/core/exceptions.py`.
6. **Controller:** `router = APIRouter(prefix="/feedback", tags=["Feedback"])`; dùng `get_current_user` / `require_admin`, `get_service(FeedbackService)`, `get_pagination`; trả `ApiResponse` / `PaginatedResponse`; thêm dữ liệu mẫu vào `app/shared/examples.py`.
7. **Đăng ký** trong `app/api/v1/router.py`:
   ```python
   from app.modules.feedback.controller import router as feedback_router
   api_v1_router.include_router(feedback_router)
   ```
8. **Test:** `tests/integration/test_feedback_api.py`, và test database nếu có quy tắc phức tạp.
9. **Tài liệu:** tạo `docs/modules/feedback.md` theo khung của các file khác, thêm vào [README.md](README.md) của thư mục docs.

## Những lỗi hay gặp

| Triệu chứng | Nguyên nhân thường gặp |
| :--- | :--- |
| Dữ liệu không được lưu | Ném exception ở đâu đó làm `get_db` rollback; hoặc chạy script ngoài request mà quên `commit()`. |
| Response thiếu `updated_at` mới hoặc `id` là `None` | Quên `await self.db.flush()` / `await self.db.refresh(obj)` sau khi ghi. |
| `422` dù body "trông đúng" | Gửi trường không có trong schema (`extra="forbid"`), hoặc thời gian thiếu múi giờ (`2026-12-01T09:00:00` thay vì `...+07:00`). |
| `500` khi ghi trùng | Chưa bọc lệnh ghi trong `handle_unique_violation(...)`. |
| `MissingGreenlet` / lỗi async khi đọc quan hệ | Truy cập thuộc tính lazy-load ngoài `await`. Dự án không dùng `relationship()`; hãy query thẳng như `load_details` trong claims. |
| Endpoint mới không hiện trên Swagger | Chưa `include_router` hoặc server chưa reload. |
| Sửa model xong máy người khác lỗi | Quên viết migration. |
