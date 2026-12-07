# Module `reports`: tin mất đồ và tin nhặt được đồ

> **Đọc nhanh.** Người mất đồ đăng **tin mất** (`/lost-reports`), người nhặt được đăng **tin nhặt** (`/found-reports`). Hai loại có đúng 5 endpoint giống nhau, nên code viết **một lần** rồi tạo ra hai router từ cùng một hàm. Mỗi lần đăng hoặc sửa tin, hệ thống tự chạy [matching](matching.md) để tìm tin bên kia có thể khớp.

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/reports/controller.py) | Hàm `build_report_router(...)` tạo ra `lost_reports_router` và `found_reports_router`. |
| [`service.py`](../../app/modules/reports/service.py) | `ReportService` (logic chung) và hai lớp con `LostReportService`, `FoundReportService`. |
| [`repository.py`](../../app/modules/reports/repository.py) | `ReportRepository`: danh sách có lọc, `get_for_update` (khoá dòng). |
| [`schemas.py`](../../app/modules/reports/schemas.py) | Schema tạo, sửa, xem công khai, xem riêng tư cho từng loại. |

### Một khuôn, hai loại tin

Lớp con chỉ khai báo những chỗ khác nhau:

```python
class LostReportService(ReportService):
    model = LostReport
    status_enum = LostReportStatus
    time_field = "lost_at"
    label = "Tin mất đồ"
```

`build_report_router` nhận vào service, các schema và enum trạng thái, rồi tạo ra 5 endpoint. Sửa logic chung một chỗ thì cả hai loại tin cùng đổi theo.

## Endpoint

Viết cho `/lost-reports`; `/found-reports` có y hệt.

| Method | Đường dẫn | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| POST | `/api/v1/lost-reports` | Đã đăng nhập | Đăng tin (`201`), sau đó tự chạy matching. |
| GET | `/api/v1/lost-reports` | Ai cũng gọi được | Danh sách. Query: `status`, `category_id`, `location_id`, `mine`, `order` (`desc`/`asc` theo thời gian mất/nhặt), `page`, `page_size`. |
| GET | `/api/v1/lost-reports/{id}` | Ai cũng gọi được | Chi tiết. |
| PATCH | `/api/v1/lost-reports/{id}` | **Chỉ chủ tin**, khi tin còn `OPEN` | Sửa một phần, sau đó tự chạy lại matching. |
| POST | `/api/v1/lost-reports/{id}/close` | Chủ tin hoặc ADMIN, khi tin còn `OPEN` | Đóng tin (`CLOSED`). |

Ví dụ đăng tin mất:

```json
{
  "item_name": "Ví da màu nâu",
  "category_id": "…",
  "location_id": "…",
  "location_detail": "Phòng B1.12",
  "color": "nâu",
  "lost_at": "2026-12-01T09:30:00+07:00",
  "description_public": "Ví gập đôi, có móc khoá",
  "private_identifiers": "Trong ví có thẻ SV tên Nguyễn Văn A"
}
```

Tin nhặt có thêm `storage_note` và dùng `found_at` thay cho `lost_at`.

### Quy tắc danh sách

- Mặc định chỉ trả tin `OPEN`.
- `mine=true` chỉ trả tin của mình, **mọi trạng thái** (trừ khi có lọc `status`). Gọi `mine=true` mà không có token → `401`.

## Công khai và riêng tư

Mỗi tin có hai "khung nhìn". **Chủ tin và ADMIN** thấy bản riêng tư; **người khác** (kể cả khách chưa đăng nhập) thấy bản công khai.

| Trường | Tin mất: công khai | Tin mất: riêng tư | Tin nhặt: công khai | Tin nhặt: riêng tư |
| :--- | :---: | :---: | :---: | :---: |
| `item_name`, `color`, `category_id`, `location_id`, `description_public`, thời gian, `status` | ✅ | ✅ | ✅ | ✅ |
| `location_detail` | ✅ | ✅ | ❌ | ✅ |
| `private_identifiers` | ❌ | ✅ | ❌ | ✅ |
| `storage_note` | — | — | ❌ | ✅ |

