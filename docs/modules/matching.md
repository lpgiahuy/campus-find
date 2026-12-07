# Module `matching`: ghép tin và thông báo

> **Đọc nhanh.** Khi có tin mới hoặc tin vừa sửa, hệ thống tìm các tin **bên kia** (tin mất ↔ tin nhặt) có thể là cùng một món đồ, chấm điểm 0–100, rồi lưu những cặp đạt từ 60 điểm vào bảng `matches`. Cặp đạt từ 80 điểm (HIGH) sẽ thành **thông báo** cho cả hai chủ tin. Cách chấm điểm nằm ở [matching-engine.md](matching-engine.md); file này nói về việc *chọn ai để chấm*, *lưu thế nào*, *đọc ra sao*.

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/matching/controller.py) | Router `/matching` và `/notifications`. |
| [`service.py`](../../app/modules/matching/service.py) | `MatchingService`: `recalculate`, `list`, thông báo. |
| [`repository.py`](../../app/modules/matching/repository.py) | Lọc ứng viên, ghi đè match, đánh dấu đã xem. |
| [`schemas.py`](../../app/modules/matching/schemas.py) | `MatchRead`, `NotificationRead`, schema của engine. |
| `engine/` | Thuật toán chấm điểm. Xem [matching-engine.md](matching-engine.md). |

### Khái niệm "side"

Nhiều hàm nhận tham số `side` là `"lost"` hoặc `"found"`: **tin nguồn** (tin đang xét) thuộc phía nào. Bảng `SIDES` trong repository cho biết với mỗi phía thì cột nào trỏ tới tin nguồn, cột nào trỏ tới tin bên kia:

```python
SIDES = {
    "lost":  SideConfig(Match.lost_report_id,  Match.found_report_id, FoundReport, "OPEN"),
    "found": SideConfig(Match.found_report_id, Match.lost_report_id,  LostReport,  "OPEN"),
}
```

Nhờ vậy cả hai phía dùng chung một đoạn code thay vì viết hai lần.

## Endpoint

| Method | Đường dẫn | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| POST | `/api/v1/matching/{side}/{report_id}/recalculate` | Chủ tin hoặc ADMIN, tin còn `OPEN` | Tính lại match cho một tin, trả danh sách mới. |
| GET | `/api/v1/matching/{side}/{report_id}` | Chủ tin hoặc ADMIN | Danh sách match đã lưu, điểm cao trước. |
| GET | `/api/v1/notifications/unread` | Đã đăng nhập | Thông báo match HIGH chưa đọc của tôi (gồm cả tin mất lẫn tin nhặt). |
| POST | `/api/v1/notifications/{match_id}/read` | Đã đăng nhập | Đánh dấu đã đọc (`204`). Gọi nhiều lần không lỗi. |
| POST | `/api/v1/matching/similarity` | Ai cũng gọi được | **Công cụ thử:** so độ giống của 2 chuỗi. |
| POST | `/api/v1/matching/score` | Ai cũng gọi được | **Công cụ thử:** chấm điểm 2 tin tự nhập (không cần có trong database). |

Ngoài ra, matching **tự chạy** mỗi khi `POST` hoặc `PATCH` một tin (xem controller của [reports](reports.md)). Người dùng thường không cần gọi `recalculate`.

## Luồng `recalculate`

```mermaid
flowchart TD
    A[Tin nguồn] --> B{Khoá tin nguồn<br/>chủ tin/ADMIN? còn OPEN?}
    B -- không --> X[403 / 409]
    B -- có --> C[Lọc ứng viên bên kia]
    C --> D[Chấm điểm từng cặp]
    D --> E{Mức?}
    E -- LOW --> F[Bỏ qua]
    E -- MEDIUM --> G[Lưu, không báo]
    E -- HIGH --> H[Lưu, đặt notified_at cho cả hai bên]
    G & H --> I[Xoá các cặp cũ của tin nguồn không còn đạt]
    I --> J[Trả danh sách match]
```

### Bước 1: lọc ứng viên

`MatchingRepository._candidates` chỉ lấy những tin bên kia:

