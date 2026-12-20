# Kiến trúc tổng quan

> **Đọc nhanh.** CampusFind là một REST API viết bằng **FastAPI**, lưu dữ liệu trong **PostgreSQL** qua **SQLAlchemy (async)**. Code chia thành **module theo nghiệp vụ** (auth, reports, claims…). Trong mỗi module có **3 tầng**: controller nhận request, service xử lý nghiệp vụ, repository truy vấn database. Đọc xong file này bạn sẽ biết một request đi qua những đâu và nên mở file nào khi cần sửa.

## 1. Bài toán và quy trình nghiệp vụ

Sinh viên mất đồ hoặc nhặt được đồ trong trường. Hệ thống giúp hai bên tìm thấy nhau và trả đồ an toàn:

```mermaid
flowchart LR
    A[Người mất<br/>đăng tin mất] --> M{{Hệ thống tự ghép<br/>matching}}
    B[Người nhặt<br/>đăng tin nhặt] --> M
    M -->|match HIGH| N[Thông báo<br/>cho cả hai]
    N --> C[Người mất gửi<br/>claim + bằng chứng]
    C --> D[ADMIN duyệt]
    D --> E[Hai bên đồng ý<br/>chia sẻ SĐT, hẹn gặp]
    E --> F[Hai bên xác nhận<br/>đã giao/nhận]
    F --> G[ADMIN lập<br/>biên bản bàn giao]
    G --> H[Tin đóng lại<br/>RESOLVED / RETURNED]
```

Mỗi ô ứng với một module:

| Bước | Module | Tài liệu |
| :--- | :--- | :--- |
| Đăng ký, đăng nhập | `auth`, `users` | [auth.md](modules/auth.md), [users.md](modules/users.md) |
| Danh mục, địa điểm để chọn khi đăng tin | `catalog` | [catalog.md](modules/catalog.md) |
| Đăng tin mất / tin nhặt | `reports` | [reports.md](modules/reports.md) |
| Ghép tin, thông báo | `matching` | [matching.md](modules/matching.md), [matching-engine.md](modules/matching-engine.md) |
| Yêu cầu nhận đồ, chia sẻ liên hệ, xác nhận | `claims` | [claims.md](modules/claims.md) |
| Biên bản bàn giao | `handovers` | [handovers.md](modules/handovers.md) |
| Thống kê cho ADMIN | `admin` | [admin.md](modules/admin.md) |

## 2. Cấu trúc thư mục

```
app/
├── main.py                 # Tạo FastAPI app, gắn CORS, bộ xử lý lỗi, router
├── api/v1/
│   ├── router.py           # Gom router của mọi module vào /api/v1
│   └── health.py           # GET /health
├── core/                   # Hạ tầng: config, JWT, dependency, lỗi, logging
├── db/
│   ├── base.py             # DeclarativeBase
│   ├── models.py           # 9 model SQLAlchemy (một file cho tất cả)
│   └── session.py          # Engine + get_db (1 request = 1 transaction)
├── shared/                 # Lớp cha, schema response, enum, tiện ích, dữ liệu mẫu cho Swagger
└── modules/
    ├── auth/  users/  catalog/  reports/  matching/  claims/  handovers/  admin/
    │   ├── controller.py   # Endpoint (APIRouter)
    │   ├── service.py      # Quy tắc nghiệp vụ
    │   ├── repository.py   # Query database (không phải module nào cũng có)
    │   └── schemas.py      # Pydantic: dữ liệu vào / ra
    └── matching/engine/    # Thuật toán chấm điểm (Python thuần, không DB)
alembic/                    # Migration database
db/demo_data.sql            # Dữ liệu demo
scripts/                    # Lệnh chuẩn bị database (xem scripts/README.md)
tests/unit/                 # Test không cần database
tests/integration/          # Test API và test trên PostgreSQL thật
```

## 3. Ba tầng trong một module

```mermaid
flowchart LR
    R[HTTP request] --> C[Controller<br/>controller.py]
    C -->|schema đã validate| S[Service<br/>service.py]
    S --> P[Repository<br/>repository.py]
    P --> DB[(PostgreSQL)]
    S -.->|ném AppException| E[Bộ xử lý lỗi<br/>core/exceptions.py]
    C -->|ApiResponse| R2[HTTP response]
```

