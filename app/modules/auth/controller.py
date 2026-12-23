"""Auth Controller."""
from typing import Annotated

from fastapi import APIRouter, Body, Depends, status

from app.core.dependencies import get_current_user, get_service
from app.db.models import User
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenData, UserRead
from app.modules.auth.service import AuthService
from app.shared import examples
from app.shared.schemas import ApiResponse

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=ApiResponse[UserRead],
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tài khoản USER",
)
async def register(
    data: Annotated[RegisterRequest, Body(examples=[examples.REGISTER])],
    service: AuthService = Depends(get_service(AuthService)),
):
    """API POST /auth/register: đăng ký tài khoản mới với vai trò USER.

    \f
    Input:
        data (RegisterRequest): Email, mật khẩu, họ tên và số điện thoại (tùy chọn).
        service (AuthService): Service xác thực được inject.
    Output:
        ApiResponse[UserRead]: Thông tin tài khoản vừa tạo (HTTP 201).
    """
    user = await service.register(data)
    return ApiResponse(message="Đăng ký thành công", data=UserRead.model_validate(user))


@router.post(
    "/login",
    response_model=ApiResponse[TokenData],
    summary="Đăng nhập và nhận access token",
)
async def login(
    data: Annotated[LoginRequest, Body(openapi_examples=examples.LOGIN)],
    service: AuthService = Depends(get_service(AuthService)),
):
    """API POST /auth/login: đăng nhập bằng email và mật khẩu.

    Copy `access_token` trong kết quả, bấm **Authorize** ở đầu trang và dán vào.
    Token hết hạn sau 60 phút.

    \f
    Input:
        data (LoginRequest): Email và mật khẩu.
        service (AuthService): Service xác thực được inject.
    Output:
        ApiResponse[TokenData]: Access token JWT và loại token.
    """
    return ApiResponse(message="Đăng nhập thành công", data=await service.login(data))


@router.get(
    "/me",
    response_model=ApiResponse[UserRead],
    summary="Xem thông tin tài khoản đang đăng nhập",
)
async def me(user: User = Depends(get_current_user)):
    """API GET /auth/me: xem thông tin tài khoản đang đăng nhập.

    \f
    Input:
        user (User): Người dùng hiện tại lấy từ token.
    Output:
        ApiResponse[UserRead]: Thông tin tài khoản.
    """
    return ApiResponse(data=UserRead.model_validate(user))
