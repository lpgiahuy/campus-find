from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from app.core.config import settings

# Async SQLAlchemy engine
# Engine async: quản lý pool kết nối tới database, dùng chung cho cả ứng dụng
async_engine = create_async_engine(
    settings.DATABASE_URL,  # chuỗi kết nối (driver asyncpg)
    echo=settings.DEBUG,    # True thì in mọi câu SQL ra log
    hide_parameters=True,   # không in tham số SQL (email, hash mật khẩu) ra log và lỗi
    future=True,            # bật truy vấn  kiểu 2.0 (chỉ cần ở SQLAlchemy 1.4; bản 2.x đã mặc định, bỏ được)
    pool_pre_ping=True,     # kiểm tra kết nối còn sống trước khi dùng, hỏng thì mở lại
)

# Async session factory: mỗi lần gọi async_session_maker() tạo ra một session mới
async_session_maker = async_sessionmaker(
    bind=async_engine,       # session lấy kết nối từ engine ở trên, nói cho session biết nó nói chuyện với database nào
    class_=AsyncSession,     # loại session được tạo ra, AsyncSession tức session bất đồng bộ, trong lúc await DB, server xử lý request khác
    expire_on_commit=False,  # commit xong object vẫn giữ giá trị, đọc tiếp được
    autoflush=False,         # add/sửa xong chưa gửi xuống DB ngay; cần thì gọi flush()
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency cung cấp AsyncSession cho mỗi request: tự commit khi thành công, rollback khi lỗi.

    Input:
        Không có.
    Output:
        AsyncGenerator[AsyncSession, None]: Session DB dùng trong phạm vi một request.
    """
    async with async_session_maker() as session:
        try:
            yield session # đưa session cho API, chờ API chạy xong
            await session.commit() # không lỗi: lưu hẳn thay đổi
        except Exception:
            await session.rollback() # có lỗi: hủy thay đổi chưa commit
            raise
        finally:
            await session.close() # luôn đóng session, trả kết nối về pool

