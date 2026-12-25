import logging
import re
import sys
from app.core.config import settings

# Regex tìm kiếm và che giấu các trường nhạy cảm trong log
SENSITIVE_PATTERNS = [
    (re.compile(r"(password['\"]?\s*[:=]\s*['\"])([^'\"]+)(['\"])", re.IGNORECASE), r"\1******\3"),
    (re.compile(r"(token['\"]?\s*[:=]\s*['\"])([^'\"]+)(['\"])", re.IGNORECASE), r"\1******\3"),
    (re.compile(r"(secret['\"]?\s*[:=]\s*['\"])([^'\"]+)(['\"])", re.IGNORECASE), r"\1******\3"),
    (re.compile(r"(authorization:\s*bearer\s+)([a-zA-Z0-9\-_.]+)", re.IGNORECASE), r"\1******"),
]


class SafeLogFilter(logging.Filter):
    """Filter bảo mật nhằm tự động mask các thông tin nhạy cảm (passwords, tokens, PII)."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Che (mask) mật khẩu, token, secret trong thông điệp log trước khi ghi ra.

        Input:
            record (logging.LogRecord): Bản ghi log cần lọc; record.msg và record.args bị sửa tại chỗ
                nếu thông điệp chứa dữ liệu nhạy cảm.
        Output:
            bool: Luôn True (không chặn bản ghi nào, chỉ che dữ liệu nhạy cảm).
        """
        try:
            # Ghép câu mẫu (msg) với dữ liệu (args) thành câu hoàn chỉnh, vì mật khẩu có thể nằm trong args.
            # VD: msg="body: %s", args={"password": "abc"} -> "body: {'password': 'abc'}"
            message = record.getMessage()
        except Exception:
            # Dòng log viết sai thì ghép câu bị lỗi.
            # VD: logger.info("Tuổi: %d", "abc") -> %d cần số mà đưa chữ -> TypeError
            # Không bắt lỗi ở đây thì request bị 500 chỉ vì một dòng log sai.
            # Trả True cho đi tiếp: lúc in, logging tự báo "Logging error" ra terminal, request vẫn chạy.
            return True

        # Chạy lần lượt từng mẫu regex, thay phần giá trị nhạy cảm bằng ******
        masked = message
        for pattern, repl in SENSITIVE_PATTERNS:
            masked = pattern.sub(repl, masked)

        # Chỉ ghi lại khi có dữ liệu bị che; log bình thường giữ nguyên
        if masked != message:
            record.msg = masked
            # Xóa args vì lúc in, logging còn ghép msg % args thêm lần nữa.
            # VD: logger.info("password='%s'", "abc") -> msg đã che là "password='******'"
            #   giữ args: "password='******'" % ("abc",) -> TypeError (hết %s để điền), còn lộ "abc"
            #   args = (): không còn gì để điền -> in thẳng "password='******'"
            record.args = ()
        return True  # True = cho in dòng log này, False = bỏ


def setup_logging() -> None:
    """Cấu hình logging toàn hệ thống: mức log theo DEBUG, định dạng và filter che dữ liệu nhạy cảm.

    Input:
        Không có (đọc settings.DEBUG).
    Output:
        None.
    """
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(SafeLogFilter())
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] [%(name)s]: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)

    # Giảm mức ồn của các thư viện thứ 3
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.DEBUG else logging.WARN
    )
