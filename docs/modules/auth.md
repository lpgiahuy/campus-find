# Module `auth`: đăng ký, đăng nhập

> **Đọc nhanh.** Người dùng đăng ký bằng email và mật khẩu, đăng nhập để nhận một **access token** (JWT, hạn 60 phút), rồi gửi token đó trong header `Authorization: Bearer <token>` ở mọi request cần đăng nhập. Module này chỉ cấp token; việc **kiểm tra** token nằm ở `get_current_user` trong [`core/dependencies.py`](../../app/core/dependencies.py).

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/auth/controller.py) | 3 endpoint `/auth/*`. |
| [`service.py`](../../app/modules/auth/service.py) | `AuthService.register()` và `AuthService.login()`. |
| [`schemas.py`](../../app/modules/auth/schemas.py) | `RegisterRequest`, `LoginRequest`, `TokenData`, `UserRead`. |

Module không có repository riêng mà dùng lại `UserRepository` của module [users](users.md).

## Endpoint

| Method | Đường dẫn | Quyền | Mô tả | Lỗi thường gặp |
| :--- | :--- | :--- | :--- | :--- |
| POST | `/api/v1/auth/register` | Ai cũng gọi được | Tạo tài khoản `USER`, trả `201` | `409` email đã dùng; `422` dữ liệu sai |
| POST | `/api/v1/auth/login` | Ai cũng gọi được | Trả `access_token` | `401` sai email/mật khẩu; `403` tài khoản bị khoá |
| GET | `/api/v1/auth/me` | Đã đăng nhập | Thông tin tài khoản đang dùng token | `401` |

Ví dụ:

```http
POST /api/v1/auth/register
{ "email": "sv@uit.edu.vn", "password": "matkhau123", "full_name": "Nguyễn Văn A", "contact_phone": "0901234567" }

POST /api/v1/auth/login
{ "email": "sv@uit.edu.vn", "password": "matkhau123" }
→ { "success": true, "data": { "access_token": "eyJ...", "token_type": "bearer" } }
```

## Luồng xử lý

```mermaid
sequenceDiagram
    participant C as Client
    participant A as AuthService
    participant DB as users
    C->>A: POST /auth/login (email, password)
    A->>DB: get_by_email (không phân biệt hoa thường)
    A->>A: verify_password (dùng DUMMY hash nếu không có email)
    alt sai email hoặc mật khẩu
        A-->>C: 401 "Email hoặc mật khẩu không đúng"
    else tài khoản bị khoá
        A-->>C: 403 "Tài khoản đã bị khóa"
    else
        A-->>C: access_token (sub=user_id, role, exp=+60 phút)
    end
```

## Quy tắc kiểm tra

- **Không tự đăng ký ADMIN được:** `RegisterRequest` đặt `extra="forbid"`, nên gửi thêm trường `"role"` sẽ bị `422`. Service luôn gán `role = USER`.
- **Mật khẩu:** 8–128 ký tự, **giữ nguyên khoảng trắng** (không strip như các chuỗi khác).
- **Họ tên:** qua `validate_full_name()`, cùng quy tắc với `PATCH /users/me`.
- **Số điện thoại rỗng** (`""`) được lưu thành `NULL`.
- **Email trùng:** không kiểm tra trước bằng SELECT, mà để database chặn bằng index UNIQUE rồi bắt lỗi `23505`. Cách này đúng cả khi hai người đăng ký cùng email cùng lúc.
- **Hash mật khẩu tốn CPU:** chạy trong `run_in_threadpool` để không làm nghẽn server.
- **Sai email và sai mật khẩu trả cùng một thông báo**, và mất cùng thời gian (nhờ `DUMMY_PASSWORD_HASH`), để không lộ email nào đã đăng ký.

## Phụ thuộc

- Dùng: `UserRepository` (users), `core/security.py`.
- Được dùng bởi: mọi module (qua token và `get_current_user`).

## Test

- `tests/integration/test_auth_api.py`: register, login, me.
- `tests/integration/test_health_and_auth.py`: gọi không có token hoặc token sai.
- `tests/unit/test_security.py`: hash và JWT.

## Muốn mở rộng?

- **Đổi hạn token:** sửa `ACCESS_TOKEN_EXPIRE` trong `core/security.py`.
- **Thêm refresh token / đổi mật khẩu:** thêm endpoint ở `controller.py`, logic ở `AuthService`, dùng lại `hash_password` / `verify_password`. Đổi mật khẩu phải kiểm tra mật khẩu cũ bằng `verify_password` trước.
