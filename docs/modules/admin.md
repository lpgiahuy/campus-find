# Module `admin`: thống kê và tra cứu

> **Đọc nhanh.** Ba API **chỉ đọc** cho ADMIN: số liệu tổng quan, danh sách match, danh sách biên bản bàn giao. Các thao tác *thay đổi* của ADMIN (duyệt claim, khoá tài khoản, sửa danh mục…) nằm ở module tương ứng, không nằm ở đây.

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/admin/controller.py) | Router `/admin`, đặt `require_admin` cho **cả router**. |
| [`service.py`](../../app/modules/admin/service.py) | `AdminService`: query đếm và phân trang. |
| [`schemas.py`](../../app/modules/admin/schemas.py) | `StatsRead`, `AdminMatchRead`. |

Kiểm tra quyền cho cả router chỉ cần viết một lần:

```python
router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])
```

Mọi endpoint thêm vào router này đều tự yêu cầu ADMIN.

## Endpoint

| Method | Đường dẫn | Query | Trả về |
| :--- | :--- | :--- | :--- |
| GET | `/api/v1/admin/stats` | | Số tin mất / tin nhặt / claim theo từng trạng thái, số match HIGH, số biên bản. |
| GET | `/api/v1/admin/matches` | `level` (`HIGH`/`MEDIUM`/`LOW`), `sort` (`score`/`calculated_at`), `order`, `page`, `page_size` | Danh sách match (chỉ id hai tin, điểm, mức). |
| GET | `/api/v1/admin/handovers` | `method`, `verified_by` (id ADMIN), `order` (theo `handed_over_at`), `page`, `page_size` | Danh sách biên bản. |

Kết quả `stats` trên dữ liệu demo (`python -m scripts.setup_demo`):

```json
{
  "lost":   { "OPEN": 4, "RESOLVED": 1, "CLOSED": 0 },
  "found":  { "OPEN": 3, "RETURNED": 2, "CLOSED": 0 },
  "claims": { "PENDING": 0, "UNDER_REVIEW": 0, "APPROVED": 0, "REJECTED": 1, "WITHDRAWN": 1, "CANCELLED": 1, "COMPLETED": 2 },
  "high_matches": 2,
  "handovers": 2
}
```

Trạng thái chưa có bản ghi nào vẫn hiện với giá trị `0` (`_count_by_status` lặp qua toàn bộ enum), nên giao diện không phải tự kiểm tra key có tồn tại hay không.

## Ghi chú

- Mức (`level`) của match **không lưu** trong database mà suy ra từ `score` bằng `get_match_level()` (một `computed_field` trong `AdminMatchRead`). Đổi ngưỡng trong scorer thì kết quả ở đây tự đổi theo.
- Lọc `level=LOW` gần như luôn rỗng, vì matching không lưu cặp LOW.
- Thêm `model.id` vào cuối `ORDER BY` để thứ tự cố định khi hai dòng cùng điểm. Thiếu cái này thì phân trang có thể lặp hoặc sót dòng.

## Phụ thuộc

- Dùng: model của mọi bảng, `THRESHOLD_*` và `get_match_level` từ [matching-engine](matching-engine.md), `HandoverRead` từ [handovers](handovers.md).

## Test

- `tests/integration/test_admin_api.py`

## Muốn mở rộng?

- **Thêm một danh sách tra cứu mới:** thêm hàm vào `AdminService`, dựng câu `select(...)` có lọc, rồi gọi `self._paginate(stmt, Model, cột_sắp_xếp, order, pagination, Schema)`. `_paginate` lo phần đếm `total`, sắp xếp, phân trang và đóng gói `PaginatedData`.
- **Thêm số liệu vào `stats`:** thêm trường vào `StatsRead` và một câu `select(func.count())…` trong `AdminService.stats()`.
