"""Thao tác của người gửi / người nhặt trên claim đã duyệt.

Mỗi thao tác là một lớp con override `apply()`; phần kiểm tra quyền, khóa dòng và trạng thái
dùng chung nằm ở ClaimService (__run_party_action).
"""
from abc import ABC, abstractmethod
from datetime import UTC, datetime

from app.core.exceptions import BusinessLogicError, ConflictError
from app.db.models import Claim, User
from app.shared.enums import ClaimStatus


class PartyAction(ABC):
    """Lớp trừu tượng cho một thao tác của một bên."""

    @abstractmethod
    def apply(self, claim: Claim, party: str, user: User) -> None:
        """Kiểm tra điều kiện riêng và thay đổi claim (đã khóa, đã đúng trạng thái).

        Input:
            claim (Claim): Claim cần thay đổi.
            party (str): "claimant" hoặc "finder".
            user (User): Người thao tác.
        Output:
            None.
        """


class ConsentAction(PartyAction):
    """Đồng ý chia sẻ liên hệ; đủ hai bên thì đặt contact_shared_at."""

    def apply(self, claim: Claim, party: str, user: User) -> None:
        """Bật cờ đồng ý của một bên; bắt buộc đã có số điện thoại.

        Input:
            claim (Claim): Claim đã khóa.
            party (str): "claimant" hoặc "finder".
            user (User): Người thao tác.
        Output:
            None.
        Raises:
            BusinessLogicError: Người thao tác chưa có số điện thoại.
        """
        if not user.contact_phone:
            raise BusinessLogicError(
                "Hãy cập nhật số điện thoại trong hồ sơ trước khi đồng ý chia sẻ liên hệ"
            )
        setattr(claim, f"{party}_contact_consent", True)  # đã bật thì giữ nguyên, không lỗi
        if (
            claim.claimant_contact_consent
            and claim.finder_contact_consent
            and claim.contact_shared_at is None
        ):
            claim.contact_shared_at = datetime.now(UTC)


class DeclineConsentAction(PartyAction):
    """Từ chối / thu hồi đồng ý khi liên hệ chưa được chia sẻ."""

    def apply(self, claim: Claim, party: str, user: User) -> None:
        """Tắt cờ đồng ý của một bên.

        Input:
            claim (Claim): Claim đã khóa.
            party (str): "claimant" hoặc "finder".
            user (User): Người thao tác.
        Output:
            None.
        Raises:
            ConflictError: Liên hệ đã được chia sẻ.
        """
        if claim.contact_shared_at is not None:
            raise ConflictError("Liên hệ đã được chia sẻ, không thể thu hồi đồng ý")
        setattr(claim, f"{party}_contact_consent", False)  # chưa đồng ý thì giữ nguyên, không lỗi


class ConfirmHandoverAction(PartyAction):
    """Xác nhận đã gặp và giao/nhận đúng đồ."""

    def apply(self, claim: Claim, party: str, user: User) -> None:
        """Đặt mốc xác nhận của một bên.

        Input:
            claim (Claim): Claim đã khóa.
            party (str): "claimant" hoặc "finder".
            user (User): Người thao tác.
        Output:
            None.
        """
        # Ghép tên trường. VD: party = "finder" -> "finder_handover_confirmed_at"
        field = f"{party}_handover_confirmed_at"
        # Chưa xác nhận (None) -> ghi giờ hiện tại; đã xác nhận rồi -> bỏ qua, giữ giờ cũ
        if getattr(claim, field) is None:
            setattr(claim, field, datetime.now(UTC))


class RevokeHandoverAction(PartyAction):
    """Rút xác nhận giao nhận của chính mình."""

    def apply(self, claim: Claim, party: str, user: User) -> None:
        """Xóa mốc xác nhận của một bên.

        Input:
            claim (Claim): Claim đã khóa.
            party (str): "claimant" hoặc "finder".
            user (User): Người thao tác.
        Output:
            None.
        """
        setattr(claim, f"{party}_handover_confirmed_at", None)


class DisputeHandoverAction(PartyAction):
    """Báo gặp nhưng đồ không khớp: hủy claim, lưu lý do và người báo."""

    def __init__(self, note: str):
        """Khởi tạo với lý do không khớp.

        Input:
            note (str): Lý do không khớp.
        Output:
            None.
        """
        self.__note = note

    def apply(self, claim: Claim, party: str, user: User) -> None:
        """Chuyển claim sang CANCELLED và ghi thông tin tranh chấp.

        Input:
            claim (Claim): Claim đã khóa.
            party (str): "claimant" hoặc "finder".
            user (User): Người thao tác.
        Output:
            None.
        """
        claim.status = ClaimStatus.CANCELLED
        claim.handover_dispute_note = self.__note
        claim.handover_disputed_by = user.id
