# Module `claims`: yêu cầu nhận lại đồ

> **Đọc nhanh.** Thấy một tin nhặt giống đồ của mình, người mất gửi **claim** kèm lý do và bằng chứng. ADMIN xem bằng chứng rồi **duyệt** hoặc **từ chối**. Sau khi được duyệt, hai bên có thể **đồng ý chia sẻ số điện thoại** để hẹn gặp, rồi **xác nhận** đã giao/nhận đúng đồ (hoặc **báo không khớp**). Cuối cùng ADMIN lập biên bản ở module [handovers](handovers.md).
>
> Đây là module phức tạp nhất. Nên đọc theo thứ tự: vai trò → trạng thái → từng thao tác → khoá dòng.

## Ba vai trò

| Vai trò | Là ai | Thấy gì |
| :--- | :--- | :--- |
| **claimant** | Người gửi claim (người mất) | Bản **riêng tư** (`ClaimPrivate`): lý do, bằng chứng, ghi chú của ADMIN, tin nhặt. |
| **finder** | Chủ tin nhặt | Bản **công khai** (`ClaimPublic`): trạng thái, cờ đồng ý, xác nhận. **Không** thấy lý do và bằng chứng (để claimant không bị "lộ đề"). |
| **ADMIN** | Quản trị viên | Bản riêng tư, nhưng **không bao giờ** thấy số điện thoại (`contact`). |

Ngoài ba vai trò này, người khác xem claim → `403`.

## Các file

| File | Vai trò |
| :--- | :--- |
| [`controller.py`](../../app/modules/claims/controller.py) | 12 endpoint `/claims/*`. |
| [`service.py`](../../app/modules/claims/service.py) | `ClaimService`: mọi quy tắc nghiệp vụ. |
| [`repository.py`](../../app/modules/claims/repository.py) | Khoá dòng, danh sách theo scope, `load_details` (gom dữ liệu liên quan), `cancel_others`. |
| [`schemas.py`](../../app/modules/claims/schemas.py) | `ClaimCreate`, `EvidenceCreate`, `ClaimPublic`, `ClaimPrivate`, `ContactInfo`, … |

## Vòng đời trạng thái

```mermaid
stateDiagram-v2
    [*] --> PENDING : claimant gửi
    PENDING --> APPROVED : ADMIN duyệt
    PENDING --> REJECTED : ADMIN từ chối
    PENDING --> WITHDRAWN : claimant rút
    APPROVED --> REJECTED : ADMIN gỡ duyệt (hẹn trả đồ không thành)
    APPROVED --> CANCELLED : một bên báo "gặp nhưng không khớp"
    APPROVED --> COMPLETED : ADMIN lập biên bản bàn giao
    PENDING --> CANCELLED : claim khác của cùng tin được bàn giao
    APPROVED --> CANCELLED : claim khác của cùng tin được bàn giao
```

- `REJECTED`, `WITHDRAWN`, `CANCELLED`, `COMPLETED` là **trạng thái cuối**: không đổi được nữa.
- `UNDER_REVIEW` có trong enum và database, được xử lý giống `PENDING` (rút, thêm bằng chứng, duyệt đều được), nhưng **hiện chưa có API nào chuyển claim sang trạng thái này**. Đây là chỗ để sẵn nếu sau này cần bước "ADMIN đang xem xét".

Các nhóm trạng thái trong `service.py`:

```python
ACTIVE        = {PENDING, UNDER_REVIEW}   # rút, thêm bằng chứng, duyệt
REJECTABLE    = ACTIVE | {APPROVED}       # từ chối
CONSENTABLE   = {APPROVED}                # chia sẻ liên hệ, xác nhận, báo không khớp
CONTACT_VISIBLE = {APPROVED, COMPLETED}   # khi nào số điện thoại hiện ra
```

## Endpoint

