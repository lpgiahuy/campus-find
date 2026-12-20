# Tài liệu CampusFind

Tài liệu dành cho thành viên nhóm và người clone dự án về, giúp **đọc hiểu code** và **tự viết thêm tính năng**. Cài đặt và chạy dự án xem [README ở thư mục gốc](../README.md). Muốn thấy hệ thống chạy trước khi đọc code: xem [video demo](https://youtu.be/JE0NalIC6To).

## Mới vào dự án? Đọc theo thứ tự này

1. **[architecture.md](architecture.md)**: dự án làm gì, code chia thế nào, một request đi qua những đâu. *(15 phút)*
2. **[core-and-shared.md](core-and-shared.md)**: các thứ mọi module đều dùng: transaction, đăng nhập, lỗi, response chuẩn.
3. **[database.md](database.md)**: 9 bảng, quan hệ, các quy tắc database tự kiểm tra, migration.
4. Các module theo đúng thứ tự của quy trình nghiệp vụ (bảng dưới).
5. **[adding-a-feature.md](adding-a-feature.md)**: làm thử một tính năng từ đầu đến cuối.
6. **[testing.md](testing.md)**: chạy và viết test.

## Tài liệu từng module

| Module | Làm gì | Tài liệu |
| :--- | :--- | :--- |
| `auth` | Đăng ký, đăng nhập, cấp token | [modules/auth.md](modules/auth.md) |
| `users` | Hồ sơ cá nhân, ADMIN khoá tài khoản | [modules/users.md](modules/users.md) |
| `catalog` | Danh mục và địa điểm | [modules/catalog.md](modules/catalog.md) |
| `reports` | Tin mất đồ, tin nhặt được đồ | [modules/reports.md](modules/reports.md) |
| `matching` | Ghép tin, lưu kết quả, thông báo | [modules/matching.md](modules/matching.md) |
| `matching/engine` | Thuật toán chấm điểm 0–100 | [modules/matching-engine.md](modules/matching-engine.md) |
| `claims` | Yêu cầu nhận đồ, chia sẻ liên hệ, xác nhận giao nhận | [modules/claims.md](modules/claims.md) |
| `handovers` | Biên bản bàn giao | [modules/handovers.md](modules/handovers.md) |
| `admin` | Thống kê, tra cứu cho ADMIN | [modules/admin.md](modules/admin.md) |

Mỗi file module có cùng một khung: **Đọc nhanh** → các file → endpoint → quy tắc → phụ thuộc → test → **Muốn mở rộng?**

## Tra nhanh

| Tôi muốn… | Xem |
| :--- | :--- |
| Biết một endpoint cần quyền gì | Bảng "Endpoint" trong file module, hoặc Swagger tại `/docs` |
| Hiểu một mã lỗi (400/401/403/409/422) | [core-and-shared.md › Lỗi](core-and-shared.md#5-lỗi-appcoreexceptionspy) |
| Biết claim đang ở trạng thái nào thì làm được gì | [claims.md › Vòng đời trạng thái](modules/claims.md#vòng-đời-trạng-thái) |
| Biết vì sao hai tin được / không được ghép | [matching.md](modules/matching.md#bước-1-lọc-ứng-viên) và [matching-engine.md](modules/matching-engine.md#4-scorerpy-tổng-điểm-có-trọng-số) |
| Thêm từ đồng nghĩa cho matching | [matching-engine.md › Thêm từ đồng nghĩa](modules/matching-engine.md#thêm-từ-đồng-nghĩa) |
| Nạp lại, làm sạch hoặc khôi phục dữ liệu demo | [scripts/README.md](../scripts/README.md) |
| Đổi dữ liệu điền sẵn trên Swagger | [core-and-shared.md › Dữ liệu mẫu trên Swagger](core-and-shared.md#11-dữ-liệu-mẫu-trên-swagger-appsharedexamplespy) |
| Thêm cột vào bảng | [database.md › Khi cần đổi cấu trúc bảng](database.md#khi-cần-đổi-cấu-trúc-bảng) |
| Ai thấy được trường riêng tư nào | [reports.md › Công khai và riêng tư](modules/reports.md#công-khai-và-riêng-tư), [claims.md › Ba vai trò](modules/claims.md#ba-vai-trò) |

## Thuật ngữ

| Từ | Nghĩa |
| :--- | :--- |
| Tin mất / lost report | Tin do người mất đồ đăng. |
| Tin nhặt / found report | Tin do người nhặt được đồ đăng. |
| finder | Chủ tin nhặt. |
| claimant | Người gửi yêu cầu nhận đồ. |
| match | Một cặp tin mất và tin nhặt có điểm từ 60 trở lên. |
| claim | Yêu cầu nhận lại đồ, gửi lên một tin nhặt. |
| handover | Việc bàn giao đồ, được ghi lại bằng biên bản (`handover_records`). |
| side | `"lost"` hoặc `"found"`: tin đang xét thuộc phía nào. |
| `OPEN` | Tin còn hoạt động: hiện trong danh sách, được ghép, nhận claim. |

## Giữ tài liệu luôn đúng

Sửa code mà làm đổi hành vi (endpoint, quyền, trạng thái, quy tắc) thì sửa file module tương ứng **trong cùng pull request**. Tài liệu cũ sai còn tệ hơn không có tài liệu.
