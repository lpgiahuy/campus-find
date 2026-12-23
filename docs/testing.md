# Kiểm thử

> **Đọc nhanh.** Chạy `python -m pytest`. Test chia hai nhóm: **unit** (không cần database) và **integration** (gọi API, một số chạy trên PostgreSQL thật). Test cần database sẽ **tự bỏ qua** nếu bạn chưa đặt biến `TEST_DATABASE_URL`.

## 1. Chạy test

```powershell
python -m pytest
```

Chạy thêm các test cần database (dùng một database **trống, riêng cho test**, vì test sẽ ghi vào đó):

```powershell
$env:TEST_DATABASE_URL="postgresql+asyncpg://postgres:MAT_KHAU@localhost:5432/campusfind_test"
```
```powershell
python -m pytest
```

Một vài cách chạy hay dùng:

```powershell
python -m pytest tests/unit
```
```powershell
python -m pytest tests/integration/test_claims_db.py
```
```powershell
python -m pytest -k "consent"
```

GitHub Actions ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) chạy toàn bộ test trên PostgreSQL 16 và Python 3.12 mỗi lần push hoặc mở pull request.

## 2. Ba kiểu test trong dự án

### a) Unit test: hàm Python thuần

Nằm ở `tests/unit/`. Gọi hàm trực tiếp, không cần server hay database.

```python
def test_alias_backpack():
    assert apply_aliases("Backpack", ITEM_ALIASES) == "balo"
```

### b) Test API với service giả lập

Ví dụ: `test_claims_api.py`, `test_reports_api.py`. Test gửi HTTP request thật vào app, nhưng **thay** database và service bằng đồ giả qua `app.dependency_overrides`. Dùng kiểu này để kiểm tra: đường dẫn đúng, mã HTTP đúng, schema response đúng, lỗi được đổi thành JSON đúng.

```python
service = AsyncMock(spec=ClaimService)
service.create.return_value = make_private()

app.dependency_overrides[get_db] = dummy_db
app.dependency_overrides[get_service(ClaimService)] = lambda: service
app.dependency_overrides[get_current_user] = make_user
try:
    resp = await client.post("/api/v1/claims", json={...})
    assert resp.status_code == 201
finally:
    app.dependency_overrides.clear()
```

`get_service` có `@lru_cache`, nên `get_service(ClaimService)` trong test trả về **đúng** hàm mà controller đang dùng. Vì vậy override mới có tác dụng.

Fixture `client` (trong [`tests/conftest.py`](../tests/conftest.py)) tạo `httpx.AsyncClient` gọi thẳng vào app, không cần mở server.

### c) Test trên PostgreSQL thật

Ví dụ: `test_claims_db.py`, `test_handovers_db.py`, `test_matching_results.py`. Gọi service thật với session thật, để kiểm tra những gì chỉ database mới làm được: index UNIQUE, trigger, khoá dòng, upsert.

Mẫu chung:

```python
TEST_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_URL, reason="...")

@pytest.fixture
async def env():
    engine = create_async_engine(TEST_URL)
    async with engine.connect() as conn:
        trans = await conn.begin()
        try:
            await conn.run_sync(Base.metadata.create_all)
            session = AsyncSession(bind=conn, join_transaction_mode="create_savepoint", ...)
            # tạo user, danh mục, tin… rồi yield
        finally:
            await trans.rollback()   # mọi thứ bị huỷ, database test lại trống
```

- Toàn bộ test chạy trong một transaction rồi **rollback**, nên database test luôn trống cho test tiếp theo (và cho `test_migration.py`).
- `join_transaction_mode="create_savepoint"`: khi một ca cố tình gây lỗi (ví dụ claim trùng), chỉ savepoint bị huỷ, dữ liệu chuẩn bị sẵn vẫn còn.
- `Base.metadata.create_all` tạo bảng từ model, **không** có trigger. Test nào cần trigger thì dùng database đã chạy migration (`test_migration.py` chạy `alembic upgrade head` thật).

## 3. Test nào kiểm module nào

| Module | Test |
| :--- | :--- |
| core | `unit/test_config.py`, `unit/test_security.py`, `integration/test_exception_handlers.py`, `integration/test_api_quality.py`, `integration/test_health_and_auth.py` |
| auth | `integration/test_auth_api.py` |
| users | `integration/test_users_api.py`, `unit/test_vietnamese_validation.py` |
| catalog | `integration/test_catalog_api.py` |
| reports | `integration/test_reports_api.py` |
| matching engine | `unit/test_normalizer.py`, `unit/test_fuzzy.py`, `unit/test_scorer.py` |
| matching | `integration/test_matching_api.py`, `integration/test_matching_candidates.py`, `integration/test_matching_results.py` |
| claims | `integration/test_claims_api.py`, `integration/test_claims_db.py` |
| handovers | `integration/test_handovers_api.py`, `integration/test_handovers_db.py` |
| admin | `integration/test_admin_api.py` |
| Swagger (`shared/examples.py`) | `integration/test_swagger_examples.py`: dữ liệu điền sẵn hợp lệ, mọi body và path ID đều có mẫu (trừ `DELETE`), PATCH từ chối `null` |
| migration | `integration/test_migration.py` |

## 4. Khi thêm tính năng, nên viết test gì?

| Bạn thêm | Viết |
| :--- | :--- |
| Hàm tính toán thuần (engine, validator) | Unit test, nhiều ca biên (rỗng, có dấu, quá dài…). |
| Endpoint mới | Test API: mã thành công, `401` khi không có token, `403` khi sai quyền, `422` khi body sai. Thêm dữ liệu mẫu cho Swagger, nếu không `test_swagger_examples.py` sẽ báo thiếu. |
| Quy tắc phụ thuộc database (trùng, khoá, trạng thái, nhiều bảng cùng đổi) | Test trên PostgreSQL thật. |
| Migration | Chạy `alembic upgrade head` trên database trống và để `test_migration.py` kiểm tra. |

`asyncio_mode = "auto"` đã bật trong `pyproject.toml`, nên hàm test `async def` chạy được luôn mà không cần decorator.