| Tầng | Được làm | Không nên làm |
| :--- | :--- | :--- |
| **Schema** (`schemas.py`) | Khai báo trường, kiểu, độ dài; validator làm sạch dữ liệu (strip, chuẩn hoá, rỗng → None). | Truy vấn database, kiểm tra quyền. |
| **Controller** (`controller.py`) | Khai báo đường dẫn, quyền (`Depends`), nhận schema, gọi service, đóng gói `ApiResponse`. | Viết quy tắc nghiệp vụ, viết SQL. |
| **Service** (`service.py`) | Kiểm tra quyền sở hữu và trạng thái, điều phối nhiều repository, ném `NotFoundError`/`ConflictError`… | Trả `JSONResponse`, gọi `commit()`. |
| **Repository** (`repository.py`) | Câu `select`/`update`/`insert` có lọc, sắp xếp, phân trang, khoá dòng. | Quyết định nghiệp vụ ("có được phép không"). |

Module đơn giản có thể bỏ repository. Ví dụ `admin` viết query ngay trong service, `handovers` dùng thẳng `BaseRepository`.

## 4. Một request đi qua những đâu

Lấy ví dụ `PATCH /api/v1/lost-reports/{id}`:

1. **`main.py`**: FastAPI tìm router khớp đường dẫn (đã gắn qua `api/v1/router.py`).
2. **Dependency** chạy trước controller:
   - `get_db()` mở một session và **bắt đầu transaction**.
   - `get_current_user()` đọc token và lấy `User` từ database (401/403 nếu sai).
   - `get_service(LostReportService)` tạo service với session đó.
   - Pydantic kiểm tra body theo `LostReportPatch` (422 nếu sai).
3. **Controller** `update_report` gọi `service.update(id, data, user)`.
4. **Service**: khoá dòng tin, kiểm tra là chủ tin, tin còn `OPEN`, danh mục mới còn hoạt động, rồi gán giá trị và `flush()`.
5. Controller gọi tiếp `matching.recalculate(...)` để ghép lại với tin bên kia, **trong cùng transaction**.
6. Controller trả `ApiResponse(data=LostReportPrivate...)`.
7. `get_db()` **commit**. Nếu bất kỳ bước nào ném lỗi thì **rollback** toàn bộ, và bộ xử lý trong `core/exceptions.py` trả JSON lỗi chuẩn.

## 5. Những quy ước cần nhớ

- **Một request = một transaction.** Service chỉ `flush()`, `get_db` lo `commit`/`rollback`. Xem [core-and-shared.md](core-and-shared.md#2-kết-nối-database-appdbsessionpy).
- **Lỗi là exception.** Ném `NotFoundError`, `ForbiddenError`, `ConflictError`, `BusinessLogicError`; không tự dựng response lỗi.
- **Response luôn có dạng** `{"success", "message", "data"}`, hoặc `{"success": false, "error": {...}}` khi lỗi.
- **Quyền kiểm tra ở hai mức:** *vai trò* (đăng nhập chưa, có phải ADMIN không) bằng dependency ở controller; *sở hữu và trạng thái* (có phải chủ tin không, tin còn mở không) trong service.
- **Công khai / riêng tư bằng hai schema.** Một tài nguyên có `*Public` và `*Private`; chọn schema theo người xem (`is_owner_or_admin`).
- **Không tin dữ liệu client gửi về chủ sở hữu.** `user_id`, `status`, `role` luôn do server đặt; schema ghi dùng `extra="forbid"` để từ chối trường lạ.
- **Trùng dữ liệu để database bắt.** Dùng index UNIQUE và `handle_unique_violation` thay vì SELECT kiểm tra trước (SELECT trước không đúng khi hai request chạy song song).
- **Thao tác đọc rồi ghi trên dữ liệu có thể bị sửa đồng thời thì khoá dòng** (`with_for_update()`). Khoá nhiều bảng thì luôn theo cùng một thứ tự: tin nhặt → tin mất → claim.
- **Database cũng tự kiểm tra** bằng CHECK, UNIQUE, trigger (xem [database.md](database.md)). Code Python kiểm tra trước để có thông báo dễ hiểu; database là lớp chặn cuối.
- **Chữ người dùng nhập được chuẩn hoá Unicode** (`normalize_vietnamese_text`) trước khi lưu.

## 6. Thư viện chính

| Thư viện | Dùng để |
| :--- | :--- |
| FastAPI, Uvicorn | Web framework và server. Swagger tự sinh ở `/docs`. |
| Pydantic v2, pydantic-settings | Schema, validate, đọc `.env`. |
| SQLAlchemy 2 (async) + asyncpg | ORM và driver PostgreSQL cho server. |
| psycopg2 | Driver đồng bộ cho Alembic và script. |
| Alembic | Migration. |
| PyJWT, pwdlib (argon2) | Token và băm mật khẩu. |
| RapidFuzz, Unidecode | So khớp chuỗi mờ, bỏ dấu tiếng Việt. |
| pytest, pytest-asyncio, httpx | Test. |

Muốn tự viết thêm một tính năng? Xem [adding-a-feature.md](adding-a-feature.md).
