# Cơ sở dữ liệu

> **Đọc nhanh.** CampusFind dùng PostgreSQL với 9 bảng. Model Python nằm ở [`app/db/models.py`](../app/db/models.py), còn cấu trúc thật của database do Alembic tạo trong [`alembic/versions/`](../alembic/versions/). Ngoài code Python, chính database cũng tự kiểm tra một số quy tắc (CHECK, UNIQUE, trigger). Vì vậy có những lỗi đến từ database chứ không phải từ code Python.

## 1. Sơ đồ quan hệ

```mermaid
erDiagram
    users ||--o{ lost_reports : "đăng"
    users ||--o{ found_reports : "đăng"
    categories ||--o{ lost_reports : "phân loại"
    categories ||--o{ found_reports : "phân loại"
    locations ||--o{ lost_reports : "nơi mất"
    locations ||--o{ found_reports : "nơi nhặt"
    lost_reports ||--o{ matches : ""
    found_reports ||--o{ matches : ""
    found_reports ||--o{ claims : "được yêu cầu nhận"
    lost_reports |o--o{ claims : "liên kết (tuỳ chọn)"
    users ||--o{ claims : "claimant_id / reviewed_by"
    claims ||--o{ claim_evidence : "bằng chứng"
    claims ||--o| handover_records : "biên bản"
    users ||--o{ handover_records : "verified_by"
```

Cách đọc: một user đăng nhiều tin mất (`lost_reports`) và nhiều tin nhặt (`found_reports`). Hệ thống ghép mỗi cặp tin mất và tin nhặt thành một dòng `matches`. Người mất đồ gửi `claims` (yêu cầu nhận đồ) lên một tin nhặt. Khi ADMIN chốt bàn giao, claim đó có đúng một `handover_records`.

Tất cả khoá ngoại đều là `ON DELETE RESTRICT`: không thể xoá một dòng khi còn dòng khác trỏ tới nó. Ví dụ, danh mục đang có tin dùng thì không xoá được (API trả `409`).

## 2. Từng bảng

Mọi bảng đều có khoá chính `id` kiểu UUID do database tự sinh (`gen_random_uuid()`). Mọi cột thời gian đều có múi giờ (`TIMESTAMPTZ`).

### `users`: tài khoản

| Cột | Ý nghĩa |
| :--- | :--- |
| `email` | Duy nhất, **không phân biệt hoa thường** (index `uq_users_email_lower` trên `lower(email)`). |
| `password_hash` | Mật khẩu đã băm bằng argon2, không bao giờ lưu mật khẩu gốc. |
| `full_name` | Họ tên, không được rỗng. |
| `role` | `USER` hoặc `ADMIN`. Đăng ký qua API luôn ra `USER`; không có API tạo ADMIN, chỉ có từ dữ liệu demo (`setup_demo`) hoặc script `seed_demo`. |
| `contact_phone` | Số điện thoại, có thể NULL. Bắt buộc phải có trước khi đồng ý chia sẻ liên hệ trong claim. |
| `is_active` | `false` = tài khoản bị khoá, mọi request kèm token của user đó trả `403`. |
| `created_at`, `updated_at` | `updated_at` do trigger tự cập nhật mỗi lần sửa dòng. |

### `categories` / `locations`: danh mục và địa điểm

Hai bảng có cấu trúc giống nhau: `name` (duy nhất, không phân biệt hoa thường), `description`, `is_active`. Thay vì xoá, đặt `is_active = false` để ngừng dùng mà vẫn giữ được các tin cũ.

### `lost_reports`: tin mất đồ

