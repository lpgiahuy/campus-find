"""Weighted Match Scoring Strategy (S = 100*(0.35N + 0.25C + 0.15K + 0.15L + 0.10T))."""

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from app.modules.matching.engine.fuzzy import detailed_fuzzy_match
from app.modules.matching.engine.normalizer import normalize
from app.modules.matching.schemas import (
    ComponentScore,
    MatchScoreBreakdown,
    MatchScoreResult,
)
from app.shared.enums import MatchLevel

WEIGHT_NAME = 0.35
WEIGHT_CATEGORY = 0.25
WEIGHT_COLOR = 0.15
WEIGHT_LOCATION = 0.15
WEIGHT_TIME = 0.10

THRESHOLD_HIGH = 80.0
THRESHOLD_MEDIUM = 60.0
MAX_TIME_DIFF_DAYS = 14.0
NAME_MIN_SCORE = 50.0

COLOR_NEUTRAL_SCORE = 50.0
LOCATION_NEUTRAL_SCORE = 50.0
TIME_NEUTRAL_SCORE = 50.0
ALGORITHM_VERSION = "rules-v1"

# (điểm 0-100, lý do giải trình, chi tiết kỹ thuật)
ScoreResult = tuple[float, str, dict[str, Any]]


def get_match_level(score: float) -> MatchLevel:
    """Phân loại mức độ khớp theo điểm: HIGH (>=80), MEDIUM (60-79), LOW (<60).

    Input:
        score (float): Tổng điểm 0-100.
    Output:
        MatchLevel: Mức độ khớp tương ứng.
    """
    if score >= THRESHOLD_HIGH:
        return MatchLevel.HIGH
    return MatchLevel.MEDIUM if score >= THRESHOLD_MEDIUM else MatchLevel.LOW


def _extract_val(obj: Any, key: str) -> Any:
    """Đọc một trường từ dict hoặc object (model/schema).

    Input:
        obj (Any): Dict, object hoặc None.
        key (str): Tên trường.
    Output:
        Any: Giá trị của trường, hoặc None nếu không có.
    """
    if obj is None:
        return None
    return obj.get(key) if isinstance(obj, Mapping) else getattr(obj, key, None)


class BaseScorer(ABC):
    """Lớp trừu tượng cho một tiêu chí chấm điểm.

    Lớp con truyền `key`, `weight` qua `super().__init__()` và override `score()`; bộ chấm tổng chỉ làm việc
    với giao diện này nên không cần biết từng tiêu chí cụ thể.
    """

    def __init__(self, key: str, weight: float):
        """Khởi tạo tiêu chí.

        Input:
            key (str): Tên tiêu chí, trùng tên trường trong MatchScoreBreakdown.
            weight (float): Trọng số của tiêu chí trong tổng điểm.
        Output:
            None.
        """
        self.key = key
        self.weight = weight

    @abstractmethod
    def score(self, lost: Any, found: Any) -> ScoreResult:
        """Chấm điểm một cặp tin theo tiêu chí này.

        Input:
            lost (Any): Tin mất (model, schema hoặc dict).
            found (Any): Tin nhặt (cùng dạng với lost).
        Output:
            ScoreResult: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """

    def to_component(self, result: ScoreResult) -> ComponentScore:
        """Đóng gói kết quả chấm thành điểm thành phần có trọng số.

        Input:
            result (ScoreResult): Kết quả của score().
        Output:
            ComponentScore: Điểm, trọng số, điểm đã nhân trọng số, lý do và chi tiết.
        """
        score, reason, details = result
        return ComponentScore(
            score=score,
            weight=self.weight,
            weighted_score=round(score * self.weight, 2),
            reason=reason,
            details=details,
        )


