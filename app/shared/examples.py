"""Dữ liệu mẫu điền sẵn trên Swagger, lấy từ dữ liệu demo (luồng "Ví da đen").

ID chỉ có thật trong database demo. scripts/demo_db.py dùng cùng các ID này, nên sau khi
làm sạch để quay demo, tin / claim tạo ra vẫn khớp với ID điền sẵn.
"""
from typing import Any

# Luồng chính: user1 mất ví, user2 nhặt được, admin1 duyệt và lập biên bản.
LOST_ID = "a6dde065-1e79-4640-a63c-fab850d1ca7e"
FOUND_ID = "621958c8-75cc-458f-9ddd-fb59fb70b121"
MATCH_ID = "32927276-382c-4c4a-8085-2e414747cabc"
CLAIM_ID = "7d461464-be17-4442-893a-018d62d69d42"
HANDOVER_ID = "37658260-1f67-4eaf-a209-417c27ed3e13"

# Các thao tác rẽ nhánh dùng claim / tin khác để không làm hỏng luồng chính.
REJECTED_CLAIM_ID = "472fe768-8e4e-4f5f-a517-bab4776b8418"
WITHDRAWN_CLAIM_ID = "15e90ac6-eb2b-40fb-91f9-7bfdca9b90dc"
DISPUTED_CLAIM_ID = "23159cd8-1e4c-4e76-9046-2a491f373b82"
OTHER_LOST_ID = "edfc8af4-920a-447d-be88-0f4dcf294318"
OTHER_FOUND_ID = "a3efa82e-5bd7-4cfe-b67b-152ec7d7f925"

CATEGORY_ID = "93a9be5e-96b7-4270-8332-fe87f80adf89"  # Ví
LOCATION_ID = "1a1da4d0-e28a-4e47-afbd-5154b18b5010"  # Thư viện
USER1_ID = "956b407e-9489-4cf8-b3cc-79d18e39d279"
USER3_ID = "52e2bd9e-aa92-47a5-b776-1bc0602c4029"

LOGIN = {
    email: {"summary": label, "value": {"email": email, "password": "password123"}}
    for email, label in (
        ("user1@example.com", "user1 - người mất đồ"),
        ("user2@example.com", "user2 - người nhặt được đồ"),
        ("admin1@example.com", "admin1 - quản trị viên"),
        ("user3@example.com", "user3 - người dùng khác"),
    )
}
REGISTER = {
    "email": "user4@example.com",
    "password": "password123",
    "full_name": "User 4",
    "contact_phone": "0900000004",
}

LOST_CREATE: dict[str, Any] = {
    "item_name": "Ví da đen",
    "category_id": CATEGORY_ID,
    "location_id": LOCATION_ID,
    "location_detail": "Tầng 2, bàn gần cửa sổ",
    "color": "đen",
    "description_public": "Ví da nam, gập đôi, hơi sờn góc",
    "private_identifiers": "Trong ví có thẻ sinh viên tên User 1 và 200.000đ",
    "lost_at": "2026-12-01T09:00:00+07:00",
}
FOUND_CREATE: dict[str, Any] = {
    "item_name": "Ví da màu đen",
    "category_id": CATEGORY_ID,
    "location_id": LOCATION_ID,
    "location_detail": "Tầng 2, dưới gầm bàn",
    "color": "màu đen",
    "description_public": "Ví da gập đôi",
    "private_identifiers": "Có thẻ sinh viên bên trong",
    "found_at": "2026-12-01T10:30:00+07:00",
    "storage_note": "Đã gửi quầy thủ thư tầng 1",
}
LOST_PATCH = {"description_public": LOST_CREATE["description_public"]}
FOUND_PATCH = {"storage_note": FOUND_CREATE["storage_note"]}

CLAIM_CREATE = {
    "found_report_id": FOUND_ID,
    "lost_report_id": LOST_ID,
    "reason": "Đây là ví của mình, bị mất ở Thư viện tầng 2 sáng 01/12 khoảng 9h.",
    "evidence": [
        {"evidence_text": "Trong ví có thẻ sinh viên tên User 1 và 200.000đ tiền mặt."}
    ],
}
EVIDENCE = {
    "evidence_text": "Ví da nam gập đôi, góc phải bị sờn. Có ảnh chụp ví từ trước.",
    "file_reference": "https://toma.vn/datasite/San_Pham/San_Pham_Nam/Vi_Nam/VI2ANDG146/IMG_7408.jpg",
}
APPROVE = {
    "review_note": "Bằng chứng khớp với thông tin riêng của tin nhặt (thẻ sinh viên trong ví)."
}
REJECT = {
    "review_note": "Mô tả quá chung chung, không có đặc điểm nhận dạng riêng để xác minh."
}
DISPUTE = {
    "note": "Gặp trực tiếp: hộp sạc không có chữ GH khắc ở mặt sau, không phải tai nghe của mình."
}
HANDOVER = {
    "claim_id": CLAIM_ID,
    "method": "IN_PERSON",
    "confirmation_note": (
        "user1 và user2 tự hẹn gặp tại sảnh Thư viện qua số điện thoại đã chia sẻ, "
        "cùng xác nhận trong ứng dụng: thẻ sinh viên và 200.000đ trong ví khớp với mô tả."
    ),
}

SIMILARITY = {"text_a": "Ví da đen", "text_b": "Bóp da màu đen", "alias_type": "item"}
SCORE = {
    side: {
        "item_name": report["item_name"],
        "category_id": CATEGORY_ID,
        "category_name": "Ví",
        "color": report["color"],
        "location_id": LOCATION_ID,
        "location_name": "Thư viện",
        "timestamp": report[time],
    }
    for side, report, time in (
        ("lost", LOST_CREATE, "lost_at"),
        ("found", FOUND_CREATE, "found_at"),
    )
}

CATEGORY_CREATE = {"name": "Nhạc cụ", "description": "Đàn, sáo và phụ kiện"}
CATEGORY_UPDATE = {
    "name": "Ví",
    "description": "Ví tiền, ví đựng thẻ, bóp",
    "is_active": True,
}
CATEGORY_PATCH = {"description": CATEGORY_UPDATE["description"]}
LOCATION_CREATE = {"name": "Sân bóng", "description": "Sân bóng trong khuôn viên trường"}
LOCATION_UPDATE = {"name": "Thư viện", "description": None, "is_active": True}
LOCATION_PATCH = {"is_active": True}
PROFILE = {"full_name": "User 1"}
USER_STATUS = {"is_active": True}