| Cột | Ý nghĩa |
| :--- | :--- |
| `user_id` | Người đăng (lấy từ token, client không gửi lên được). |
| `category_id`, `location_id` | Danh mục và khu vực mất. |
| `location_detail` | Vị trí cụ thể, ví dụ "Phòng B1.12". **Công khai** để người nhặt đối chiếu. |
| `item_name`, `color` | Tên đồ và màu, dùng để chấm điểm ghép. |
| `lost_at` | Thời điểm mất, không được ở tương lai. |
| `description_public` | Mô tả ai cũng xem được. |
| `private_identifiers` | Đặc điểm nhận dạng riêng (số serie, vết xước…), chỉ chủ tin và ADMIN thấy. |
| `status` | `OPEN` → `RESOLVED` (đã nhận lại đồ) hoặc `CLOSED` (chủ tin tự đóng). |

### `found_reports`: tin nhặt được đồ

Giống `lost_reports`, chỉ khác ở mấy điểm:

- `found_at` thay cho `lost_at`.
- `storage_note`: đồ đang được giữ ở đâu. Riêng tư.
- `location_detail`: **riêng tư**, ngược với tin mất. Người nhặt giữ kín chi tiết này để kiểm tra người đến nhận có thật là chủ không.
- `status`: `OPEN` → `RETURNED` (đã trả đồ) hoặc `CLOSED`.

### `matches`: cặp tin mất và tin nhặt có khả năng khớp

| Cột | Ý nghĩa |
| :--- | :--- |
| `lost_report_id`, `found_report_id` | Cặp tin. Mỗi cặp chỉ có một dòng (`uq_match_lost_found`). |
| `score` | Điểm 0–100. Chỉ lưu cặp đạt từ 60 trở lên (MEDIUM/HIGH). |
| `score_breakdown` | JSON điểm thành phần (tên, danh mục, màu, địa điểm, thời gian). |
| `algorithm_version` | Hiện là `rules-v1`. |
| `calculated_at` | Lần tính gần nhất. |
| `lost_notified_at` / `found_notified_at` | Lúc báo cho từng bên (chỉ với match HIGH). NULL = chưa báo. |
| `lost_seen_at` / `found_seen_at` | Lúc từng bên đã xem. NULL = chưa đọc. |

### `claims`: yêu cầu nhận đồ

| Cột | Ý nghĩa |
| :--- | :--- |
| `found_report_id` | Tin nhặt muốn nhận. |
| `lost_report_id` | Tin mất của chính người gửi (tuỳ chọn). |
| `claimant_id` | Người gửi yêu cầu. |
| `reviewed_by`, `review_note` | ADMIN đã duyệt hoặc từ chối, kèm ghi chú. |
| `status` | `PENDING`, `UNDER_REVIEW`, `APPROVED`, `REJECTED`, `WITHDRAWN`, `CANCELLED`, `COMPLETED`. Xem [modules/claims.md](modules/claims.md). |
| `reason` | Lý do / mô tả vì sao đồ là của mình. |
| `claimant_contact_consent`, `finder_contact_consent` | Từng bên có đồng ý chia sẻ số điện thoại không. |
| `contact_shared_at` | Lúc cả hai cùng đồng ý, tức lúc số điện thoại được mở. |
| `claimant_handover_confirmed_at`, `finder_handover_confirmed_at` | Từng bên xác nhận đã gặp và giao/nhận đúng đồ. |
| `handover_dispute_note`, `handover_disputed_by` | Một bên báo gặp nhưng đồ không khớp (luôn đi cùng nhau: có cái này thì có cái kia). |

Ràng buộc quan trọng:

- Một người chỉ gửi **một** claim cho mỗi tin nhặt (`uq_claim_claimant_found`).
- Mỗi tin nhặt chỉ có **tối đa một** claim `APPROVED` (`uq_claims_one_approved_per_found`) và **tối đa một** claim `COMPLETED` (`uq_claims_one_completed_per_found`).
- Claim ở trạng thái `APPROVED`, `REJECTED`, `COMPLETED` bắt buộc có `reviewed_by`.

### `claim_evidence`: bằng chứng của claim

`claim_id`, `evidence_text` (bắt buộc), `file_reference` (link http/https, tuỳ chọn). Mỗi claim có tối đa 10 bằng chứng (giới hạn ở code Python).