class NameScorer(BaseScorer):
    """Tiêu chí tên đồ vật."""

    def __init__(self):
        """Khởi tạo tiêu chí tên đồ vật với trọng số mặc định.

        Input:
            Không có.
        Output:
            None.
        """
        super().__init__(key="name", weight=WEIGHT_NAME)

    def score(self, lost: Any, found: Any) -> ScoreResult:
        """Lấy dữ liệu tên đồ vật của hai tin rồi so sánh.

        Input:
            lost (Any): Tin mất (model, schema hoặc dict).
            found (Any): Tin nhặt (cùng dạng với lost).
        Output:
            ScoreResult: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        return self.compare(
            _extract_val(lost, "item_name"),
            _extract_val(found, "item_name"),
        )

    @staticmethod
    def compare(
        name_a: str | None, name_b: str | None
    ) -> ScoreResult:
        """Chấm điểm tiêu chí tên đồ vật bằng so khớp mờ có áp alias tên đồ.

        Input:
            name_a (str | None): Tên đồ ở tin mất.
            name_b (str | None): Tên đồ ở tin nhặt.
        Output:
            tuple[float, str, dict[str, Any]]: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        s1, s2 = (name_a or "").strip(), (name_b or "").strip()
        if not s1 or not s2:
            return 0.0, "Thiếu thông tin tên tài sản", {}

        res = detailed_fuzzy_match(s1, s2, alias_table="item")
        score = res.score
        if score >= 99.9:
            reason = f"Tên tài sản trùng khớp hoàn toàn ('{s1}')"
        elif score >= 85.0:
            reason = f"Tên tài sản tương đồng rất cao ({score}%)"
        else:
            reason = f"Tên tài sản tương đồng ({score}%)"

        return (
            score,
            reason,
            {
                "token_sort_ratio": res.breakdown.token_sort_ratio,
                "token_set_ratio": res.breakdown.token_set_ratio,
                "levenshtein_ratio": res.breakdown.levenshtein_ratio,
            },
        )