| Method | Đường dẫn | Ai gọi | Khi nào | Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| POST | `/api/v1/claims` | Đã đăng nhập (không phải finder) | Tin nhặt `OPEN` | Gửi claim, kèm tối đa 10 bằng chứng (`201`). |
| GET | `/api/v1/claims?scope=mine` | Đã đăng nhập | | Claim tôi đã gửi. |
| GET | `/api/v1/claims?scope=received` | Đã đăng nhập | | Claim gửi tới tin nhặt của tôi. |
| GET | `/api/v1/claims?scope=all` | ADMIN | | Tất cả. Có thêm `status`, `order`, phân trang. |
| GET | `/api/v1/claims/{id}` | claimant / finder / ADMIN | | Chi tiết. |
| POST | `/api/v1/claims/{id}/evidence` | claimant | `ACTIVE` | Thêm một bằng chứng (`201`). |
| POST | `/api/v1/claims/{id}/withdraw` | claimant | `ACTIVE` | Rút yêu cầu → `WITHDRAWN`. |
| POST | `/api/v1/claims/{id}/approve` | ADMIN (không phải một bên) | `ACTIVE` | Duyệt → `APPROVED`. Body tuỳ chọn `{"review_note": "..."}`. |
| POST | `/api/v1/claims/{id}/reject` | ADMIN (không phải một bên) | `REJECTABLE` | Từ chối → `REJECTED`. **Bắt buộc** `review_note`. |
| POST | `/api/v1/claims/{id}/consent` | claimant / finder | `APPROVED` | Tôi đồng ý chia sẻ số điện thoại. |
| POST | `/api/v1/claims/{id}/consent/decline` | claimant / finder | `APPROVED`, số chưa được mở | Rút lại đồng ý. |
| POST | `/api/v1/claims/{id}/handover/confirm` | claimant / finder | `APPROVED` | Tôi xác nhận đã giao/nhận đúng đồ. |
| POST | `/api/v1/claims/{id}/handover/revoke` | claimant / finder | `APPROVED` | Rút xác nhận của tôi. |
| POST | `/api/v1/claims/{id}/handover/dispute` | claimant / finder | `APPROVED` | Gặp nhưng không khớp → `CANCELLED`. **Bắt buộc** `{"note": "..."}`. |

Ví dụ gửi claim:

```json
POST /api/v1/claims
{
  "found_report_id": "…",
  "lost_report_id": "…",
  "reason": "Ví của mình, bên trong có thẻ SV tên Nguyễn Văn A",
  "evidence": [
    { "evidence_text": "Ảnh chụp ví hồi tháng trước", "file_reference": "https://drive.google.com/…" }
  ]
}
```

## Quy tắc từng thao tác

### Gửi claim

- Tin nhặt phải tồn tại (`404`), không phải của mình (`400`), đang `OPEN` (`409`).
- `lost_report_id` (tuỳ chọn) phải là tin của mình (`400`) và đang `OPEN` (`409`).
- Mỗi người chỉ gửi **một** claim cho mỗi tin nhặt, kể cả khi claim cũ đã bị từ chối hay đã rút (`409`). Database chặn bằng `uq_claim_claimant_found`.
- `file_reference` phải bắt đầu bằng `http://` hoặc `https://`. Chặn `javascript:`, `data:` vì giao diện có thể hiển thị nó thành link.

### Duyệt / từ chối

- ADMIN **không được** xử lý claim mà chính mình là claimant hoặc finder (`403`, xung đột lợi ích).
- Duyệt: tin nhặt phải còn `OPEN`; tin mất liên kết (nếu có) phải còn `OPEN`; tin nhặt chưa có claim nào khác `APPROVED`. Muốn duyệt người khác thì phải từ chối claim đang được duyệt trước (`409`).
- Từ chối được cả claim đã `APPROVED`, ví dụ khi hai bên hẹn trả đồ mà không thành.

### Chia sẻ liên hệ: phải cả hai cùng đồng ý

```mermaid
sequenceDiagram
    participant CL as claimant
    participant S as ClaimService
    participant F as finder
    Note over S: claim APPROVED
    CL->>S: POST /consent
    S-->>CL: claimant_contact_consent = true, chưa thấy số
    F->>S: POST /consent
    S-->>F: finder_contact_consent = true → contact_shared_at = now
    Note over CL,F: Từ giờ mỗi bên thấy contact {full_name, contact_phone} của BÊN KIA
```

