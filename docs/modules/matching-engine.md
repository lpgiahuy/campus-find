# Matching engine: thuật toán chấm điểm

> **Đọc nhanh.** Engine nhận vào một tin mất và một tin nhặt, trả ra điểm 0–100 kèm lý do. Gồm 4 file trong [`app/modules/matching/engine/`](../../app/modules/matching/engine/), xếp thành dây chuyền:
>
> `normalizer` (bỏ dấu, chữ thường) → `aliases` (gộp từ đồng nghĩa) → `fuzzy` (đo độ giống hai chuỗi) → `scorer` (cộng điểm có trọng số).
>
> Engine **không đụng tới database**, chỉ là các hàm Python thuần, nên test rất dễ.

## 1. `normalizer.py`: đưa chữ về một dạng chung

```python
normalize("  Tai Nghe  BLUETOOTH!! ") == "tai nghe bluetooth"
normalize("Ví đỏ") == "vi do"
normalize(None) == ""
```

Các bước: bỏ dấu (`unidecode`, xử lý được cả chữ `đ`) → chữ thường → mọi ký tự không phải `a-z0-9` thành khoảng trắng → gộp khoảng trắng.

Chuỗi đã normalize **chỉ để so sánh**, không bao giờ lưu vào database.

## 2. `aliases.py`: gộp từ đồng nghĩa

Người dùng gọi cùng một món đồ bằng nhiều tên: "ba lô", "balô", "backpack". Bảng alias quy hết về một **từ chuẩn**:

```python
apply_aliases("Backpack màu đen", ITEM_ALIASES) == "balo mau den"
apply_aliases("xanh nước biển", COLOR_ALIASES) == "xanh duong"
```

Có hai bảng riêng, vì một từ có thể mang nghĩa khác nhau tuỳ ngữ cảnh:

- `ITEM_ALIASES` cho tên đồ: balo, tai nghe, điện thoại, laptop, sạc, sạc dự phòng, ví, chìa khoá, thẻ sinh viên, căn cước, bình nước, cây dù, kính, chuột.
- `COLOR_ALIASES` cho màu: đen, trắng, đỏ, xanh dương, xanh lá, xám, vàng, cam, hồng, nâu, tím (kèm tên tiếng Anh). Ví dụ "ghi" = xám chỉ đúng khi nói về màu, nên nằm ở bảng màu chứ không ở bảng tên đồ.

Cụm dài được thay trước ("pin dự phòng" → `sac du phong` thắng "sạc" → `sac`), và mỗi chuỗi chỉ thay một lượt nên không bị thay dây chuyền.

### Thêm từ đồng nghĩa

Thêm biến thể vào nhóm của từ chuẩn trong `_ITEM_GROUPS` hoặc `_COLOR_GROUPS`. Viết có dấu cũng được, vì code tự normalize:

```python
"tai nghe": ["airpods", "earphone", ..., "tai phone", "headset"],  # thêm "headset"
```

Hai lưu ý:

- **Không** alias các từ một âm tiết dễ trùng nhau sau khi bỏ dấu (ví dụ "ô" và "ơ" đều thành `o`; "ví" và "vì" đều thành `vi`).
- Từ chuẩn không được chứa biến thể nào của chính nó. Có test kiểm tra quy tắc này cho cả bảng (`tests/unit/test_normalizer.py`).

## 3. `fuzzy.py`: hai chuỗi giống nhau bao nhiêu phần trăm

Dùng thư viện **RapidFuzz**. Mỗi chỉ số bắt một kiểu khác biệt:

| Chỉ số | Bắt được | Ví dụ |
| :--- | :--- | :--- |
| `levenshtein_ratio` (`fuzz.ratio`) | Gõ sai chính tả | `bluetoth` / `bluetooth` |
| `token_sort_ratio` | Đảo thứ tự từ | `tai nghe sony` / `sony tai nghe` |
| `token_set_ratio` × phạt độ dài | Một bên mô tả dài hơn | `vi da` / `vi da bo mau nau` |

**Điểm cuối cùng = số lớn nhất** trong ba chỉ số (đã nhân phạt cho `token_set`).

Vì sao cần phạt độ dài? Nếu không phạt, `token_set_ratio("vi", "vi da bo mau nau")` = 100 điểm, chỉ vì từ "vi" có trong chuỗi dài. Có phạt thì cặp này chỉ còn 44.72 điểm. Hệ số phạt:

- Một bên chỉ có 1 từ, bên kia nhiều từ: `penalty = sqrt(ít / nhiều)`. Ví dụ 1 từ so với 5 từ → 0.45.
- Các trường hợp khác: `penalty = 0.7 + 0.3 × (ít / nhiều)`.

Hai chuỗi bằng nhau sau khi normalize → 100. Một bên rỗng → 0.

Các hàm có sẵn:

```python
fuzzy_match("Tai nge bluetoth", "tai nghe bluetooth")          # → 94.12
fuzzy_match("airpods", "tai nghe", alias_table="item")         # → 100.0
detailed_fuzzy_match("ví da", "ví da bò", alias_table="item")  # → score=90.0, kèm chuỗi đã chuẩn hoá và breakdown
```

Thử nhanh trên Swagger: `POST /api/v1/matching/similarity` với `{"text_a": "...", "text_b": "...", "alias_type": "item"}`.

## 4. `scorer.py`: tổng điểm có trọng số

```
Điểm = 0.35·Tên + 0.25·Danh mục + 0.15·Màu + 0.15·Địa điểm + 0.10·Thời gian
```

Mỗi tiêu chí cho điểm từ 0 đến 100:

