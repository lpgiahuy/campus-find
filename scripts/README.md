# Thư mục `scripts`

> **Đọc nhanh.** Đây là các lệnh chạy tay để chuẩn bị database. Server không dùng tới chúng khi chạy. Người mới clone dự án về chỉ cần **`setup_demo`**.

| Script | Dùng khi | Có xoá dữ liệu không? |
| :--- | :--- | :--- |
| [`setup_demo.py`](setup_demo.py) | Cài dự án lần đầu, hoặc muốn quay về bộ dữ liệu demo gốc | Chỉ khi thêm `--reset` |
| [`seed_demo.py`](seed_demo.py) | Muốn database trống, chỉ có một ADMIN do bạn tự đặt | Không |
| [`demo_db.py`](demo_db.py) | Muốn chạy lại hoặc quay video luồng demo từ đầu, xong trả dữ liệu về như cũ | `clean` và `restore` có |

## Trước khi chạy

- Đã kích hoạt `.venv` và có file `.env` (Bước 3 và 4 trong [README gốc](../README.md#3-cài-đặt-và-chạy-khoảng-10-phút)).
- PostgreSQL đang chạy.
- Đứng ở **thư mục gốc của project** và gọi theo dạng `python -m scripts.<tên>`. Đứng ở thư mục khác, hoặc gọi thẳng `python scripts/demo_db.py`, sẽ lỗi `No module named 'scripts'`.

Cả ba script đều lấy database từ `DATABASE_URL` trong `.env` (`seed_demo` ưu tiên `SYNC_DATABASE_URL` nếu có đặt). Hãy xem lại tên database trong đó trước khi chạy lệnh có xoá dữ liệu.

## `setup_demo`: cài database demo

```powershell
python -m scripts.setup_demo
```

Script làm 3 việc: tạo database nếu chưa có, chạy migration (`alembic upgrade head`), nạp [`db/demo_data.sql`](../db/demo_data.sql). Nếu bảng `users` đã có dữ liệu thì script dừng lại, không nạp đè.

Xoá **toàn bộ** dữ liệu trong 9 bảng (kể cả tài khoản) rồi nạp lại bản demo gốc:

```powershell
python -m scripts.setup_demo --reset
```

Tài khoản và dữ liệu có sẵn: xem [README gốc, mục 4](../README.md#4-tài-khoản-và-dữ-liệu-demo).

## `seed_demo`: chỉ tạo ADMIN và danh mục mẫu

Script này không tự tạo database hay bảng. Tạo database trống trước (ví dụ bằng pgAdmin), rồi chạy:

```powershell
alembic upgrade head
```
```powershell
python -m scripts.seed_demo --admin-email admin@example.com --admin-name "Campus Admin"
```

Script hỏi mật khẩu hai lần (tối thiểu 8 ký tự), tạo tài khoản ADMIN, thêm 4 danh mục và 4 địa điểm mẫu. Danh mục, địa điểm trùng tên thì bỏ qua. Email đã tồn tại thì báo lỗi và không thay đổi gì.

## `demo_db`: làm sạch để demo rồi khôi phục

Dùng khi muốn chạy luồng đăng tin → ghép tin → claim → bàn giao từ đầu, mà vẫn giữ được dữ liệu đang có. Chạy theo đúng thứ tự:

**1. Lưu dữ liệu hiện tại** (chỉ cần một lần)

```powershell
python -m scripts.demo_db snapshot
```

Toàn bộ database được lưu vào `db/snapshots/before_demo.dump`, kèm file `.json` chứa số dòng và mã băm từng bảng. Script khôi phục thử vào một database tạm và so với bản gốc; giống hệt thì mới giữ file.

**2. Dừng server, rồi làm sạch**

```powershell
python -m scripts.demo_db clean
```

Xoá tin mất, tin nhặt, match, claim, bằng chứng và biên bản. **Giữ lại** tài khoản, danh mục và địa điểm. Khởi động lại server rồi demo.

Sau bước này, tin mất, tin nhặt, match, claim và biên bản **đầu tiên** được tạo sẽ nhận đúng ID đã điền sẵn trên Swagger ([`app/shared/examples.py`](../app/shared/examples.py)), nên cứ bấm **Execute** là chạy, không phải copy ID. Từ bản ghi thứ hai trở đi, ID lại ngẫu nhiên như bình thường.

Muốn demo lại từ đầu thì chạy lại `clean`. Những gì tạo trong lần demo trước sẽ mất.

**3. Dừng server, rồi trả dữ liệu về như cũ**

```powershell
python -m scripts.demo_db restore
```

Nạp lại snapshot, gỡ cơ chế ID cố định, rồi so từng bảng với lúc lưu. Mọi thứ tạo **sau** khi lưu snapshot sẽ mất. Không cần chạy `clean` trước.

### Lưu ý

- Cần `pg_dump` và `pg_restore` (có sẵn khi cài PostgreSQL). Script tự tìm trong PATH, rồi trong `C:\Program Files\PostgreSQL`.
- User trong `DATABASE_URL` cần quyền tạo database (để khôi phục thử). User `postgres` có sẵn quyền này.
- `db/snapshots/` không đưa lên Git, nên snapshot chỉ nằm trên máy bạn. Đừng xoá file trước khi `restore`.
- Đang demo dở thì quay về bằng `restore`, đừng dùng `setup_demo --reset`: lệnh đó không gỡ cơ chế ID cố định.

## Gặp lỗi

| Thông báo | Cách xử lý |
| :--- | :--- |
| `No module named 'scripts'` | Chạy từ thư mục gốc, theo dạng `python -m scripts.<tên>`. |
| `Không kết nối được PostgreSQL` / `Không kết nối hoặc thao tác được PostgreSQL` | Kiểm tra PostgreSQL đang chạy và `DATABASE_URL` trong `.env`. |
| `Database đã có dữ liệu` | Không cần làm gì, hoặc dùng `--reset` nếu thật sự muốn xoá và nạp lại. |
| `Chưa có snapshot` | Chạy `python -m scripts.demo_db snapshot` trước. |
| `Đã có db/snapshots/before_demo.dump` | Vẫn cần bản cũ thì đổi tên **cả hai** file `.dump` và `.json`, rồi lưu bản mới. |
| `Dữ liệu hiện tại khác snapshot nên chưa xoá gì` | Dữ liệu đã đổi từ lúc lưu. Đổi tên hai file cũ, lưu snapshot mới, rồi `clean`. |
| `Không tìm thấy pg_dump` | Thêm thư mục `bin` của PostgreSQL vào PATH. |