- Chỉ đồng ý được khi claim `APPROVED`, tức ADMIN đã thẩm định bằng chứng trước.
- Người đồng ý phải có `contact_phone` trong hồ sơ (`400`).
- Đồng ý hai lần không lỗi, giữ nguyên.
- Khi số đã được mở (`contact_shared_at` khác NULL) thì **không rút lại được** (`409`).
- Claim chuyển sang `REJECTED` hoặc `CANCELLED` → số điện thoại **tự ẩn** (vì không thuộc `CONTACT_VISIBLE`).
- Kể cả ADMIN cũng không gọi được `consent` (`403`): chỉ hai bên mới quyết định về số điện thoại của mình.

### Xác nhận giao nhận / báo không khớp

Sau khi gặp nhau:

- **Đúng đồ:** mỗi bên gọi `handover/confirm`. Hệ thống ghi thời điểm xác nhận riêng của từng bên, gọi lại thì giữ thời điểm cũ. Khi **cả hai** đã xác nhận, ADMIN mới lập được biên bản `IN_PERSON` (xem [handovers](handovers.md)).
- **Đổi ý trước khi có biên bản:** `handover/revoke` xoá xác nhận của mình.
- **Không phải đồ của mình / đồ không khớp:** `handover/dispute` kèm `note`. Claim → `CANCELLED`; lưu `handover_dispute_note` và `handover_disputed_by`. **Tin nhặt và tin mất vẫn `OPEN`**, nên tiếp tục hiện ra và được ghép như cũ; người khác vẫn gửi claim được.

## Khoá dòng và thứ tự khoá

Nhiều thao tác đọc rồi ghi cùng một claim (hai bên bấm "đồng ý" cùng lúc, hai ADMIN cùng duyệt). Service dùng `SELECT … FOR UPDATE` để mỗi lúc chỉ một request được sửa:

- `_lock(claim_id)` khoá dòng claim và đọc lại trạng thái **mới nhất** sau khi chờ khoá (`populate_existing`).
- `_party(claim_id, user)` kiểm tra người gọi là claimant hay finder **trước** khi khoá, để người ngoài không giữ được khoá của claim.
- `lock_for_decision()`, dùng cho duyệt, từ chối và bàn giao, luôn khoá theo đúng thứ tự **tin nhặt → tin mất → claim**. Mọi đường code đều theo thứ tự này. Nếu hai request khoá theo hai thứ tự khác nhau, chúng có thể chờ nhau mãi (deadlock).

Thêm thao tác mới chạm vào cả tin lẫn claim thì hãy dùng lại `lock_for_decision`, đừng tự khoá theo thứ tự khác.

## Hiệu năng: `load_details`

Một trang danh sách 20 claim cần tin nhặt, bằng chứng, claimant và finder của từng claim. Nếu query riêng cho từng claim sẽ mất 20 × 4 câu (lỗi "N+1"). `load_details` gom lại thành **3 câu** cho cả trang: một câu lấy các tin nhặt, một câu lấy các user, một câu lấy các bằng chứng.

## Phụ thuộc

- Dùng: `ReportRepository` từ [reports](reports.md) (khoá và đọc tin), `FoundReportPublic`.
- Được dùng bởi: [handovers](handovers.md) gọi `lock_for_decision()` và `complete()`.
- Database: trigger `campusfind_validate_claim`, các index UNIQUE (xem [database.md](../database.md#claims-yêu-cầu-nhận-đồ)).

## Test

- `tests/integration/test_claims_api.py`: endpoint, service giả lập.
- `tests/integration/test_claims_db.py`: quy tắc nghiệp vụ trên PostgreSQL thật (25 ca).

## Muốn mở rộng?

- **Dùng `UNDER_REVIEW`:** thêm endpoint `POST /claims/{id}/review` (ADMIN), trong service dùng `lock_for_decision(claim_id, admin, {PENDING})` rồi đặt `status = UNDER_REVIEW`. Các nhóm `ACTIVE`/`REJECTABLE` đã có sẵn trạng thái này nên không phải sửa gì thêm.
- **Thêm thao tác cho hai bên:** làm theo mẫu `confirm_handover`: `_party()` → `_lock()` → `_ensure_status()` → sửa → `return await self._read(claim, user)`.
- **Thêm trường hiển thị:** nếu finder cũng được thấy thì thêm vào `ClaimPublic`, nếu không thì thêm vào `ClaimPrivate` và truyền giá trị trong `_to_read()`.