Vì sao `location_detail` của tin nhặt lại bị giấu? Người nhặt cần một chi tiết chỉ chủ thật mới biết, để hỏi lại người đến nhận đồ. Matching và claims cũng chỉ trả bản công khai của tin nhặt.

Cách code chọn khung nhìn:

```python
def to_read(user, report):
    schema = private_schema if is_owner_or_admin(user, report) else public_schema
    return schema.model_validate(report)
```

Các trường riêng tư trong schema `*Private` **không có giá trị mặc định**. Nhờ vậy không thể vô tình tạo một bản "riêng tư" thiếu dữ liệu.

## Vòng đời trạng thái

```mermaid
stateDiagram-v2
    [*] --> OPEN : đăng tin
    OPEN --> CLOSED : chủ tin / ADMIN đóng
    OPEN --> RESOLVED : (tin mất) bàn giao xong
    OPEN --> RETURNED : (tin nhặt) bàn giao xong
```

- `RESOLVED` / `RETURNED` chỉ do module [handovers](handovers.md) đặt, người dùng không tự đặt được.
- Khi tin không còn `OPEN`: không sửa được, không đóng lại được (`409`), không được chạy matching nữa, và không nhận claim mới.

## Quy tắc kiểm tra dữ liệu

- **Không nhận trường lạ** (`extra="forbid"`): gửi `user_id` hay `status` sẽ bị `422`. Chủ tin lấy từ token, trạng thái luôn bắt đầu là `OPEN`.
- **Thời điểm mất/nhặt** phải có múi giờ và không được ở tương lai. Cho phép lệch 5 phút (`CLOCK_SKEW`) vì đồng hồ máy người dùng có thể chạy nhanh hơn server.
- **Khi sửa**, gửi `null` cho `item_name`, `category_id`, `location_id`, `lost_at`/`found_at` sẽ bị `422` (trường bắt buộc không được xoá). Gửi `null` hoặc `""` cho các trường tuỳ chọn (`color`, `description_public`, …) thì **xoá** giá trị đó.
- **Danh mục / địa điểm** phải tồn tại và đang hoạt động, nếu không thì `400`. Khi sửa, chỉ kiểm tra nếu **đổi sang** giá trị khác. Tin cũ đang gắn với danh mục đã ngừng dùng vẫn sửa được các trường khác.
- Độ dài: `item_name` ≤ 200, `color` ≤ 50, `location_detail` ≤ 200, các mô tả ≤ 2000.
- Chữ nhập vào được chuẩn hoá Unicode và gộp khoảng trắng (`normalize_vietnamese_text`).

## Khoá dòng khi sửa / đóng

`update()` và `close()` đọc tin bằng `get_for_update()` (`SELECT … FOR UPDATE`). Dòng bị khoá tới hết request, nên một người sửa tin đúng lúc ADMIN đang bàn giao không thể ghi đè trạng thái `RETURNED` thành `OPEN`.

## Phụ thuộc

- Dùng: [catalog](catalog.md) (kiểm tra danh mục/địa điểm), [matching](matching.md) (controller gọi `MatchingService.recalculate` sau khi tạo/sửa).
- Được dùng bởi: matching, claims, handovers (dùng `ReportRepository`, `is_owner_or_admin`, các schema `*Public`).

## Test

- `tests/integration/test_reports_api.py`

## Muốn mở rộng?

- **Thêm một trường cho cả hai loại tin:** migration mới; thêm cột vào `LostReport` và `FoundReport`; thêm vào `_ReportCreate`, `_ReportPatch`; quyết định cho vào `_ReportPublic` (ai cũng thấy) hay chỉ `*Private`. Nếu là chuỗi tuỳ chọn, thêm tên trường vào validator `blank_to_none` trong `_ReportWrite`.
- **Thêm một bộ lọc danh sách:** thêm `Query` trong `list_reports` của `build_report_router` → `ReportService.list` → `ReportRepository.list_reports` (thêm vào mảng `filters`; `total` tự đúng vì count dùng chung `filters`).
- **Thêm endpoint cho cả hai loại:** viết bên trong `build_report_router`, dùng biến `label`, `side`, `Service` đã có.
