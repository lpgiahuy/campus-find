from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# BaseSettings: tự đọc cấu hình từ biến môi trường / file .env và kiểm tra đúng kiểu
class Settings(BaseSettings):
    """Cấu hình toàn ứng dụng, đọc từ biến môi trường và file .env.

    Gom các thông số: thông tin ứng dụng, server, chuỗi kết nối PostgreSQL,
    khóa bí mật JWT và danh sách CORS origin; tự validate kiểu dữ liệu khi khởi tạo.
    """
    # Application Basics
    APP_NAME: str = "CampusFind API"
    APP_ENV: str = "development"
    DEBUG: bool = True # bật log chi tiết và in câu SQL
    API_V1_PREFIX: str = "/api/v1"

    # Server Settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # PostgreSQL Database Connection
    DATABASE_URL: str
    SYNC_DATABASE_URL: str | None = None

    # URL đồng bộ cho Alembic: ưu tiên SYNC_DATABASE_URL, không có thì đổi asyncpg -> psycopg2, asyncpg: driver bất đồng bộ cho API; psycopg2: driver đồng bộ cho Alembic
    @property
    def sync_database_url(self) -> str:
        """Suy ra URL kết nối đồng bộ (psycopg2) cho Alembic nếu chưa cấu hình riêng.

        Input:
            Không có (dùng DATABASE_URL và SYNC_DATABASE_URL của instance).
        Output:
            str: SYNC_DATABASE_URL nếu có, ngược lại là DATABASE_URL đổi driver asyncpg sang psycopg2.
        """
        if self.SYNC_DATABASE_URL:
            return self.SYNC_DATABASE_URL
        return self.DATABASE_URL.replace(
            "postgresql+asyncpg://", "postgresql+psycopg2://"
        )

    # JWT Authentication
    JWT_SECRET_KEY: str

    # CORS: các origin (địa chỉ frontend) được phép gọi API từ trình duyệt
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]

    # Pydantic đã tự đổi "true"/"false"/"1"/"0"; hàm này chỉ thêm "dev"/"prod"/"release"...
    @field_validator("DEBUG", mode="before") # chạy trước bước tự chuyển kiểu của Pydantic, v còn là giá trị thô
    @classmethod
    def parse_debug(cls, v: bool | str) -> bool:
        """Chuyển giá trị DEBUG từ chuỗi môi trường sang bool.

        Input:
            v (bool | str): Giá trị thô, ví dụ "true", "0", "production".
        Output:
            bool: True cho các giá trị kiểu bật/dev, False cho các giá trị kiểu tắt/prod.
        Raises:
            ValueError: Giá trị không thuộc tập được hỗ trợ.
        """
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            val = v.strip().lower()
            if val in ("true", "1", "yes", "y", "t", "on", "dev", "development"):
                return True
            if val in (
                "false",
                "0",
                "no",
                "n",
                "f",
                "off",
                "release",
                "prod",
                "production",
            ):
                return False
            raise ValueError(f"DEBUG không hợp lệ: {v}")
        raise ValueError(f"DEBUG không hợp lệ: {v}")

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: str | list[str]) -> list[str]:
        """Chuẩn hóa BACKEND_CORS_ORIGINS thành danh sách origin.

        Input:
            v (str | list[str]): Chuỗi các origin cách nhau bởi dấu phẩy, chuỗi JSON, hoặc list.
        Output:
            list[str]: Danh sách origin đã tách và bỏ khoảng trắng (chuỗi JSON để pydantic tự parse).
        Raises:
            ValueError: Kiểu dữ liệu không hợp lệ.
        """
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # Quy định cách Settings đọc cấu hình
    model_config = SettingsConfigDict(
        env_file=".env",            # đọc từ file .env ở thư mục đang chạy lệnh
        env_file_encoding="utf-8",  # đọc file bằng UTF-8, để chữ tiếng Việt không bị lỗi
        extra="ignore",             # biến thừa trong .env thì bỏ qua, không báo lỗi
        case_sensitive=True,        # tên biến phải đúng hoa/thường
    )


settings = Settings()
