# CampusFind API — University Lost-and-Found Management

REST API giúp sinh viên đăng tin mất đồ / nhặt được đồ, tự động gợi ý các cặp tin khớp nhau, gửi yêu cầu nhận lại đồ và xác nhận bàn giao.

## 1. Thông tin đồ án

| Nội dung | Thông tin |
| :--- | :--- |
| **Tên đồ án** | CampusFind API - Hệ thống quản lý và tìm kiếm đồ thất lạc trong khuôn viên trường đại học |
| **Môn học** | IE221 - Kỹ thuật lập trình Python |
| **Lớp** | IE221.R11 |
| **Nhóm** | Nhóm 2 |
| **Giảng viên hướng dẫn** | ThS. Phạm Thế Sơn |
| **Học kỳ / Năm học** | 2026 – 2027 (Học kỳ 1) |
| **Video demo** | <https://youtu.be/JE0NalIC6To> |

## 2. Thành viên tham gia

| Vai trò | Họ và tên | MSSV |
| :--- | :--- | :---: |
| Thành viên 1 | Lê Phạm Gia Huy | 24520668 |
| Thành viên 2 | Nguyễn Huy Hoàng | 24520555 |

---

## 3. Cài đặt và chạy (khoảng 10 phút)

Làm lần lượt từng bước. Mỗi bước có phần **"Kiểm tra"** — đúng như mô tả thì mới sang bước tiếp theo. Gặp lỗi thì xem [mục 6](#6-gặp-lỗi-thì-làm-gì).

Hướng dẫn dùng **Windows + PowerShell**. Các lệnh đều chạy trong thư mục gốc của project (thư mục có file `README.md`).

### Bước 1. Cài phần mềm cần có

| Phần mềm | Phiên bản | Tải về |
| :--- | :--- | :--- |
| Python | 3.11 trở lên | <https://www.python.org/downloads/> — khi cài, **tick ô "Add python.exe to PATH"** |
| PostgreSQL | 16 trở lên | <https://www.postgresql.org/download/windows/> — khi cài, **ghi nhớ mật khẩu** bạn đặt cho user `postgres` |
| Git | bản bất kỳ | <https://git-scm.com/download/win> |

Không cần tự tạo database bằng pgAdmin: script ở Bước 5 tự tạo.

**Kiểm tra:** mở PowerShell **mới** và chạy:

```powershell
python --version
```
```powershell
git --version
```

Mỗi lệnh in ra một số phiên bản (ví dụ `Python 3.12.7`). Python phải từ 3.11 trở lên.

### Bước 2. Tải mã nguồn

```powershell
git clone https://github.com/lpgiahuy/campus-find.git
```
```powershell
cd campus-find
```

**Kiểm tra:** chạy `ls`, thấy có `README.md`, `app`, `db`, `alembic.ini`.

### Bước 3. Tạo môi trường Python và cài thư viện

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\Activate.ps1
```
```powershell
pip install -r requirements-dev.txt
```

Nếu lệnh thứ hai báo lỗi *"running scripts is disabled on this system"*, chạy lệnh sau rồi chạy lại lệnh kích hoạt:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**Kiểm tra:** đầu dòng lệnh có chữ **`(.venv)`**, ví dụ `(.venv) PS D:\campus-find>`.

> **Quan trọng:** mỗi lần mở terminal mới phải chạy lại `.venv\Scripts\Activate.ps1`. Thiếu `(.venv)` ở đầu dòng là nguyên nhân của phần lớn lỗi (ví dụ `No module named 'greenlet'`).

### Bước 4. Tạo file cấu hình `.env`

```powershell
Copy-Item .env.example .env
```
```powershell
notepad .env
```

Trong Notepad, tìm dòng `DATABASE_URL` và thay `user:password` bằng `postgres:<mật khẩu PostgreSQL của bạn>`. Ví dụ mật khẩu là `123456`:

```env
DATABASE_URL=postgresql+asyncpg://postgres:123456@localhost:5432/uit-campus-find
```

Lưu file (`Ctrl+S`) rồi đóng Notepad. Các dòng khác giữ nguyên.

- `uit-campus-find` là tên database sẽ được tạo; có thể đổi tên khác nếu muốn.
- Nếu mật khẩu có ký tự `@`, `:`, `/` hoặc `#`, phải thay bằng mã tương ứng: `@` → `%40`, `:` → `%3A`, `/` → `%2F`, `#` → `%23`.
- Nếu PostgreSQL cài với cổng khác `5432`, sửa số `5432` cho đúng.
- File `.env` chỉ nằm trên máy bạn, không đưa lên Git.

### Bước 5. Tạo database và nạp dữ liệu demo

Chỉ một lệnh:

```powershell
python -m scripts.setup_demo
```

Script tự làm 3 việc: tạo database (nếu chưa có), tạo các bảng bằng migration, rồi nạp dữ liệu từ `db/demo_data.sql`.

**Kiểm tra:** cuối cùng in ra:

```
[1/3] Đã tạo database "uit-campus-find".
[2/3] Đã tạo/cập nhật bảng (alembic upgrade head).
[3/3] Đã nạp dữ liệu demo: users 5, lost_reports 5, found_reports 5, claims 5, handover_records 2
Xong. Chạy server: uvicorn app.main:app --reload
```

Muốn xoá hết dữ liệu và nạp lại bản demo gốc (ví dụ sau khi đã thử nghiệm lung tung):

```powershell
python -m scripts.setup_demo --reset
```

### Bước 6. Chạy server

```powershell
uvicorn app.main:app --reload
```

**Kiểm tra:** terminal in ra `Uvicorn running on http://127.0.0.1:8000`. Mở trình duyệt:

- **Swagger UI (thử API):** <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health> — trả về `"success": true`
- ReDoc: <http://localhost:8000/redoc>

Giữ terminal này mở trong lúc dùng. Nhấn `Ctrl+C` để dừng server.

---

## 4. Tài khoản và dữ liệu demo

Mọi tài khoản dùng chung mật khẩu **`password123`**.

| Email | Vai trò | Trong dữ liệu demo |
| :--- | :--- | :--- |
| `admin1@example.com` | ADMIN | Duyệt yêu cầu nhận đồ, lập biên bản bàn giao |
| `admin2@example.com` | ADMIN | Admin dự phòng |
| `user1@example.com` | USER | Người mất đồ (ví, tai nghe AirPods, …) |
| `user2@example.com` | USER | Người nhặt được đồ |
| `user3@example.com` | USER | Người mất giáo trình |

Dữ liệu có sẵn:

- 8 danh mục, 9 địa điểm; 5 tin mất đồ và 5 tin nhặt được đồ.
- 2 cặp tin được hệ thống đánh giá khớp cao.
- 5 yêu cầu nhận đồ (claim) ở đủ các trạng thái cuối: 2 đã bàn giao xong, 1 bị từ chối, 1 người gửi tự rút, 1 bị huỷ vì khi gặp trực tiếp thấy không khớp.
- 2 biên bản bàn giao trực tiếp, mỗi biên bản có xác nhận của cả hai bên.

Mọi máy chạy Bước 5 đều có **đúng cùng dữ liệu này** (kể cả id), nên có thể dùng chung id khi hướng dẫn nhau.

### Đăng nhập trên Swagger

1. Mở <http://localhost:8000/docs>, tìm `POST /api/v1/auth/login`, bấm **Try it out**.
2. Chọn tài khoản trong ô **Examples** (body tự điền), rồi bấm **Execute**.
3. Trong response, copy giá trị `access_token` (không lấy dấu ngoặc kép).
4. Bấm nút **Authorize** ở đầu trang, dán token, bấm **Authorize** rồi **Close**.
5. Thử `GET /api/v1/admin/stats` → phải trả về 200 với số liệu thống kê.

Các API khác cũng điền sẵn ID và body theo dữ liệu demo. Xem cả luồng từ đăng tin đến bàn giao trong [video demo](https://youtu.be/JE0NalIC6To). Muốn tự chạy lại luồng đó từ đầu: xem [`demo_db`](scripts/README.md#demo_db-làm-sạch-để-demo-rồi-khôi-phục).

Đổi sang tài khoản khác: bấm **Authorize** → **Logout**, rồi làm lại từ bước 1.

---

## 5. Lần sau mở lại project

```powershell
cd campus-find
```
```powershell
.venv\Scripts\Activate.ps1
```
```powershell
uvicorn app.main:app --reload
```

Khi `git pull` về code mới, chạy thêm hai lệnh sau trước khi chạy server (cài thư viện mới nếu có và cập nhật bảng):

```powershell
pip install -r requirements-dev.txt
```
```powershell
alembic upgrade head
```

---

## 6. Gặp lỗi thì làm gì

| Thông báo lỗi | Nguyên nhân | Cách sửa |
| :--- | :--- | :--- |
| `python` is not recognized | Python chưa có trong PATH | Cài lại Python, tick **"Add python.exe to PATH"**, rồi mở PowerShell mới |
| `running scripts is disabled on this system` | PowerShell chặn script | Chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` rồi kích hoạt lại `.venv` |
| `No module named 'greenlet'`, `No module named 'fastapi'`, … | Chưa kích hoạt `.venv` (đầu dòng thiếu `(.venv)`) | Chạy `.venv\Scripts\Activate.ps1` |
| `Field required` … `DATABASE_URL` | Chưa có file `.env` | Làm lại Bước 4 |
| `Không kết nối được PostgreSQL` / `password authentication failed` | Sai mật khẩu, sai cổng, hoặc PostgreSQL chưa chạy | Kiểm tra lại `DATABASE_URL` trong `.env`; mở **Services** của Windows, khởi động dịch vụ `postgresql-x64-...` |
| `permission denied to create database` | User trong `.env` không có quyền tạo database | Dùng user `postgres`, hoặc tạo database trống bằng pgAdmin rồi chạy lại Bước 5 |
| `Database đã có dữ liệu` | Đã nạp trước đó | Không cần làm gì; hoặc chạy `python -m scripts.setup_demo --reset` để nạp lại |
| `[WinError 10048]` / port 8000 đang được dùng | Đã có một server khác chạy | Đóng terminal đang chạy server cũ, hoặc chạy `uvicorn app.main:app --reload --port 8001` rồi mở <http://localhost:8001/docs> |
| Đăng nhập trả về 401 | Sai email/mật khẩu | Dùng đúng email ở [mục 4](#4-tài-khoản-và-dữ-liệu-demo), mật khẩu `password123` |
| API trả về 401 dù đã đăng nhập | Chưa dán token vào **Authorize**, hoặc token đã hết hạn (sau 60 phút) | Đăng nhập lại và dán token mới |

---

## 7. Dành cho người phát triển

Tài liệu đọc hiểu code (kiến trúc, database, từng module, cách thêm tính năng) nằm trong [docs/](docs/README.md). Cách dùng các script chuẩn bị database: [scripts/](scripts/README.md).

### Chạy test

```powershell
python -m pytest
```

Test có dùng database cần một database PostgreSQL **trống, riêng cho test** (tuyệt đối không trỏ vào database đang dùng, vì test sẽ ghi đè dữ liệu):

```powershell
$env:TEST_DATABASE_URL="postgresql+asyncpg://postgres:MAT_KHAU@localhost:5432/campusfind_test"
```
```powershell
python -m pytest
```
```powershell
Remove-Item Env:TEST_DATABASE_URL
```

Nếu không đặt `TEST_DATABASE_URL`, các test cần database sẽ được bỏ qua.

### Migration

Cấu trúc bảng được quản lý bằng Alembic trong `alembic/versions/`. Khi sửa model, tạo file migration mới (không sửa migration cũ), rồi mọi người cập nhật bằng `alembic upgrade head`. Kiểm tra phiên bản hiện tại bằng `alembic current`.

### Database trống không có dữ liệu demo

Nếu chỉ cần bảng trống cùng một tài khoản admin do bạn tự đặt (thay cho Bước 5):

```powershell
alembic upgrade head
```
```powershell
python -m scripts.seed_demo --admin-email admin@example.com --admin-name "Campus Admin"
```

Script sẽ hỏi mật khẩu admin (tối thiểu 8 ký tự) và thêm vài danh mục, địa điểm mẫu.

### CI

GitHub Actions chạy toàn bộ test (kể cả test migration trên PostgreSQL tạm) mỗi khi push, mở pull request, hoặc khi kích hoạt thủ công ở tab **Actions**.
