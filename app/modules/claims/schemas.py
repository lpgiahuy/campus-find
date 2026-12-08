"""Claims Pydantic Schemas."""
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator

from app.modules.reports.schemas import FoundReportPublic
from app.shared.enums import ClaimStatus
from app.shared.schemas import BaseSchema

MAX_EVIDENCE = 10


class ClaimScope(StrEnum):
    """Phạm vi danh sách claim: mine (do tôi gửi), received (trên tin nhặt của tôi),
    all (toàn bộ, chỉ ADMIN).
    """
    MINE = "mine"
    RECEIVED = "received"
    ALL = "all"  # chỉ ADMIN


class EvidenceCreate(BaseSchema):
    """Schema thêm bằng chứng: nội dung (bắt buộc) và đường dẫn file http(s) (tùy chọn).

    Từ chối trường lạ để client không tự đặt id / claim_id.
    """
    # Từ chối field lạ: không cho client tự đặt id / claim_id.
    model_config = ConfigDict(extra="forbid")

    evidence_text: str = Field(min_length=1, max_length=2000)
    file_reference: str | None = Field(default=None, max_length=500)

    @field_validator("file_reference")
    @classmethod
    def blank_to_none(cls, v: str | None) -> str | None:
        """Kiểm tra file_reference chỉ là link http(s) và đổi chuỗi rỗng thành None.

        Chặn javascript: / data: vì UI có thể render link thành thẻ a.

        Input:
            v (str | None): Đường dẫn file người dùng gửi.
        Output:
            str | None: Đường dẫn hợp lệ, hoặc None nếu rỗng.
        Raises:
            ValueError: Đường dẫn không bắt đầu bằng http:// hoặc https://.
        """
        # Chỉ nhận link http(s): UI có thể render thành <a>, chặn javascript: / data:.
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("file_reference phải là đường dẫn http(s)")
        return v or None


class ClaimCreate(BaseSchema):
    """Schema tạo yêu cầu nhận đồ: ID tin nhặt, ID tin mất (tùy chọn), lý do
    và tối đa MAX_EVIDENCE bằng chứng.
    """
    model_config = ConfigDict(extra="forbid")

    found_report_id: UUID
    lost_report_id: UUID | None = None
    reason: str = Field(min_length=1, max_length=2000)
    evidence: list[EvidenceCreate] = Field(default_factory=list, max_length=MAX_EVIDENCE)


class ClaimApprove(BaseSchema):
    """Schema duyệt yêu cầu: ghi chú duyệt (tùy chọn)."""
    review_note: str | None = Field(default=None, max_length=2000)


class ClaimReject(BaseSchema):
    """Schema từ chối yêu cầu: lý do bắt buộc để người gửi biết vì sao bị từ chối."""
    review_note: str = Field(min_length=1, max_length=2000)  # claimant cần biết lý do


class HandoverDispute(BaseSchema):
    """Schema báo gặp trực tiếp nhưng đồ không khớp: claim bị hủy, hai tin vẫn mở.

    Bắt buộc ghi lý do để bên kia và ADMIN biết.
    """

    model_config = ConfigDict(extra="forbid")

    note: str = Field(min_length=1, max_length=2000)  # bên kia và ADMIN cần biết lý do


class EvidenceRead(BaseSchema):
    """Schema bằng chứng trả về cho client."""
    id: UUID
    evidence_text: str
    file_reference: str | None
    created_at: datetime


class ContactInfo(BaseSchema):
    """Schema liên hệ của bên kia (họ tên, số điện thoại), chỉ có khi cả hai đã đồng ý."""

    full_name: str
    contact_phone: str


class ClaimPublic(BaseSchema):
    """Schema claim dạng công khai mà người nhặt (finder) thấy.

    Không chứa lý do, bằng chứng hay danh tính người gửi; chỉ gồm trạng thái,
    đồng ý chia sẻ liên hệ, xác nhận giao nhận và liên hệ (nếu đã chia sẻ).
    """

    id: UUID
    found_report_id: UUID
    status: ClaimStatus
    claimant_contact_consent: bool
    finder_contact_consent: bool
    contact_shared_at: datetime | None
    # Hai bên tự xác nhận sau khi gặp; đủ cả hai thì ADMIN mới lập biên bản IN_PERSON.
    claimant_handover_confirmed_at: datetime | None = None
    finder_handover_confirmed_at: datetime | None = None
    handover_dispute_note: str | None = None
    created_at: datetime
    updated_at: datetime
    contact: ContactInfo | None = None


class ClaimPrivate(ClaimPublic):
    """Schema claim đầy đủ cho người gửi yêu cầu và ADMIN: thêm lý do, ghi chú duyệt,
    bằng chứng và thông tin tin nhặt.
    """

    lost_report_id: UUID | None
    reason: str
    review_note: str | None
    evidence: list[EvidenceRead]
    found_report: FoundReportPublic
