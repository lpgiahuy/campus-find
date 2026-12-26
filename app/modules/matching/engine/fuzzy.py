"""Fuzzy String Matching Engine cho CampusFind (Task #9).

Cung cấp các hàm đo độ tương đồng chuỗi ký tự kết hợp Levenshtein và Token Similarity:
- Bắt lỗi sai chính tả gõ phím (Levenshtein): bluetoth/bluetooth, tai nge/tai nghe, bal0/balo.
- Bắt đảo trật tự từ (Token Sort): tai nghe bluetooth / bluetooth tai nghe.
- Bắt từ con / mô tả chi tiết mở rộng (Token Set có phạt độ dài): ví da bò / ví da.
- Bỏ dấu tiếng Việt thông qua pipeline normalize() từ Task #8: vi da / ví da.
"""

from collections.abc import Mapping
from typing import Literal

from rapidfuzz import fuzz

from app.modules.matching.engine.aliases import (
    COLOR_ALIASES,
    ITEM_ALIASES,
    apply_aliases,
)
from app.modules.matching.engine.normalizer import normalize
from app.modules.matching.schemas import FuzzyScoreBreakdown, FuzzySimilarityResult

ALIAS_TABLES: Mapping[str, Mapping[str, str]] = {
    "item": ITEM_ALIASES,
    "color": COLOR_ALIASES,
}


def levenshtein_similarity(s1: str, s2: str) -> float:
    """Tính độ tương đồng Levenshtein (khoảng cách chỉnh sửa ký tự).

    Input:
        s1 (str): Chuỗi thứ nhất.
        s2 (str): Chuỗi thứ hai.
    Output:
        float: Điểm trên thang 0.0-100.0 (0.0 nếu một chuỗi rỗng).
    """
    if not s1 or not s2:
        return 0.0
    # ratio đổi số bước sửa (chỉ thêm/xoá, thay 1 ký tự = 2 bước) thành điểm 0-100:
    #   (1 - số bước / tổng độ dài 2 chuỗi) * 100
    # VD: "mèo" -> "mẹo": xoá "è", thêm "ẹ" = 2 bước -> (1 - 2/6) * 100 = 66.67
    return round(float(fuzz.ratio(s1, s2)), 2)


def token_similarity(s1: str, s2: str, mode: Literal["sort", "set"] = "sort") -> float:
    """Tính độ tương đồng theo token (từ), bắt đảo trật tự từ hoặc chuỗi con.

    Input:
        s1 (str): Chuỗi thứ nhất.
        s2 (str): Chuỗi thứ hai.
        mode (Literal["sort", "set"]): "sort" so sau khi sắp xếp từ; "set" so theo tập từ.
    Output:
        float: Điểm trên thang 0.0-100.0 (0.0 nếu một chuỗi rỗng).
    Raises:
        ValueError: mode không hợp lệ.
    """
    if not s1 or not s2:
        return 0.0
    if mode == "sort":
        # Xếp các từ theo thứ tự cố định rồi tính ratio -> đảo từ vẫn khớp
        # VD: "ví da đen" / "đen ví da" -> đều thành "da ví đen" -> 100
        score = fuzz.token_sort_ratio(s1, s2)
    elif mode == "set":
        # Bỏ từ lặp, tách từ chung và từ riêng, lấy điểm cao nhất; một bên nằm trọn trong bên kia -> 100
        # VD: "ví da" / "ví da đen" -> chung {ví, da}, chỉ dư "đen" -> 100
        score = fuzz.token_set_ratio(s1, s2)
    else:
        raise ValueError(f"Chế độ token similarity không hợp lệ: {mode!r}")
    return round(float(score), 2)