| Tiêu chí | Trọng số | Cách tính | Thiếu dữ liệu |
| :--- | :---: | :--- | :--- |
| **Tên** (`item_name`) | 0.35 | `fuzzy` với bảng alias `item` | 0 |
| **Danh mục** | 0.25 | Cùng `category_id` → 100, khác → 0 | 0 |
| **Màu** (`color`) | 0.15 | `fuzzy` với bảng alias `color` | 50 (trung tính) |
| **Địa điểm** | 0.15 | Cùng `location_id` → 100, khác → 0 | 50 (trung tính) |
| **Thời gian** | 0.10 | `100 × (1 − số ngày lệch / 14)`; lệch quá 14 ngày → 0 | 50 (trung tính) |

"Trung tính 50" nghĩa là không có thông tin thì không cộng mà cũng không trừ: người dùng không ghi màu không bị coi là "khác màu".

Hiện địa điểm chỉ so bằng `location_id` (cùng khu vực trong danh mục địa điểm); `location_detail` chưa được dùng để chấm điểm. Nếu không có id mà có tên địa điểm (chỉ xảy ra khi gọi `/matching/score`), engine so tên bằng fuzzy và cần đạt từ 80 mới tính là cùng địa điểm.

### Phân mức

| Mức | Điều kiện | Hệ thống làm gì |
| :--- | :--- | :--- |
| `HIGH` | ≥ 80 | Lưu và thông báo cho cả hai bên |
| `MEDIUM` | 60 – 79.99 | Lưu, không thông báo |
| `LOW` | < 60 | Không lưu |

**Luật chặn theo tên:** nếu điểm **tên** dưới 50 (`NAME_MIN_SCORE`) thì kết quả luôn là `LOW`, dù tổng điểm cao. Hai tin cùng danh mục, cùng chỗ, cùng ngày, nhưng một bên là "ví" và một bên là "chìa khoá" thì không phải cùng một món đồ.

### Ví dụ tính tay

Tin mất "Tai nghe AirPods" màu "trắng", tin nhặt "tai nghe" màu "white", cùng danh mục, cùng địa điểm, lệch 2 ngày:

| Tiêu chí | Điểm | × trọng số |
| :--- | ---: | ---: |
| Tên: `tai nghe tai nghe` vs `tai nghe` (sau alias, "airpods" thành "tai nghe") | 85 | 29.75 |
| Danh mục: cùng | 100 | 25.00 |
| Màu: `trang` vs `trang` (sau alias, "white" thành "trang") | 100 | 15.00 |
| Địa điểm: cùng | 100 | 15.00 |
| Thời gian: `100 × (1 − 2/14)` | 85.71 | 8.57 |
| **Tổng** | | **93.32 → HIGH** |

Điểm tên là 85 chứ không phải 100: `token_set_ratio` = 100, nhưng hai chuỗi lệch số từ (4 so với 2) nên bị nhân phạt 0.85.

Ví dụ luật chặn theo tên: "Ví da" và "Chìa khóa", cùng danh mục, cùng địa điểm, cùng ngày, được tổng **72.5** điểm (đủ MEDIUM), nhưng điểm tên dưới 50 nên kết quả vẫn là **LOW** và không được lưu.

Muốn tự thử với dữ liệu khác: `POST /api/v1/matching/score` trên Swagger.

### Kết quả trả về

`calculate_match_score(lost, found)` trả về `MatchScoreResult`:

```json
{
  "total_score": 93.32,
  "level": "HIGH",
  "reasons": ["Tên tài sản tương đồng rất cao (…)", "Cùng danh mục (…)", "…"],
  "breakdown": {
    "name":     { "score": 85.0, "weight": 0.35, "weighted_score": 29.75, "reason": "…", "details": {…} },
    "category": { … }, "color": { … }, "location": { … }, "time": { … }
  },
  "algorithm_version": "rules-v1"
}
```

`breakdown` này được lưu vào cột `matches.score_breakdown`.

Hàm nhận được cả object SQLAlchemy (`LostReport`/`FoundReport`) lẫn dict hay schema `MatchItemInput`, vì giá trị được lấy qua `_extract_val` (`getattr` hoặc `.get`).

## Test

- `tests/unit/test_normalizer.py`: normalize và bảng alias.
- `tests/unit/test_fuzzy.py`: các chỉ số fuzzy, phạt độ dài.
- `tests/unit/test_scorer.py`: trọng số, từng tiêu chí, ngưỡng, luật chặn theo tên.

Chạy riêng phần engine (không cần database):

```powershell
python -m pytest tests/unit
```

## Muốn chỉnh thuật toán?

1. **Đổi trọng số / ngưỡng:** sửa các hằng số `WEIGHT_*`, `THRESHOLD_*`, `NAME_MIN_SCORE`, `MAX_TIME_DIFF_DAYS` ở đầu `scorer.py`. Tổng trọng số phải bằng 1 (có test kiểm tra). Test đang kiểm cả giá trị cụ thể của từng trọng số, nên phải sửa test theo.
2. **Thêm tiêu chí mới** (ví dụ so `location_detail`): viết hàm `score_xxx(a, b) -> (điểm, lý do, details)` giống các hàm có sẵn, thêm vào dict `results` trong `calculate_match_score`, thêm trường vào `MatchScoreBreakdown` trong `schemas.py`, rồi chia lại trọng số.
3. **Tăng `ALGORITHM_VERSION`** (ví dụ `rules-v2`) mỗi khi đổi cách tính, để biết match nào được tính bằng phiên bản nào. Các match cũ chỉ được tính lại khi tin được sửa hoặc khi gọi `recalculate`.
4. Ngưỡng `THRESHOLD_HIGH`/`THRESHOLD_MEDIUM` còn được module [admin](admin.md) và repository matching dùng (import trực tiếp), nên đổi một chỗ là các nơi đó tự theo.