### `handover_records`: biên bản bàn giao

| Cột | Ý nghĩa |
| :--- | :--- |
| `claim_id` | Duy nhất: mỗi claim có tối đa một biên bản. |
| `verified_by` | ADMIN lập biên bản. |
| `method` | `IN_PERSON` (hai bên tự gặp nhau) hoặc `ADMIN_ASSISTED` (ADMIN chứng kiến). |
| `confirmation_note` | Ghi chú. |
| `handed_over_at` | Thời điểm bàn giao. |

Biên bản **không sửa được** sau khi tạo (trigger chặn `UPDATE`).

## 3. Quy tắc nằm trong database (trigger)

Các trigger này được tạo trong [`initial_schema.sql`](../alembic/versions/initial_schema.sql). Code Python cũng kiểm tra các quy tắc tương tự trước khi ghi, nên bình thường người dùng sẽ thấy lỗi từ Python. Trigger là lớp chặn cuối cùng, phòng khi có đường code nào quên kiểm tra.

| Trigger | Chặn điều gì |
| :--- | :--- |
| `campusfind_touch_updated_at` | Tự đặt `updated_at = now()` mỗi lần `UPDATE` trên `users`, `lost_reports`, `found_reports`, `claims`. Code Python **không** tự đặt `updated_at`, nên sau khi ghi phải `refresh()` để đọc giá trị mới. |
| `campusfind_validate_claim` | Không cho claim tin nhặt do chính mình đăng; `lost_report_id` phải là tin của chính người gửi. |
| `campusfind_validate_handover` | Chỉ lập biên bản khi claim `APPROVED`, người lập là ADMIN đang hoạt động, tin nhặt còn `OPEN`, chưa có biên bản nào khác. Cấm sửa biên bản. |

## 4. Migration

Mỗi file trong `alembic/versions/` là một bước thay đổi cấu trúc, chạy nối tiếp nhau:

| File | Nội dung |
| :--- | :--- |
| `0001_initial.py` | Tạo 9 bảng, index, trigger từ `initial_schema.sql`. Chỉ chạy trên database trống. |
| `0002_one_approved_claim.py` | Index: mỗi tin nhặt chỉ một claim `APPROVED`. |
| `0003_location_detail.py` | Thêm cột `location_detail` cho tin mất và tin nhặt. |
| `0004_drop_allow_contact_sharing.py` | Bỏ cột `users.allow_contact_sharing` vì không dùng tới (việc chia sẻ liên hệ quyết định theo từng claim). |
| `0005_handover_confirmation.py` | Thêm các cột xác nhận / tranh chấp bàn giao vào `claims`. |

Các lệnh hay dùng:

```powershell
alembic upgrade head
```
```powershell
alembic current
```

### Khi cần đổi cấu trúc bảng

1. Sửa model trong `app/db/models.py`.
2. Tạo file migration **mới** `alembic/versions/0006_<ten_ngan>.py`, đặt `down_revision` là revision mới nhất (hiện là `0005_handover_confirmation`). **Không sửa migration cũ**, vì máy của người khác đã chạy nó rồi.
3. Viết cả `upgrade()` lẫn `downgrade()`. Dự án viết SQL trực tiếp bằng `op.execute(...)` và dùng `IF EXISTS` / `IF NOT EXISTS`, xem file `0003` làm mẫu.
4. Chạy `alembic upgrade head` rồi chạy test. `tests/integration/test_migration.py` kiểm tra migration với PostgreSQL thật.
5. Thêm cột mới thì nên cho phép NULL hoặc có giá trị mặc định, để các dòng cũ không bị lỗi.

> Model trong `models.py` và database phải luôn khớp nhau. Model chỉ là cách Python "nhìn" bảng; Alembic mới là thứ tạo bảng thật. Sửa model mà quên viết migration thì code chạy trên máy bạn có thể vẫn lỗi trên máy người khác.
