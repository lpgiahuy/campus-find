import math
import re
import unicodedata
from contextlib import asynccontextmanager

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError

VIETNAMESE_TITLE_PATTERN = re.compile(
    r"^[a-zA-Z0-9\sàáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴĐ'\-.,/()_&]+$"
)

VIETNAMESE_LETTER_OR_DIGIT_PATTERN = re.compile(
    r"[a-zA-Z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴĐ]"
)


def normalize_vietnamese_text(text: str, preserve_newlines: bool = False) -> str:
    """Chuẩn hóa chuỗi tiếng Việt về Unicode NFC và gom khoảng trắng.

    Input:
        text (str): Chuỗi cần chuẩn hóa.
        preserve_newlines (bool): True thì giữ nguyên xuống dòng/khoảng trắng bên trong,
            chỉ cắt hai đầu.
    Output:
        str: Chuỗi đã chuẩn hóa (trả nguyên giá trị nếu rỗng).
    """
    if not text:
        return text
    # NFC: ghép chữ và dấu rời thành một ký tự dựng sẵn.
    # Ví dụ "ế" gõ dạng tách (e + ^ + ´) có len = 3, sau chuẩn hóa len = 1.
    # Giúp so sánh, tìm kiếm chính xác (cùng một chữ thì cùng một chuỗi) và đếm đúng độ dài.
    normalized = unicodedata.normalize("NFC", text)
    if preserve_newlines:
        return normalized.strip()
    return re.sub(r"\s+", " ", normalized).strip()


def reject_null(value):
    """Chặn null cho trường bắt buộc khi PATCH; không gửi trường thì vẫn là không đổi.

    Input:
        value: Giá trị người dùng gửi.
    Output:
        Giá trị nguyên vẹn nếu khác None.
    Raises:
        ValueError: value là None.
    """
    if value is None:
        raise ValueError("Trường bắt buộc, không được để null")
    return value


def escape_like_term(term: str) -> str:
    """Escape các ký tự đặc biệt của LIKE/ILIKE (dấu gạch chéo ngược, %, _) để tìm kiếm theo nghĩa đen.

    Input:
        term (str): Từ khóa người dùng nhập.
    Output:
        str: Từ khóa đã escape, dùng an toàn trong mệnh đề LIKE.
    """
    # Thêm "\" trước ký tự đặc biệt của LIKE để tìm đúng chữ người dùng gõ.
    # Thêm "\" trước %, _ và \ để tìm đúng chữ người dùng gõ.
    # Ví dụ tìm "100%" (chuỗi gửi xuống DB là %100\%%):
    #   "Giảm 100% học phí" -> khớp
    #   "Phòng 1000" -> không khớp (không escape thì sẽ khớp nhầm)
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def calculate_total_pages(total: int, page_size: int) -> int:
    """Tính tổng số trang từ tổng số bản ghi.

    Input:
        total (int): Tổng số bản ghi.
        page_size (int): Số bản ghi mỗi trang.
    Output:
        int: Số trang (0 nếu không có bản ghi).
    """
    return math.ceil(total / page_size) if total > 0 else 0


@asynccontextmanager # biến hàm async có yield thành context manager dùng với "async with"
async def handle_unique_violation(message: str):
    """Context manager đổi lỗi vi phạm ràng buộc UNIQUE của PostgreSQL thành ConflictError.

    Input:
        message (str): Thông điệp lỗi trả cho người dùng khi bị trùng.
    Output:
        AsyncIterator[None]: Context manager bất đồng bộ bao quanh thao tác ghi DB.
    Raises:
        ConflictError: Khi IntegrityError có sqlstate 23505; lỗi khác được ném lại nguyên vẹn.
    """
    # Bọc thao tác ghi DB bằng "async with": viết xử lý lỗi trùng một lần, dùng ở nhiều chỗ
    # Cách dùng:
    #   async with handle_unique_violation("Email đã tồn tại"):
    #       await repo.create(user)
    try:
        yield # chạy code trong khối async with; lỗi của khối đó được bắt ở dưới
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) == "23505": # 23505 = trùng giá trị UNIQUE
            raise ConflictError(message) from exc # đổi thành 409, giữ lỗi gốc
        raise # lỗi ràng buộc khác: ném nguyên