def composite_similarity(norm_a: str, norm_b: str) -> tuple[float, FuzzyScoreBreakdown]:
    """Kết hợp Levenshtein, token sort và token set (có phạt chênh lệch số từ) thành một điểm.

    Input:
        norm_a (str): Chuỗi thứ nhất đã chuẩn hóa.
        norm_b (str): Chuỗi thứ hai đã chuẩn hóa.
    Output:
        tuple[float, FuzzyScoreBreakdown]: (điểm cao nhất trong các chỉ số 0-100, chi tiết từng chỉ số).
    """
    s1 = norm_a.strip() if norm_a else ""
    s2 = norm_b.strip() if norm_b else ""

    if not s1 or not s2:
        breakdown = FuzzyScoreBreakdown(
            levenshtein_ratio=0.0,
            token_sort_ratio=0.0,
            token_set_ratio=0.0,
            length_penalty=0.0,
        )
        return 0.0, breakdown

    if s1 == s2:
        breakdown = FuzzyScoreBreakdown(
            levenshtein_ratio=100.0,
            token_sort_ratio=100.0,
            token_set_ratio=100.0,
            length_penalty=1.0,
        )
        return 100.0, breakdown

    lev = levenshtein_similarity(s1, s2)
    ts = token_similarity(s1, s2, mode="sort")
    tset = token_similarity(s1, s2, mode="set")

    tokens_a = s1.split()
    tokens_b = s2.split()
    min_len = min(len(tokens_a), len(tokens_b))
    max_len = max(len(tokens_a), len(tokens_b))
    raw_ratio = min_len / max_len

    # penalty = tỉ lệ điểm được giữ lại (1.0 = không phạt), số từ càng chênh thì càng nhỏ
    if min_len == 1 and max_len > 1:
        # Bên ngắn chỉ có 1 từ (quá chung chung). VD: 1 từ / 4 từ -> căn bậc hai của 0.25 = 0.5
        penalty = raw_ratio**0.5
    else:
        # Luôn giữ lại hơn 70%. VD: 2 từ / 3 từ -> 0.7 + 0.3 * 2/3 = 0.9
        penalty = 0.7 + 0.3 * raw_ratio

    # Chỉ phạt token_set vì nó bỏ qua từ thừa. VD: "ví da" / "ví da đen" -> 100 * 0.9 = 90
    penalized_tset = tset * penalty
    final_score = max(lev, ts, penalized_tset)

    breakdown = FuzzyScoreBreakdown(
        levenshtein_ratio=lev,
        token_sort_ratio=ts,
        token_set_ratio=tset,
        length_penalty=round(penalty, 2),
    )
    return round(final_score, 2), breakdown


def _resolve_alias_table(
    alias_table: Mapping[str, str] | str | None,
) -> Mapping[str, str] | None:
    """Chuyển tham số bảng alias từ tên bảng ("item"/"color") hoặc mapping sang mapping.

    Input:
        alias_table (Mapping[str, str] | str | None): Tên bảng, mapping hoặc None.
    Output:
        Mapping[str, str] | None: Bảng alias, hoặc None nếu không dùng.
    Raises:
        ValueError: Tên bảng không tồn tại.
    """
    # Truyền tên bảng -> tra ra bảng thật. VD: " Color " -> "color" -> COLOR_ALIASES
    if isinstance(alias_table, str):
        clean_name = alias_table.strip().lower()
        if not clean_name:
            # Tên rỗng coi như không dùng alias
            return None
        table = ALIAS_TABLES.get(clean_name)
        if table is None:
            raise ValueError(
                f"Bảng alias {alias_table!r} không tồn tại. Chọn 'item' hoặc 'color'."
            )
        return table
    # Đã là bảng (dict) hoặc None -> trả lại nguyên
    return alias_table


def detailed_fuzzy_match(
    text_a: str | None,
    text_b: str | None,
    alias_table: Mapping[str, str] | str | None = None,
) -> FuzzySimilarityResult:
    """So khớp mờ hai chuỗi (chuẩn hóa, áp alias) và trả về kết quả chi tiết.

    Input:
        text_a (str | None): Chuỗi thứ nhất.
        text_b (str | None): Chuỗi thứ hai.
        alias_table (Mapping[str, str] | str | None): Bảng alias cần áp dụng.
    Output:
        FuzzySimilarityResult: Điểm tổng hợp, hai chuỗi đã chuẩn hóa và chi tiết chỉ số.
    """
    table = _resolve_alias_table(alias_table)
    # Có bảng: chuẩn hóa rồi thay từ đồng nghĩa. VD: "Cục sạc MacBook" -> "sac laptop"
    # Không có bảng: chỉ chuẩn hóa. VD: "Cục sạc MacBook" -> "cuc sac macbook"
    norm_a = apply_aliases(text_a, table) if table else normalize(text_a)
    norm_b = apply_aliases(text_b, table) if table else normalize(text_b)

    score, breakdown = composite_similarity(norm_a, norm_b)
    return FuzzySimilarityResult(
        score=score,
        normalized_a=norm_a,
        normalized_b=norm_b,
        breakdown=breakdown,
    )


def fuzzy_match(
    text_a: str | None,
    text_b: str | None,
    alias_table: Mapping[str, str] | str | None = None,
) -> float:
    """So khớp mờ hai chuỗi tự do (tên đồ, màu) và chỉ trả về điểm.

    Input:
        text_a (str | None): Chuỗi thứ nhất.
        text_b (str | None): Chuỗi thứ hai.
        alias_table (Mapping[str, str] | str | None): Bảng alias cần áp dụng.
    Output:
        float: Điểm tương đồng 0.0-100.0.
    """
    return detailed_fuzzy_match(text_a, text_b, alias_table).score
