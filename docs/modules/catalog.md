# Module `catalog`: danh mục và địa điểm

> **Đọc nhanh.** Hai danh sách dùng chung khi đăng tin: **danh mục** (Điện tử, Giấy tờ, …) và **địa điểm** (Thư viện, Toà B, …). Ai cũng xem được; chỉ ADMIN thêm, sửa, xoá. Hai loại giống hệt nhau về cấu trúc nên nằm chung một module, phần xử lý chung viết một lần ở lớp trừu tượng `CatalogItemService`.

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/catalog/controller.py) | Hai router: `categories_router` (`/categories`) và `locations_router` (`/locations`). |
| [`service.py`](../../app/modules/catalog/service.py) | `CatalogItemService` (trừu tượng): CRUD dùng chung; `CategoryService`, `LocationService` kế thừa và override phần riêng. |
| [`repository.py`](../../app/modules/catalog/repository.py) | `CategoryRepository`, `LocationRepository` (danh sách có tìm kiếm). |
| [`schemas.py`](../../app/modules/catalog/schemas.py) | `*Create`, `*Update` (PUT), `*Patch`, `*Read`. |

## Endpoint

Bảng dưới viết cho `/categories`; `/locations` có y hệt các endpoint này.

| Method | Đường dẫn | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| GET | `/api/v1/categories` | Ai cũng gọi được | Danh sách sắp theo tên. Query: `keyword`, `is_active`, `page`, `page_size`. |
| GET | `/api/v1/categories/{id}` | Ai cũng gọi được | Chi tiết. |
| POST | `/api/v1/categories` | ADMIN | Tạo mới (`201`). Body: `name`, `description`. |
| PUT | `/api/v1/categories/{id}` | ADMIN | Thay **toàn bộ**: phải gửi đủ `name`, `description`, `is_active`. |
| PATCH | `/api/v1/categories/{id}` | ADMIN | Sửa **một phần**: chỉ trường gửi lên. |
| DELETE | `/api/v1/categories/{id}` | ADMIN | Xoá hẳn khỏi database. |

## Khách thấy gì, ADMIN thấy gì

| | Khách / USER | ADMIN |
| :--- | :--- | :--- |
| Danh sách | Luôn chỉ thấy mục `is_active = true`, bỏ qua tham số `is_active` | Lọc theo `is_active`; bỏ trống thì thấy tất cả |
| Chi tiết mục đã ngừng dùng | `404` | Xem được |

Controller dùng `get_optional_current_user`, nên không cần token vẫn gọi được; có token ADMIN thì thấy thêm.

## Quy tắc

- **Tên không trùng**, không phân biệt hoa thường ("Điện tử" và "điện tử" là trùng) → `409`. Database chặn bằng index UNIQUE trên `lower(name)`; code bắt lỗi qua `handle_unique_violation`.
- **Tên hợp lệ** (`validate_vietnamese_title`): danh mục 2–100 ký tự, địa điểm 2–150 ký tự; chỉ chữ tiếng Việt, số, khoảng trắng và `' - . , / ( ) _ &`; phải có ít nhất một chữ hoặc số.
- **Mô tả** tối đa 1000 ký tự, giữ xuống dòng; chuỗi rỗng → `NULL`.
- **PATCH với `name` hoặc `is_active` là `null`** → `422`. Không muốn đổi thì bỏ hẳn trường đó ra khỏi body.
- **Xoá mục đang được tin nào dùng** → `409` (khoá ngoại `RESTRICT`, mã lỗi `23503`). Cách đúng là **ngừng dùng**: `PATCH {"is_active": false}`.
- Mục đã ngừng dùng thì **tin mới không chọn được** (module [reports](reports.md) trả `400`), nhưng tin cũ vẫn giữ nguyên.

## Phụ thuộc

- Được dùng bởi: [reports](reports.md) (kiểm tra danh mục/địa điểm còn hoạt động khi đăng hoặc sửa tin).
- [matching](matching.md) chỉ ghép những tin **cùng danh mục**.

## Test

- `tests/integration/test_catalog_api.py`
- `tests/unit/test_vietnamese_validation.py`

## Muốn mở rộng?

- **Thêm một loại danh sách thứ ba** (ví dụ "toà nhà"): làm theo đúng mẫu của `Location`: model + migration, repository kế thừa `CatalogItemRepository`, service kế thừa `CatalogItemService`, một router mới, rồi đăng ký router trong [`app/api/v1/router.py`](../../app/api/v1/router.py).
- **Đổi ký tự cho phép trong tên:** sửa `VIETNAMESE_TITLE_PATTERN` trong `app/shared/utils.py` và thêm ca test vào `test_vietnamese_validation.py`.