# Control (Cc), format (Cf: zero-width, bidi overrides like U+202E), private-use (Co)
# and surrogate (Cs) characters: invisible or able to spoof how a name is displayed.

# Nhóm ký tự Unicode bị cấm trong họ tên: Cc (điều khiển), Cf (vô hình, đảo chiều chữ),
# Co (mỗi máy hiện một kiểu), Cs (nửa ký tự, không lưu được bằng UTF-8).
_UNSAFE_NAME_CATEGORIES = {"Cc", "Cf", "Co", "Cs"}
# Cấm < > để tên không chứa thẻ HTML
_HTML_TAG_CHARS = {"<", ">"}


def validate_full_name(value: str, min_len: int = 1, max_len: int = 150) -> str:
    """Kiểm tra họ tên ở mức cơ bản: cho phép mọi ngôn ngữ, chữ số và ký hiệu.

    Input:
        value (str): Họ tên người dùng nhập.
        min_len (int): Độ dài tối thiểu sau chuẩn hóa.
        max_len (int): Độ dài tối đa sau chuẩn hóa.
    Output:
        str: Họ tên đã chuẩn hóa khoảng trắng và Unicode.
    Raises:
        ValueError: Sai độ dài, chứa ký tự điều khiển/ẩn, hoặc chứa dấu < >.
    """
    cleaned = normalize_vietnamese_text(value)
    if len(cleaned) < min_len or len(cleaned) > max_len:
        raise ValueError(f"Họ và tên phải có độ dài từ {min_len} đến {max_len} ký tự.")
    # Xét nhóm Unicode của từng ký tự; chỉ cần một ký tự thuộc nhóm bị cấm là từ chối (any dừng ngay)
    if any(unicodedata.category(ch) in _UNSAFE_NAME_CATEGORIES for ch in cleaned):
        raise ValueError("Họ và tên chứa ký tự điều khiển hoặc ký tự ẩn không hợp lệ.")
    # Defense in depth against HTML injection; clients must still escape on render.
    if any(ch in _HTML_TAG_CHARS for ch in cleaned):
        raise ValueError("Họ và tên không được chứa dấu < hoặc >.")
    return cleaned


def validate_vietnamese_title(
    value: str, field_name: str = "Tên", min_len: int = 2, max_len: int = 150
) -> str:
    """Kiểm tra tên/tiêu đề tiếng Việt (tên danh mục, địa điểm, đồ vật).

    Input:
        value (str): Chuỗi cần kiểm tra.
        field_name (str): Tên trường dùng trong thông điệp lỗi.
        min_len (int): Độ dài tối thiểu sau chuẩn hóa.
        max_len (int): Độ dài tối đa sau chuẩn hóa.
    Output:
        str: Chuỗi đã chuẩn hóa.
    Raises:
        ValueError: Sai độ dài, chứa ký tự ngoài tập cho phép hoặc không có chữ/số nào.
    """
    cleaned = normalize_vietnamese_text(value)
    if len(cleaned) < min_len or len(cleaned) > max_len:
        raise ValueError(
            f"{field_name} phải có độ dài từ {min_len} đến {max_len} ký tự."
        )
    # match với ^...$: MỌI ký tự phải nằm trong tập cho phép (chữ Việt, số, dấu cách, ' - . , / ( ) _ &)
    if not VIETNAMESE_TITLE_PATTERN.match(cleaned):
        raise ValueError(
            f"{field_name} chỉ được chứa chữ cái tiếng Việt, chữ số, dấu cách và các ký tự phân cách cơ bản."
        )
    # search: phải có ÍT NHẤT một chữ cái hoặc chữ số, chặn tên kiểu "---" hay "()"
    if not VIETNAMESE_LETTER_OR_DIGIT_PATTERN.search(cleaned):
        raise ValueError(f"{field_name} phải chứa ít nhất một chữ cái hoặc chữ số.")
    return cleaned