class CategoryScorer(BaseScorer):
    """Tiêu chí danh mục."""

    def __init__(self):
        """Khởi tạo tiêu chí danh mục với trọng số mặc định.

        Input:
            Không có.
        Output:
            None.
        """
        super().__init__(key="category", weight=WEIGHT_CATEGORY)

    def score(self, lost: Any, found: Any) -> ScoreResult:
        """Lấy dữ liệu danh mục của hai tin rồi so sánh.

        Input:
            lost (Any): Tin mất (model, schema hoặc dict).
            found (Any): Tin nhặt (cùng dạng với lost).
        Output:
            ScoreResult: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        return self.compare(
            _extract_val(lost, "category_id"),
            _extract_val(found, "category_id"),
            _extract_val(lost, "category_name"),
            _extract_val(found, "category_name"),
        )

    @staticmethod
    def compare(
        cat_id_a: Any = None,
        cat_id_b: Any = None,
        cat_name_a: str | None = None,
        cat_name_b: str | None = None,
    ) -> ScoreResult:
        """Chấm điểm tiêu chí danh mục: so ID trước, không có ID thì so tên đã chuẩn hóa.

        Input:
            cat_id_a (Any): ID danh mục tin mất.
            cat_id_b (Any): ID danh mục tin nhặt.
            cat_name_a (str | None): Tên danh mục tin mất.
            cat_name_b (str | None): Tên danh mục tin nhặt.
        Output:
            tuple[float, str, dict[str, Any]]: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật). Điểm 100 nếu cùng danh mục, ngược lại 0.
        """
        if cat_id_a and cat_id_b:
            if str(cat_id_a).strip() == str(cat_id_b).strip():
                return (
                    100.0,
                    f"Cùng danh mục ({cat_name_a or cat_id_a})",
                    {"matched": True},
                )
            return 0.0, "Khác danh mục tài sản", {"matched": False}
        if cat_name_a and cat_name_b:
            if normalize(cat_name_a) == normalize(cat_name_b):
                return 100.0, f"Cùng tên danh mục ('{cat_name_a}')", {"matched": True}
            return 0.0, "Khác danh mục tài sản", {"matched": False}
        return 0.0, "Không đủ thông tin danh mục", {"matched": False}


class ColorScorer(BaseScorer):
    """Tiêu chí màu sắc."""

    def __init__(self):
        """Khởi tạo tiêu chí màu sắc với trọng số mặc định.

        Input:
            Không có.
        Output:
            None.
        """
        super().__init__(key="color", weight=WEIGHT_COLOR)

    def score(self, lost: Any, found: Any) -> ScoreResult:
        """Lấy dữ liệu màu sắc của hai tin rồi so sánh.

        Input:
            lost (Any): Tin mất (model, schema hoặc dict).
            found (Any): Tin nhặt (cùng dạng với lost).
        Output:
            ScoreResult: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        return self.compare(
            _extract_val(lost, "color"),
            _extract_val(found, "color"),
        )

    @staticmethod
    def compare(
        color_a: str | None = None, color_b: str | None = None
    ) -> ScoreResult:
        """Chấm điểm tiêu chí màu sắc bằng so khớp mờ có áp alias màu; thiếu màu cho điểm trung tính 50.

        Input:
            color_a (str | None): Màu ở tin mất.
            color_b (str | None): Màu ở tin nhặt.
        Output:
            tuple[float, str, dict[str, Any]]: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        c1, c2 = (color_a or "").strip(), (color_b or "").strip()
        if not c1 or not c2:
            reason = (
                "Cả hai không khai báo màu (điểm trung tính 50%)"
                if not c1 and not c2
                else f"Một bên không cung cấp màu ('{c1 or c2}', điểm trung tính 50%)"
            )
            return COLOR_NEUTRAL_SCORE, reason, {"neutral": True}

        score = detailed_fuzzy_match(c1, c2, alias_table="color").score
        if score >= 99.9:
            reason = f"Màu sắc trùng khớp hoàn toàn ('{c1}' / '{c2}')"
        elif score >= 70.0:
            reason = f"Màu sắc tương đồng ({score}%)"
        else:
            reason = f"Màu sắc không tương đồng ({score}%)"
        return score, reason, {"fuzzy_score": score}


class LocationScorer(BaseScorer):
    """Tiêu chí địa điểm."""

    def __init__(self):
        """Khởi tạo tiêu chí địa điểm với trọng số mặc định.

        Input:
            Không có.
        Output:
            None.
        """
        super().__init__(key="location", weight=WEIGHT_LOCATION)

    def score(self, lost: Any, found: Any) -> ScoreResult:
        """Lấy dữ liệu địa điểm của hai tin rồi so sánh.

        Input:
            lost (Any): Tin mất (model, schema hoặc dict).
            found (Any): Tin nhặt (cùng dạng với lost).
        Output:
            ScoreResult: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        return self.compare(
            _extract_val(lost, "location_id"),
            _extract_val(found, "location_id"),
            _extract_val(lost, "location_name"),
            _extract_val(found, "location_name"),
        )

    @staticmethod
    def compare(
        loc_id_a: Any = None,
        loc_id_b: Any = None,
        loc_name_a: str | None = None,
        loc_name_b: str | None = None,
    ) -> ScoreResult:
        """Chấm điểm tiêu chí địa điểm: so ID trước, không có ID thì so mờ tên; thiếu thì trung tính 50.

        Input:
            loc_id_a (Any): ID địa điểm tin mất.
            loc_id_b (Any): ID địa điểm tin nhặt.
            loc_name_a (str | None): Tên địa điểm tin mất.
            loc_name_b (str | None): Tên địa điểm tin nhặt.
        Output:
            tuple[float, str, dict[str, Any]]: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        if loc_id_a and loc_id_b:
            if str(loc_id_a).strip() == str(loc_id_b).strip():
                return (
                    100.0,
                    f"Cùng địa điểm ({loc_name_a or loc_id_a})",
                    {"matched": True},
                )
            return 0.0, "Khác địa điểm thất lạc và nhặt được", {"matched": False}
        if loc_name_a and loc_name_b:
            score = detailed_fuzzy_match(loc_name_a, loc_name_b).score
            if score >= 80.0:
                return (
                    score,
                    f"Địa điểm tương đồng cao ({score}%)",
                    {"matched": True, "fuzzy_score": score},
                )
            return (
                0.0,
                f"Khác địa điểm ('{loc_name_a}' vs '{loc_name_b}')",
                {"matched": False},
            )
        return (
            LOCATION_NEUTRAL_SCORE,
            "Thiếu địa điểm (điểm trung tính 50%)",
            {"neutral": True},
        )


class TimeScorer(BaseScorer):
    """Tiêu chí thời gian."""

    def __init__(self):
        """Khởi tạo tiêu chí thời gian với trọng số mặc định.

        Input:
            Không có.
        Output:
            None.
        """
        super().__init__(key="time", weight=WEIGHT_TIME)

    def score(self, lost: Any, found: Any) -> ScoreResult:
        """Lấy dữ liệu thời gian của hai tin rồi so sánh.

        Input:
            lost (Any): Tin mất (model, schema hoặc dict).
            found (Any): Tin nhặt (cùng dạng với lost).
        Output:
            ScoreResult: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        # Tin trong DB có lost_at / found_at; dữ liệu gửi thẳng vào API chấm điểm chỉ có timestamp
        # Trường nào không có thì _extract_val trả None -> `or` lấy trường còn lại
        return self.compare(
            _extract_val(lost, "lost_at") or _extract_val(lost, "timestamp"),
            _extract_val(found, "found_at") or _extract_val(found, "timestamp"),
        )

    @staticmethod
    def compare(
        time_a: datetime | None, time_b: datetime | None
    ) -> ScoreResult:
        """Chấm điểm tiêu chí thời gian: giảm tuyến tính theo độ lệch, về 0 khi lệch quá 14 ngày.

        Thời điểm không có múi giờ được coi là UTC; thiếu một mốc thì cho điểm trung tính 50.

        Input:
            time_a (datetime | None): Thời điểm mất.
            time_b (datetime | None): Thời điểm nhặt.
        Output:
            tuple[float, str, dict[str, Any]]: (điểm 0-100, lý do giải trình, chi tiết kỹ thuật).
        """
        if not time_a or not time_b:
            return (
                TIME_NEUTRAL_SCORE,
                "Không xác định mốc thời gian (điểm trung tính 50%)",
                {"neutral": True},
            )

        # Giờ thiếu múi giờ thì gắn UTC (VD: 09:00 -> 09:00+00:00), có rồi thì giữ nguyên
        # Vì Python báo TypeError khi trừ giờ có múi giờ với giờ không có
        t_a = time_a.replace(tzinfo=UTC) if time_a.tzinfo is None else time_a
        t_b = time_b.replace(tzinfo=UTC) if time_b.tzinfo is None else time_b
        diff_sec = abs((t_b - t_a).total_seconds())
        diff_days = diff_sec / 86400.0

        if diff_days <= MAX_TIME_DIFF_DAYS:
            score = round(100.0 * (1.0 - diff_days / MAX_TIME_DIFF_DAYS), 2)
            return (
                score,
                f"Thời gian xảy ra cách nhau {round(diff_days, 1)} ngày ({score}% khớp)",
                {"diff_seconds": diff_sec, "diff_days": diff_days},
            )
        return (
            0.0,
            f"Thời gian chênh lệch quá xa ({round(diff_days, 1)} ngày, vượt ngưỡng 14 ngày)",
            {"diff_seconds": diff_sec, "diff_days": diff_days},
        )


