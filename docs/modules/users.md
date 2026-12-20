# Module `users`: hồ sơ và quản lý tài khoản

> **Đọc nhanh.** Người dùng tự sửa họ tên và số điện thoại của mình. ADMIN xem danh sách tài khoản, tìm kiếm, khoá hoặc mở khoá. `UserRepository` của module này cũng được [auth](auth.md) và `get_current_user` dùng lại.

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/users/controller.py) | 4 endpoint `/users/*`. |
| [`service.py`](../../app/modules/users/service.py) | `UserService`: lấy, sửa hồ sơ, khoá tài khoản. |
| [`repository.py`](../../app/modules/users/repository.py) | `UserRepository`: `get_by_email`, `list_users` (lọc và tìm kiếm). |
| [`schemas.py`](../../app/modules/users/schemas.py) | `UserRead`, `UserProfileUpdate`, `UserStatusUpdate`. |

## Endpoint

| Method | Đường dẫn | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| GET | `/api/v1/users` | ADMIN | Danh sách có phân trang. Query: `keyword` (tên/email/SĐT), `role`, `is_active`, `page`, `page_size`. Mới nhất trước. |
| PATCH | `/api/v1/users/me` | Đã đăng nhập | Sửa `full_name` và/hoặc `contact_phone` của chính mình. |
| GET | `/api/v1/users/{id}` | Chính chủ hoặc ADMIN | Xem một tài khoản. Người khác xem → `403`. |
| PATCH | `/api/v1/users/{id}/status` | ADMIN | Body `{"is_active": false}` để khoá, `true` để mở. |

> Muốn xem hồ sơ của chính mình thì dùng `GET /auth/me`; module này không có `GET /users/me`. Nếu thêm `GET /users/me`, phải khai báo nó **trước** `GET /users/{id}`: FastAPI so khớp đường dẫn theo thứ tự khai báo, khai báo sau thì `"me"` sẽ bị hiểu là một `id` và lỗi 422.

## Quy tắc

- **PATCH chỉ sửa trường có gửi lên:** service dùng `data.model_dump(exclude_unset=True)`, nên trường nào không có trong body thì giữ nguyên.
- Gửi `full_name: null` → `422`, vì họ tên là trường bắt buộc.
- Gửi `contact_phone: null`, `""` hoặc toàn khoảng trắng sẽ **xoá** số điện thoại (lưu `NULL`).
- **Không khoá được ADMIN**, kể cả chính mình (`400`). Chỉ khoá được tài khoản `USER`.
- Tài khoản bị khoá: đăng nhập trả `403`, và token cũ cũng mất tác dụng ngay ở request tiếp theo (vì `get_current_user` đọc lại `is_active` từ database).
- Tìm kiếm `keyword` dùng `ILIKE` không phân biệt hoa thường; ký tự `%` và `_` người dùng gõ được thoát bằng `escape_like_term`.

## Liên quan tới module khác

- `contact_phone` là điều kiện bắt buộc để đồng ý chia sẻ liên hệ trong [claims](claims.md). Chưa có số thì `POST /claims/{id}/consent` trả `400`.
- Hiện **không có** API tạo ADMIN; dùng `python -m scripts.seed_demo` (xem README).

## Test

- `tests/integration/test_users_api.py`
- `tests/unit/test_vietnamese_validation.py` (họ tên)

## Muốn mở rộng?

- **Thêm trường hồ sơ** (ví dụ `student_id`): thêm cột bằng migration mới ([database.md](../database.md#khi-cần-đổi-cấu-trúc-bảng)), thêm vào model `User`, `UserRead`, `UserProfileUpdate`. Service không phải sửa vì đã dùng `setattr` theo từng trường gửi lên.
- **Thêm bộ lọc danh sách:** thêm tham số `Query` ở controller, truyền qua service, thêm điều kiện `where` ở `UserRepository.list_users`. Nhớ thêm điều kiện vào **cả** `stmt` lẫn `count_stmt` để `total` đúng.
