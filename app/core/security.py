"""Security & Authentication utilities (Password hashing, JWT)."""
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.exceptions import UnauthorizedError

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE = timedelta(minutes=60)

# Cùng thuật toán với scripts/seed_demo.py để admin seed đăng nhập được.
_password_hash = PasswordHash.recommended()
# Dùng khi email không tồn tại để thời gian phản hồi giống khi sai mật khẩu.
DUMMY_PASSWORD_HASH = _password_hash.hash("campusfind-dummy-password")


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng thuật toán khuyến nghị của pwdlib.

    Input:
        password (str): Mật khẩu dạng thô.
    Output:
        str: Chuỗi hash để lưu vào DB.
    """
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """Kiểm tra mật khẩu thô có khớp với chuỗi hash đã lưu.

    Input:
        password (str): Mật khẩu người dùng nhập.
        hashed (str): Chuỗi hash lưu trong DB.
    Output:
        bool: True nếu khớp, False nếu không.
    """
    return _password_hash.verify(password, hashed)


def create_access_token(user_id: UUID, role: str) -> str:
    """Tạo JWT access token (HS256) hết hạn sau 60 phút.

    Input:
        user_id (UUID): ID người dùng, lưu vào claim "sub".
        role (str): Vai trò người dùng, lưu vào claim "role".
    Output:
        str: Chuỗi JWT đã ký.
    """
    expire = datetime.now(UTC) + ACCESS_TOKEN_EXPIRE
    payload = {"sub": str(user_id), "role": role, "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    """Giải mã và xác thực JWT (chữ ký, thời hạn, claim bắt buộc).

    Input:
        token (str): Chuỗi JWT từ header Authorization.
    Output:
        dict[str, Any]: Payload của token (sub, role, exp).
    Raises:
        UnauthorizedError: Token sai chữ ký, hết hạn hoặc thiếu claim.
    """
    try:
        return jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Token không hợp lệ hoặc đã hết hạn") from exc