class MatchScorer:
    """Bộ chấm điểm tổng hợp: ghép nhiều BaseScorer theo trọng số."""

    def __init__(self, scorers: Sequence[BaseScorer]):
        """Khởi tạo với danh sách tiêu chí (phải có tiêu chí "name").

        Input:
            scorers (Sequence[BaseScorer]): Các tiêu chí chấm điểm.
        Output:
            None.
        """
        # Các bộ chấm (NameScorer, ColorScorer...), chưa phải điểm; điểm chỉ có khi gọi calculate()
        # tuple để không thêm/bớt tiêu chí được sau khi tạo
        self.__scorers = tuple(scorers)

    # tuple[BaseScorer, ...] = tuple gồm bao nhiêu BaseScorer cũng được (không có ... thì đúng 1 phần tử)
    @property
    def scorers(self) -> tuple[BaseScorer, ...]:
        """Các tiêu chí đang dùng (chỉ đọc).

        Input:
            Không có.
        Output:
            tuple[BaseScorer, ...]: Các tiêu chí theo thứ tự chấm.
        """
        return self.__scorers

    def calculate(self, lost: Any, found: Any) -> MatchScoreResult:
        """Tính điểm tương đồng có trọng số giữa tin mất và tin nhặt.

        Công thức S = 0.35*Tên + 0.25*Danh mục + 0.15*Màu + 0.15*Địa điểm + 0.10*Thời gian.
        Nếu điểm tên dưới NAME_MIN_SCORE thì mức luôn là LOW.

        Input:
            lost (Any): Tin mất (model, schema hoặc dict có item_name, category_id, color, ...).
            found (Any): Tin nhặt (cùng dạng với lost).
        Output:
            MatchScoreResult: Tổng điểm, mức độ khớp, lý do, điểm thành phần và phiên bản thuật toán.
        """
        # Mỗi bộ chấm chấm cặp tin 1 lần, giữ kèm kết quả. VD: (NameScorer, (90.0, lý do, chi tiết))
        results = [(scorer, scorer.score(lost, found)) for scorer in self.__scorers]
        # Đổi thành dict tra theo tên tiêu chí. VD:
        # {
        #   "name":  ComponentScore(score=90.0, weight=0.35, weighted_score=31.5, reason="...", details={...}),
        #   "color": ComponentScore(score=100.0, weight=0.15, weighted_score=15.0, reason="...", details={...}),
        #   ... (category, location, time)
        # }
        components = {
            scorer.key: scorer.to_component(result) for scorer, result in results
        }

        # Cộng (điểm * trọng số) của từng tiêu chí; result[0] là điểm trong (điểm, lý do, chi tiết)
        # VD: tên 90*0.35 + danh mục 0*0.25 + màu 100*0.15 + địa điểm 50*0.15 + thời gian 50*0.10
        #   = 31.5 + 0 + 15 + 7.5 + 5 = 59.0
        total = round(sum(result[0] * scorer.weight for scorer, result in results), 2)
        level = get_match_level(total)
        # Tên quá khác nhau (dưới 50) thì luôn là LOW dù tổng cao; total vẫn giữ nguyên
        # VD: tên 40, còn lại đều 100 -> total 79 (đáng lẽ MEDIUM) -> LOW
        if components["name"].score < NAME_MIN_SCORE:
            level = MatchLevel.LOW

        return MatchScoreResult(
            total_score=total,
            level=level,
            reasons=[comp.reason for comp in components.values()],
            # ** tách dict thành từng tham số: (**{"name": a, "color": b}) = (name=a, color=b)
            breakdown=MatchScoreBreakdown(**components),
            algorithm_version=ALGORITHM_VERSION,
        )


DEFAULT_SCORER = MatchScorer(
    [NameScorer(), CategoryScorer(), ColorScorer(), LocationScorer(), TimeScorer()]
)


def calculate_match_score(lost: Any, found: Any) -> MatchScoreResult:
    """Chấm điểm một cặp tin bằng bộ tiêu chí mặc định (xem MatchScorer.calculate).

    Input:
        lost (Any): Tin mất (model, schema hoặc dict).
        found (Any): Tin nhặt (cùng dạng với lost).
    Output:
        MatchScoreResult: Tổng điểm, mức độ khớp, lý do và điểm thành phần.
    """
    return DEFAULT_SCORER.calculate(lost, found)


# Tên hàm cũ, gọi thẳng phép so sánh của từng tiêu chí.
score_name = NameScorer.compare
score_category = CategoryScorer.compare
score_color = ColorScorer.compare
score_location = LocationScorer.compare
score_time = TimeScorer.compare
