"""Chuẩn hóa chữ tự do (tên đồ, màu) để so khớp — không dùng để lưu DB."""

import re

from unidecode import unidecode

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize(text: str | None) -> str:
    """Tạo chuỗi dùng để so khớp: bỏ dấu, chữ thường, chỉ giữ a-z0-9, cách nhau đúng 1 khoảng trắng.

    unidecode xử lý được cả NFD và "đ" nên không cần bước NFC riêng.

    Input:
        text (str | None): Chuỗi tự do (tên đồ, màu, ...).
    Output:
        str: Chuỗi đã chuẩn hóa ("" nếu đầu vào rỗng).
    """
    if not text:
        return ""
    return _NON_ALNUM.sub(" ", unidecode(text).lower()).strip()
