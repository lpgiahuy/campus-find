# Module `handovers`: biên bản bàn giao

> **Đọc nhanh.** Bước cuối cùng của quy trình. ADMIN lập **biên bản bàn giao** cho một claim đã `APPROVED`. Chỉ với một request, hệ thống: tạo biên bản, đặt claim `COMPLETED`, tin nhặt `RETURNED`, tin mất `RESOLVED`, và huỷ các claim khác đang chờ trên cùng món đồ. Tất cả nằm trong **một transaction**: hoặc xong hết, hoặc không có gì thay đổi.

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/handovers/controller.py) | 1 endpoint `POST /handovers`. |
| [`service.py`](../../app/modules/handovers/service.py) | `HandoverService.create()`. |
| [`schemas.py`](../../app/modules/handovers/schemas.py) | `HandoverCreate`, `HandoverRead`. |

Không có repository riêng: dùng thẳng `BaseRepository(db, HandoverRecord)`. Phần đổi trạng thái claim và tin dùng lại `ClaimService` của module [claims](claims.md).

## Endpoint

| Method | Đường dẫn | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| POST | `/api/v1/handovers` | ADMIN (không phải một bên của claim) | Lập biên bản (`201`). |

Xem danh sách biên bản: `GET /api/v1/admin/handovers` (module [admin](admin.md)).

```json
POST /api/v1/handovers
{
  "claim_id": "…",
  "method": "IN_PERSON",
  "confirmation_note": "Hai bên đã gặp tại thư viện, xác nhận trong ứng dụng"
}
```

## Hai cách bàn giao

| `method` | Khi nào dùng | Điều kiện thêm |
| :--- | :--- | :--- |
| `IN_PERSON` | Hai bên tự hẹn gặp nhau, ADMIN không có mặt | **Cả claimant và finder** đã gọi `POST /claims/{id}/handover/confirm`. Thiếu một bên → `409 "Hai bên chưa cùng xác nhận đã giao nhận"`. |
| `ADMIN_ASSISTED` | Trao đồ tại phòng ADMIN, ADMIN chứng kiến | Không cần hai bên xác nhận trong ứng dụng. |

## Luồng xử lý

```mermaid
sequenceDiagram
    participant AD as ADMIN
    participant H as HandoverService
    participant C as ClaimService
    participant DB as Database
    AD->>H: POST /handovers
    H->>C: lock_for_decision(claim_id, {APPROVED})
    C->>DB: khoá tin nhặt → tin mất → claim
    C-->>H: claim, found, lost (đã kiểm tra quyền và trạng thái)
    H->>H: IN_PERSON? cần đủ hai xác nhận
    H->>DB: INSERT handover_records (trigger kiểm tra lần nữa)
    H->>C: complete(claim, found, lost, admin)
    C->>DB: claim=COMPLETED, found=RETURNED, lost=RESOLVED
    C->>DB: các claim khác còn sống → CANCELLED
    H-->>AD: HandoverRead
```

## Những gì thay đổi sau khi bàn giao

| Đối tượng | Trước | Sau |
| :--- | :--- | :--- |
| Biên bản `handover_records` | — | Tạo mới, `verified_by` = ADMIN |
| Claim được bàn giao | `APPROVED` | `COMPLETED` |
| Tin nhặt | `OPEN` | `RETURNED` |
| Tin mất liên kết (nếu có) | `OPEN` | `RESOLVED` (tin đã `CLOSED` thì giữ nguyên) |
| Các claim khác **cùng tin nhặt** hoặc **cùng tin mất** đang `PENDING`/`UNDER_REVIEW`/`APPROVED` | | `CANCELLED`, `reviewed_by` = ADMIN, `review_note = "Vật đã được bàn giao cho yêu cầu khác"` |

Sau đó các tin không còn `OPEN`, nên tự biến mất khỏi danh sách mặc định, khỏi kết quả matching và khỏi thông báo.

## Các lớp bảo vệ

1. **Code Python:** `lock_for_decision` kiểm tra claim `APPROVED`, tin nhặt `OPEN`, ADMIN không phải một bên.
2. **Index UNIQUE:** `handover_records.claim_id` duy nhất và `uq_claims_one_completed_per_found`. Hai ADMIN bấm cùng lúc thì một người nhận `409 "Tin này đã được bàn giao"`.
3. **Trigger `campusfind_validate_handover`:** người lập phải là ADMIN đang hoạt động, claim `APPROVED`, tin nhặt `OPEN`, chưa có biên bản khác. Biên bản **không sửa được** sau khi tạo.

Muốn "sửa" một biên bản sai thì phải thiết kế một quy trình đính chính riêng; không `UPDATE` trực tiếp được.

## Phụ thuộc

- Dùng: [claims](claims.md) (`lock_for_decision`, `complete`, `cancel_others`).
- Được dùng bởi: [admin](admin.md) (dùng lại `HandoverRead` khi liệt kê).

## Test

- `tests/integration/test_handovers_api.py`: endpoint, service giả lập.
- `tests/integration/test_handovers_db.py`: luồng đầy đủ trên PostgreSQL thật (14 ca: hai bên xác nhận, huỷ claim khác, bàn giao trùng…).

## Muốn mở rộng?

- **Thêm cách bàn giao mới** (ví dụ `LOCKER`, gửi tủ đồ): thêm vào `HandoverMethod` trong `app/shared/enums.py`, **và** viết migration sửa CHECK `ck_handover_method`. Nếu cách mới cần điều kiện riêng, thêm vào `HandoverService.create` cạnh đoạn kiểm tra `IN_PERSON`.
- **Thêm việc cần làm khi bàn giao xong** (ví dụ ghi log, gửi thông báo): đặt trong `ClaimService.complete()`, vì đó là nơi duy nhất đổi trạng thái sang hoàn tất.