- **cùng danh mục**,
- đang **`OPEN`**,
- **của người khác** (không ghép tin của chính mình),
- thời điểm mất/nhặt cách tin nguồn **trong vòng ±14 ngày** (`CANDIDATE_WINDOW`),
- sắp theo thời gian gần nhất, lấy **tối đa 50** tin (`CANDIDATE_LIMIT`).

Lọc trước bằng SQL như vậy để không phải chấm điểm toàn bộ database.

### Bước 2: chấm điểm và lọc

Gọi `calculate_match_score(lost, found)` cho từng cặp. Cặp `LOW` (dưới 60 điểm, **hoặc** tên đồ quá khác) bị bỏ. Cặp `HIGH` được đặt `lost_notified_at = found_notified_at = now`.

### Bước 3: lưu (`replace_for`)

1. **Xoá** các match của tin nguồn mà lần này không còn đạt.
2. **Upsert** phần còn lại (`INSERT … ON CONFLICT DO UPDATE` trên cặp `lost_report_id, found_report_id`): cập nhật điểm, breakdown, `calculated_at`, nhưng **giữ mốc thông báo đầu tiên** (`coalesce`). Một match đã báo rồi thì tính lại không báo thêm lần nữa.

Tin nguồn bị khoá (`for_update`) trong suốt quá trình, nên hai lần `recalculate` cùng lúc không làm hỏng dữ liệu của nhau.

## Đọc match và thông báo

- **`GET /matching/{side}/{id}`** chỉ trả match có tin bên kia **còn `OPEN`**. Tin bên kia đã đóng/đã trả thì match bị ẩn đi (dòng vẫn còn trong database). Tin nguồn đã đóng vẫn xem lại được kết quả cũ.
- **Đã xem:** khi **chủ tin** gọi `GET /matching/{side}/{id}`, các match đã báo được đánh dấu `*_seen_at = now`. Response lần này vẫn trả `seen_at = null` để client biết cái nào là mới. ADMIN xem thì không tính là đã xem.
  > Lưu ý: mô tả trên Swagger của `recalculate` ghi rằng chủ tin gọi thì "cũng tính là đã xem", nhưng code hiện tại (`MatchingService.recalculate`) **không** đánh dấu đã xem. Chỉ GET mới đánh dấu.
- **Thông báo chưa đọc** = match HIGH, đã báo, chưa xem, cả hai tin còn `OPEN`, tin nguồn là của tôi. Mới nhất trước.
- **`POST /notifications/{match_id}/read`**: chỉ chủ của một trong hai tin mới đánh dấu được. Không phải của mình hoặc match không tồn tại → `404`.

Mỗi match lưu `seen_at` và `notified_at` **riêng cho từng bên**: người mất đã đọc không có nghĩa là người nhặt đã đọc.

`MatchRead.report` luôn là **bản công khai** của tin bên kia: không có `private_identifiers`, `storage_note`, không có số điện thoại.

## Phụ thuộc

- Dùng: [reports](reports.md) (`LostReportService`/`FoundReportService` để lấy và khoá tin, `is_owner_or_admin`, schema `*Public`), `engine/scorer.py`.
- Được dùng bởi: controller của reports (gọi `recalculate` sau khi tạo/sửa), [admin](admin.md) (dùng `THRESHOLD_HIGH`, `get_match_level`).

## Test

- `tests/integration/test_matching_api.py`: endpoint (service giả lập).
- `tests/integration/test_matching_candidates.py`: lọc ứng viên trên PostgreSQL thật.
- `tests/integration/test_matching_results.py`: lưu, đọc, thông báo trên PostgreSQL thật.

## Muốn mở rộng?

- **Đổi cửa sổ thời gian / số ứng viên:** sửa `CANDIDATE_WINDOW`, `CANDIDATE_LIMIT` ở đầu `repository.py`. Nên giữ cửa sổ bằng `MAX_TIME_DIFF_DAYS` của scorer, vì quá 14 ngày thì điểm thời gian đã là 0.
- **Ghép khác danh mục:** bỏ điều kiện `model.category_id == source.category_id` trong `_candidates`. Lưu ý số ứng viên sẽ tăng nhiều.
- **Gửi email/push khi có match HIGH:** chỗ thích hợp là trong `MatchingService.recalculate`, ngay khi `notified` được đặt. Chỉ gửi cho những cặp *mới* có thông báo (trước đó `notified_at` còn NULL) để không gửi trùng.
